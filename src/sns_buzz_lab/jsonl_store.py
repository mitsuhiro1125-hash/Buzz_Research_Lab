"""Append-only JSONL persistent store with atomic, corruption-safe writes.

data/store/*.jsonl are the source of truth for this project (see
CLAUDE.md). Nothing in this module talks to SQLite — SQLite is a
disposable, regenerable projection of what lives here.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterator


class JsonlStoreError(Exception):
    """Raised on malformed JSONL content or a store-integrity violation."""


def iter_records(path: Path) -> Iterator[dict[str, Any]]:
    """Yield each record in `path`. Blank lines are skipped.

    Raises JsonlStoreError naming the file and line number on malformed
    JSON, rather than silently skipping corrupt data.
    """
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                yield json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise JsonlStoreError(f"{path}:{lineno}: invalid JSON ({exc})") from exc


def read_records(path: Path) -> list[dict[str, Any]]:
    return list(iter_records(path))


def _validate_jsonl_text(text: str, context: str) -> None:
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise JsonlStoreError(f"{context}:{lineno}: invalid JSON ({exc})") from exc


def atomic_write(path: Path, records: list[dict[str, Any]]) -> None:
    """Overwrite `path` with `records`, one JSON object per line.

    Writes to a temp file in the same directory, validates every line
    parses back as JSON, then replaces the target file in one step so a
    crash mid-write can never leave a truncated/corrupt store file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    _validate_jsonl_text(text, context=f"{path} (pending write)")

    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as tmp:
            tmp.write(text)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def record_exists(path: Path, id_field: str, id_value: Any) -> bool:
    return any(r.get(id_field) == id_value for r in iter_records(path))


def find_by_id(path: Path, id_field: str, id_value: Any) -> dict[str, Any] | None:
    for record in iter_records(path):
        if record.get(id_field) == id_value:
            return record
    return None


def find_all(path: Path, field: str, value: Any) -> list[dict[str, Any]]:
    return [r for r in iter_records(path) if r.get(field) == value]


def append_record(path: Path, record: dict[str, Any], id_field: str | None = None) -> None:
    """Append `record` as a new JSONL line.

    If `id_field` is given and a record with the same ID already exists,
    raises JsonlStoreError instead of writing a duplicate (CLAUDE.md rule
    11: never register the same entity twice under a new internal ID).
    """
    if id_field is not None:
        id_value = record.get(id_field)
        if id_value is not None and record_exists(path, id_field, id_value):
            raise JsonlStoreError(f"{path}: record with {id_field}={id_value!r} already exists")

    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False)
    _validate_jsonl_text(line, context=f"{path} (pending append)")
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")


def update_record(
    path: Path,
    id_field: str,
    id_value: Any,
    updater: Callable[[dict[str, Any]], dict[str, Any]],
) -> bool:
    """Replace the record matching `id_value` with `updater(record)`.

    Rewrites the whole file atomically. Returns True if a record was
    found and updated, False otherwise. This is for the rare case of
    correcting metadata (e.g. an account's display_name) — it must never
    be used to silently overwrite a metric_snapshot's measured values
    (CLAUDE.md rule 4: snapshots are append-only).
    """
    records = read_records(path)
    found = False
    updated: list[dict[str, Any]] = []
    for record in records:
        if record.get(id_field) == id_value:
            updated.append(updater(record))
            found = True
        else:
            updated.append(record)
    if found:
        atomic_write(path, updated)
    return found
