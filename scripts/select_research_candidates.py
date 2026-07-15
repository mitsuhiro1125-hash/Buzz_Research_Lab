#!/usr/bin/env python3
"""Selects the top research candidates by Research Priority Score and
writes them to data/exports/research_candidates_<date>.csv.

    python scripts/select_research_candidates.py [--limit 30]

Requires scripts/calculate_scores.py to have already populated the
`research_scores` table in data/runtime/sns_buzz.sqlite.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, database  # noqa: E402
from sns_buzz_lab.utils import today_str  # noqa: E402

CSV_COLUMNS = [
    "post_id", "platform", "account_id", "canonical_url", "published_at",
    "research_priority_score", "outlier_multiplier", "buzz_label", "velocity_bucket",
    "target_value", "metric_field", "sufficient_baseline",
]


def select_candidates(conn, limit: int) -> list[dict]:
    rows = conn.execute(
        f"""
        SELECT p.post_id, p.platform, p.account_id, p.canonical_url, p.published_at,
               rs.research_priority_score, rs.outlier_multiplier, rs.buzz_label,
               rs.velocity_bucket, rs.target_value, rs.metric_field, rs.sufficient_baseline
        FROM research_scores rs
        JOIN posts p ON p.post_id = rs.post_id
        WHERE rs.research_priority_score IS NOT NULL
        ORDER BY rs.research_priority_score DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=None, help="defaults to research.deep_analysis_target in project.yaml")
    args = parser.parse_args()

    if not config.SQLITE_PATH.exists():
        print(f"{config.SQLITE_PATH} not found. Run scripts/rebuild_runtime_db.py and scripts/calculate_scores.py first.")
        return 1

    limit = args.limit or config.load_project()["research"]["deep_analysis_target"]

    conn = database.connect()
    try:
        candidates = select_candidates(conn, limit)
    finally:
        conn.close()

    config.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = config.EXPORTS_DIR / f"research_candidates_{today_str()}.csv"
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in candidates:
            writer.writerow({k: row.get(k) for k in CSV_COLUMNS})

    print(f"selected {len(candidates)} candidate(s) -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
