#!/usr/bin/env python3
"""Normalizes raw candidate records collected into data/raw/YYYY-MM-DD/.

    python scripts/normalize.py --date 2026-07-14

Raw files follow the envelope described in CLAUDE.md / README:

    {"source": "...", "collected_at": "...", "raw_payload": {...}, "normalized": false}

`raw_payload` is expected to carry post-shaped fields (platform,
external_post_id, canonical_url/url, published_at, text, title,
language, country, media_type, duration_seconds). This script cleans
those fields (ISO 8601 dates, canonical platform names, trimmed/normalized
URLs, numeric coercion) and writes `<source>.normalized.jsonl` next to
the raw file. It does not deduplicate or write to data/store/ — that is
scripts/deduplicate.py's job, orchestrated by run_daily_watch.py.

Raw files themselves are never modified in place (spec section 20: raw
data is immutable once collected).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config  # noqa: E402
from sns_buzz_lab.jsonl_store import JsonlStoreError, iter_records  # noqa: E402
from sns_buzz_lab.utils import normalize_url, today_str  # noqa: E402

PLATFORM_ALIASES = {
    "instagram": "instagram", "ig": "instagram",
    "x": "x", "twitter": "x",
    "youtube_shorts": "youtube_shorts", "youtube": "youtube_shorts", "shorts": "youtube_shorts",
    "tiktok": "tiktok",
}


def normalize_platform(value: str | None) -> str | None:
    if not value:
        return None
    return PLATFORM_ALIASES.get(value.strip().lower())


def normalize_datetime(value: str | None) -> str | None:
    """Best-effort parse to ISO 8601, preserving timezone if present.
    Returns None (never a guessed date) if it can't be parsed."""
    if not value:
        return None
    text = value.strip()
    candidates = [text, text.replace("Z", "+00:00")]
    for candidate in candidates:
        try:
            return datetime.fromisoformat(candidate).isoformat()
        except ValueError:
            continue
    return None


def normalize_candidate(raw_payload: dict) -> dict:
    """Clean one candidate post's fields. Unknown/unparseable values
    become None rather than best-guessed (CLAUDE.md rule 2)."""
    url = raw_payload.get("canonical_url") or raw_payload.get("url")
    duration = raw_payload.get("duration_seconds")
    try:
        duration = float(duration) if duration is not None else None
    except (TypeError, ValueError):
        duration = None

    return {
        "platform": normalize_platform(raw_payload.get("platform")),
        "external_post_id": (raw_payload.get("external_post_id") or None),
        "canonical_url": normalize_url(url) if url else None,
        "raw_url": url,
        "account_handle": raw_payload.get("account_handle") or raw_payload.get("handle"),
        "published_at": normalize_datetime(raw_payload.get("published_at")),
        "text": raw_payload.get("text"),
        "title": raw_payload.get("title"),
        "language": (raw_payload.get("language") or "").strip().lower() or None,
        "country": (raw_payload.get("country") or "").strip().upper() or None,
        "media_type": raw_payload.get("media_type"),
        "duration_seconds": duration,
        "source_query": raw_payload.get("source_query"),
    }


def normalize_raw_file(path: Path) -> list[dict]:
    normalized: list[dict] = []
    try:
        for envelope in iter_records(path):
            payload = envelope.get("raw_payload") or {}
            candidate = normalize_candidate(payload)
            candidate["source"] = envelope.get("source")
            candidate["collected_at"] = envelope.get("collected_at")
            normalized.append(candidate)
    except JsonlStoreError as exc:
        print(f"  skipping corrupt raw file {path}: {exc}")
    return normalized


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=today_str(), help="YYYY-MM-DD subfolder under data/raw/ (default: today)")
    args = parser.parse_args()

    raw_dir = config.RAW_DIR / args.date
    if not raw_dir.exists():
        print(f"no raw data directory at {raw_dir} — nothing to normalize.")
        return 0

    total = 0
    for raw_file in sorted(raw_dir.glob("*.jsonl")):
        if raw_file.name.endswith(".normalized.jsonl"):
            continue
        normalized = normalize_raw_file(raw_file)
        out_path = raw_dir / f"{raw_file.stem}.normalized.jsonl"
        with out_path.open("w", encoding="utf-8", newline="\n") as f:
            for record in normalized:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"  {raw_file.name}: {len(normalized)} candidate(s) -> {out_path.name}")
        total += len(normalized)

    print(f"normalize complete: {total} candidate(s) from {raw_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
