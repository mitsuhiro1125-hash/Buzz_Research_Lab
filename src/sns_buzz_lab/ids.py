"""Human-readable, stable ID generation.

IDs are derived by scanning the relevant JSONL store for the highest
existing sequence number under a given prefix, then incrementing. IDs
are therefore always reproducible from data/store/*.jsonl alone — there
is no separate counter file that could drift out of sync with the data.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from .jsonl_store import iter_records
from .utils import iso_year_week


def _max_sequence(records: Iterable[dict], id_field: str, prefix: str, width: int) -> int:
    pattern = re.compile(rf"^{re.escape(prefix)}(\d{{{width}}})$")
    max_seq = 0
    for record in records:
        value = record.get(id_field)
        if not isinstance(value, str):
            continue
        match = pattern.match(value)
        if match:
            max_seq = max(max_seq, int(match.group(1)))
    return max_seq


def next_id(store_path: Path, id_field: str, prefix: str, width: int = 6) -> str:
    """Return the next sequential ID for `prefix`, based on `store_path`."""
    seq = _max_sequence(iter_records(store_path), id_field, prefix, width) + 1
    return f"{prefix}{seq:0{width}d}"


def account_id(store_path: Path) -> str:
    return next_id(store_path, "account_id", "ACC-", 6)


def post_id(store_path: Path) -> str:
    return next_id(store_path, "post_id", "POST-", 6)


def snapshot_id(store_path: Path) -> str:
    return next_id(store_path, "snapshot_id", "SNAP-", 6)


def analysis_id(store_path: Path) -> str:
    return next_id(store_path, "analysis_id", "ANALYSIS-", 6)


def pattern_id(store_path: Path) -> str:
    return next_id(store_path, "pattern_id", "PATTERN-", 3)


def own_post_id(store_path: Path) -> str:
    return next_id(store_path, "own_post_id", "OWNPOST-", 6)


def own_post_snapshot_id(store_path: Path) -> str:
    return next_id(store_path, "snapshot_id", "OWNSNAP-", 6)


def idea_id(store_path: Path, year: int | None = None, week: int | None = None) -> str:
    if year is None or week is None:
        year, week = iso_year_week()
    prefix = f"IDEA-{year}W{week:02d}-"
    return next_id(store_path, "idea_id", prefix, 3)


def run_id(store_path: Path, date_str: str, run_type: str) -> str:
    prefix = f"RUN-{date_str}-{run_type.upper()}-"
    return next_id(store_path, "run_id", prefix, 3)
