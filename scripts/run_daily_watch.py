#!/usr/bin/env python3
"""Daily watch: run_id start -> check sources -> normalize/dedupe any raw
data collected today -> check follow-up schedule -> update state.

    python scripts/run_daily_watch.py

No automated collector exists yet for any SNS (see config/sources.yaml —
everything is `manual` or `not_implemented`). This script does not
fabricate collection. What it actually does today:

  1. Reports which sources are enabled/manual/not_implemented.
  2. If data/raw/<today>/*.jsonl exists (e.g. from a future collector,
     or manually placed raw dumps), normalizes and deduplicates it into
     data/store/posts.jsonl.
  3. Refreshes state/pending_followups.json (which already-tracked posts
     are due for a manual re-observation).
  4. Records a `runs` entry and updates state/last_run.json.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, ids  # noqa: E402
from sns_buzz_lab.jsonl_store import append_record, read_records, update_record  # noqa: E402
from sns_buzz_lab.utils import now_iso, today_str  # noqa: E402

SCRIPTS_DIR = Path(__file__).resolve().parent


def run_script(name: str, *args: str) -> int:
    result = subprocess.run([sys.executable, str(SCRIPTS_DIR / name), *args])
    return result.returncode


def main() -> int:
    runs_path = config.STORE_FILES["runs"]
    date_str = today_str()
    run_type = "DAILY"
    the_run_id = ids.run_id(runs_path, date_str, run_type)
    started_at = now_iso()
    append_record(
        runs_path,
        {
            "run_id": the_run_id, "run_type": run_type, "started_at": started_at,
            "completed_at": None, "status": "RUNNING", "candidates_found": None,
            "candidates_analyzed": None, "error_count": 0, "notes": None,
        },
        id_field="run_id",
    )
    print(f"=== run_daily_watch: {the_run_id} ===")

    sources = config.load_sources()["sources"]
    print("source status:")
    for name, cfg in sources.items():
        print(f"  {name}: enabled={cfg['enabled']} method={cfg['collection_method']}")

    error_count = 0
    raw_dir = config.RAW_DIR / date_str
    posts_before = len(read_records(config.STORE_FILES["posts"]))
    if raw_dir.exists() and any(raw_dir.glob("*.jsonl")):
        print(f"raw data found at {raw_dir} — normalizing and deduplicating...")
        if run_script("normalize.py", "--date", date_str) != 0:
            error_count += 1
        if run_script("deduplicate.py", "--date", date_str) != 0:
            error_count += 1
    else:
        print(f"no raw data at {raw_dir} — nothing to collect today (no automated source is enabled).")

    if run_script("snapshot_metrics.py") != 0:
        error_count += 1

    posts_after = len(read_records(config.STORE_FILES["posts"]))
    candidates_found = max(0, posts_after - posts_before)

    completed_at = now_iso()
    status = "SUCCESS" if error_count == 0 else "PARTIAL"
    update_record(
        runs_path, "run_id", the_run_id,
        lambda r: {**r, "completed_at": completed_at, "status": status,
                   "candidates_found": candidates_found, "error_count": error_count},
    )

    last_run = json.loads(config.LAST_RUN_PATH.read_text(encoding="utf-8")) if config.LAST_RUN_PATH.exists() else {}
    last_run["last_daily_run"] = completed_at
    if status == "SUCCESS":
        last_run["last_successful_run"] = completed_at
    config.LAST_RUN_PATH.write_text(json.dumps(last_run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"=== run_daily_watch complete: status={status} new_posts={candidates_found} errors={error_count} ===")
    return 0 if status == "SUCCESS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
