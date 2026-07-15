#!/usr/bin/env python3
"""Bootstraps a fresh checkout of this repository (or a new Claude Code
cloud environment) into a working state.

Run this first, in any environment, before anything else:

    python scripts/bootstrap.py

What it does (all idempotent — safe to re-run):
  1. Ensure every expected directory exists.
  2. Ensure every data/store/*.jsonl file exists (empty file if missing).
  3. Ensure inbox/*.csv exist with correct headers.
  4. Ensure state/*.json exist with sane defaults.
  5. Confirm every config/*.yaml loads without error.
  6. Rebuild data/runtime/sns_buzz.sqlite from data/store/*.jsonl.
  7. Run basic data validation and print a summary.

It never deletes or overwrites existing data/store/*.jsonl content.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, database, validation  # noqa: E402

MANUAL_URLS_HEADER = ["url", "platform", "added_at", "added_by", "note", "status"]
OWN_POST_METRICS_HEADER = [
    "platform", "url", "published_at", "title", "pattern_id", "views", "impressions",
    "reach", "non_follower_reach", "likes", "comments", "shares", "saves",
    "profile_visits", "followers_gained", "website_clicks", "inquiries", "bookings",
    "captured_at",
]

DEFAULT_LAST_RUN = {"last_daily_run": None, "last_weekly_run": None, "last_successful_run": None}
DEFAULT_PENDING_FOLLOWUPS = {"posts": []}


def ensure_csv(path: Path, header: list[str]) -> str:
    if path.exists():
        return "exists"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
    return "created"


def ensure_json(path: Path, default: dict) -> str:
    if path.exists():
        return "exists"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(default, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "created"


def ensure_store_files() -> list[str]:
    created = []
    for name, path in config.STORE_FILES.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.touch()
            created.append(name)
    return created


def ensure_gitkeep(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    keep = path / ".gitkeep"
    if not any(path.iterdir()):
        keep.touch()


def main() -> int:
    print("=== SNS Buzz Research Lab: bootstrap ===")

    config.ensure_directories()
    print("[1/7] directories: OK")

    created_stores = ensure_store_files()
    if created_stores:
        print(f"[2/7] data/store/*.jsonl: created {created_stores}")
    else:
        print("[2/7] data/store/*.jsonl: all present")

    ensure_gitkeep(config.RUNTIME_DIR)
    ensure_gitkeep(config.LOGS_DIR)

    m1 = ensure_csv(config.MANUAL_URLS_PATH, MANUAL_URLS_HEADER)
    m2 = ensure_csv(config.OWN_POST_METRICS_PATH, OWN_POST_METRICS_HEADER)
    print(f"[3/7] inbox CSVs: manual_urls.csv={m1}, own_post_metrics.csv={m2}")

    s1 = ensure_json(config.LAST_RUN_PATH, DEFAULT_LAST_RUN)
    s2 = ensure_json(config.PENDING_FOLLOWUPS_PATH, DEFAULT_PENDING_FOLLOWUPS)
    print(f"[4/7] state files: last_run.json={s1}, pending_followups.json={s2}")

    try:
        config.load_project()
        config.load_sources()
        config.load_scoring()
        config.load_taxonomy()
        config.load_watch_accounts()
        config.load_keywords_ja()
        config.load_keywords_en()
        print("[5/7] config/*.yaml: all load OK")
    except Exception as exc:  # noqa: BLE001 - surface any config error to the user
        print(f"[5/7] config/*.yaml: FAILED — {exc}")
        return 1

    issues = validation.validate_all()
    errors = [i for i in issues if i.level == "ERROR"]
    if errors:
        print(f"[6/7] validation: {len(errors)} ERROR(s) found — skipping SQLite rebuild")
        for issue in errors[:20]:
            print("   " + issue.format())
        return 1
    print(f"[6/7] validation: OK ({len(issues)} warning(s))")

    counts = database.rebuild()
    print(f"[7/7] SQLite rebuilt at {config.SQLITE_PATH}")
    for table, n in counts.items():
        print(f"   {table}: {n} row(s)")

    print("\nbootstrap complete. This environment is ready to use.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
