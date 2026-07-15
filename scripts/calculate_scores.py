#!/usr/bin/env python3
"""Computes outlier multiplier / buzz label / velocity / Research
Priority Score for every post's latest metric_snapshot, and stores the
result in the (regenerable) SQLite `research_scores` table.

    python scripts/calculate_scores.py

Scores are derived data — reproducible from data/store/*.jsonl at any
time — so they live only in SQLite, not in a JSONL store. This script
assumes data/runtime/sns_buzz.sqlite is already up to date; run
scripts/rebuild_runtime_db.py first if posts/snapshots have changed.

Baseline for the outlier multiplier is the account's OTHER posts'
latest primary-metric value (see scoring.PLATFORM_METRIC_PRIORITY for
which metric counts as "reach" per platform). A multiplier is only
computed when there are at least `minimum_baseline_posts` (config/scoring.yaml)
comparable posts — otherwise it's reported as unavailable, never guessed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, database, scoring  # noqa: E402
from sns_buzz_lab.utils import now_iso  # noqa: E402


def latest_snapshot_per_post(conn) -> dict[str, dict]:
    rows = conn.execute(
        """
        SELECT ms.* FROM metric_snapshots ms
        JOIN (
            SELECT post_id, MAX(captured_at) AS max_captured_at
            FROM metric_snapshots GROUP BY post_id
        ) latest ON ms.post_id = latest.post_id AND ms.captured_at = latest.max_captured_at
        """
    ).fetchall()
    return {row["post_id"]: dict(row) for row in rows}


def main() -> int:
    if not config.SQLITE_PATH.exists():
        print(f"{config.SQLITE_PATH} not found. Run scripts/rebuild_runtime_db.py first.")
        return 1

    scoring_config = config.load_scoring()
    min_baseline = scoring_config["minimum_baseline_posts"]

    conn = database.connect()
    try:
        posts = {row["post_id"]: dict(row) for row in conn.execute("SELECT * FROM posts").fetchall()}
        latest_by_post = latest_snapshot_per_post(conn)
        analyses = conn.execute(
            "SELECT post_id, MAX(analysis_id) AS analysis_id, novelty_score FROM post_analyses GROUP BY post_id"
        ).fetchall()
        novelty_by_post = {row["post_id"]: row["novelty_score"] for row in analyses}

        # Group other posts' latest primary-metric value by account_id, for baselines.
        # Keyed by (post_id, value) rather than just value, so two different posts
        # that happen to share the same metric value don't get de-duplicated away.
        account_metric_values: dict[str, list[tuple[str, float]]] = {}
        metric_field_by_post: dict[str, str | None] = {}
        value_by_post: dict[str, float | None] = {}
        for post_id, post in posts.items():
            snapshot = latest_by_post.get(post_id)
            if not snapshot:
                metric_field_by_post[post_id] = None
                value_by_post[post_id] = None
                continue
            field_name, value = scoring.primary_metric(post.get("platform"), snapshot)
            metric_field_by_post[post_id] = field_name
            value_by_post[post_id] = value
            if post.get("account_id") and value is not None:
                account_metric_values.setdefault(post["account_id"], []).append((post_id, value))

        conn.execute("DELETE FROM research_scores")

        computed = 0
        for post_id, post in posts.items():
            snapshot = latest_by_post.get(post_id)
            if not snapshot:
                continue
            account_id = post.get("account_id")
            target_value = value_by_post[post_id]
            baseline_values = [
                v for pid, v in account_metric_values.get(account_id, []) if pid != post_id
            ] if account_id else []

            outlier = scoring.outlier_multiplier(
                target_value, baseline_values, min_baseline, metric_field_by_post[post_id]
            )
            label = scoring.buzz_label(outlier.multiplier, scoring_config["buzz_labels"])
            velocity_bucket = scoring.velocity_bucket_label(
                snapshot.get("post_age_hours"), scoring_config["velocity_buckets_hours"]
            )

            engagement = scoring.engagement_score(snapshot, target_value)
            novelty_raw = novelty_by_post.get(post_id)
            novelty = (novelty_raw / 10.0) if novelty_raw is not None else None
            confidence = scoring.data_confidence_score(snapshot.get("confidence"))

            rps = scoring.research_priority_score(
                outlier, snapshot.get("post_age_hours"), target_value, engagement, novelty, confidence, scoring_config
            )

            conn.execute(
                """
                INSERT INTO research_scores (
                    post_id, snapshot_id, computed_at, metric_field, target_value,
                    baseline_median, baseline_count, sufficient_baseline, outlier_multiplier,
                    buzz_label, velocity_bucket, research_priority_score, components_json, explanation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post_id, snapshot.get("snapshot_id"), now_iso(), outlier.metric_field, target_value,
                    outlier.baseline_median, outlier.baseline_count, int(outlier.sufficient_baseline),
                    outlier.multiplier, label, velocity_bucket, rps.score,
                    json.dumps(rps.components, ensure_ascii=False), rps.explanation,
                ),
            )
            computed += 1

        conn.commit()
        print(f"calculated research_scores for {computed} post(s)")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
