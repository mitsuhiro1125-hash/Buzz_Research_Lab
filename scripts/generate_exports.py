#!/usr/bin/env python3
"""Writes summary CSV exports (patterns, ideas, own posts) to
data/exports/, for spreadsheets / BI tools (Power BI, Looker Studio,
etc. — see CLAUDE.md "future extensions").

    python scripts/generate_exports.py

For the ranked research-candidate export specifically, use
scripts/select_research_candidates.py.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config  # noqa: E402
from sns_buzz_lab.jsonl_store import read_records  # noqa: E402
from sns_buzz_lab.utils import today_str  # noqa: E402

EXPORTS = {
    "patterns": [
        "pattern_id", "pattern_name", "pattern_status", "evidence_count",
        "confidence", "first_seen_at", "last_seen_at",
    ],
    "ideas": [
        "idea_id", "title", "status", "source_pattern_id", "source_post_id",
        "difficulty", "cost_level", "recommended_platform", "primary_kpi", "created_at",
    ],
    "own_posts": [
        "own_post_id", "platform", "canonical_url", "published_at", "title",
        "pattern_id", "idea_id", "campaign",
    ],
}


def main() -> int:
    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    date = today_str()
    for store_name, columns in EXPORTS.items():
        records = read_records(config.STORE_FILES[store_name])
        out_path = config.EXPORTS_DIR / f"{store_name}_{date}.csv"
        with out_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            for record in records:
                writer.writerow({c: record.get(c) for c in columns})
        print(f"{store_name}: {len(records)} row(s) -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
