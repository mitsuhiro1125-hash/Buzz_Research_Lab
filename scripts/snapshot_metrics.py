#!/usr/bin/env python3
"""Identifies which posts are due for a follow-up metric re-observation
and updates state/pending_followups.json accordingly.

    python scripts/snapshot_metrics.py

Follow-up checkpoints come from config/project.yaml (`tracking.followup_hours`,
default 24h/72h/168h after publish). This script does NOT fetch new
metrics itself — no automated collector exists yet for any platform
(see config/sources.yaml). It only tells you what's due, so a human (or
a future collector) can act on it via inbox/manual_urls.csv-style manual
entry, or by adding a metric_snapshot manually. This keeps it honest:
it never fabricates a snapshot.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config  # noqa: E402
from sns_buzz_lab.jsonl_store import read_records  # noqa: E402
from sns_buzz_lab.utils import hours_between, now_iso  # noqa: E402

TOLERANCE_HOURS = 6  # a checkpoint within +/- this many hours counts as "already captured"


def due_checkpoints(post: dict, snapshots: list[dict], checkpoints_hours: list[int], now_iso_str: str) -> list[int]:
    published_at = post.get("published_at")
    if not published_at:
        return []
    try:
        age_now = hours_between(published_at, now_iso_str)
    except ValueError:
        return []

    captured_ages = []
    for snap in snapshots:
        captured_at = snap.get("captured_at")
        if not captured_at:
            continue
        try:
            captured_ages.append(hours_between(published_at, captured_at))
        except ValueError:
            continue

    due = []
    for checkpoint in checkpoints_hours:
        if age_now < checkpoint:
            continue  # not old enough yet
        already_captured = any(abs(a - checkpoint) <= TOLERANCE_HOURS for a in captured_ages)
        if not already_captured:
            due.append(checkpoint)
    return due


def main() -> int:
    project_cfg = config.load_project()
    checkpoints_hours = project_cfg.get("tracking", {}).get("followup_hours", [24, 72, 168])

    posts = read_records(config.STORE_FILES["posts"])
    all_snapshots = read_records(config.STORE_FILES["metric_snapshots"])
    snapshots_by_post: dict[str, list[dict]] = {}
    for snap in all_snapshots:
        snapshots_by_post.setdefault(snap.get("post_id"), []).append(snap)

    now = now_iso()
    pending = []
    for post in posts:
        due = due_checkpoints(post, snapshots_by_post.get(post["post_id"], []), checkpoints_hours, now)
        if due:
            pending.append({
                "post_id": post["post_id"],
                "canonical_url": post.get("canonical_url"),
                "platform": post.get("platform"),
                "published_at": post.get("published_at"),
                "due_checkpoints_hours": due,
            })

    config.PENDING_FOLLOWUPS_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.PENDING_FOLLOWUPS_PATH.write_text(
        json.dumps({"generated_at": now, "posts": pending}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if not pending:
        print("no posts are due for a follow-up re-observation right now.")
    else:
        print(f"{len(pending)} post(s) due for manual re-observation (see state/pending_followups.json):")
        for item in pending[:20]:
            print(f"  {item['post_id']} ({item['platform']}) checkpoints={item['due_checkpoints_hours']}h — {item['canonical_url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
