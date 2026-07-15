#!/usr/bin/env python3
"""Runs the full weekly pipeline (spec section 28):

    1. Run開始記録        6. 重複排除            11. CSV export
    2. 設定読込            7. 永続JSONL検証        12. 週次レポート生成
    3. 手動URL取込         8. SQLite再構築         13. 永続データ更新（state）
    4. 自社投稿数値取込    9. スコア計算           14. Run完了記録
    5. Raw data正規化      10. 研究対象選定

    python scripts/run_weekly_pipeline.py
    python scripts/run_weekly_pipeline.py --dry-run

--dry-run performs every read-only/validation step for real (so you can
see accurate numbers) but skips every step that writes to data/store/,
inbox/*.csv, data/exports/, reports/, or state/ — it only prints what
would happen. data/runtime/sns_buzz.sqlite may still be rebuilt in
dry-run mode since it is disposable, not the source of truth.

If step 7 (validation) finds ERROR-level issues, the pipeline stops
before touching SQLite — CLAUDE.md rule 14: never risk corrupting
persistent data by building on top of known-bad data.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, ids  # noqa: E402
from sns_buzz_lab.jsonl_store import append_record, update_record  # noqa: E402
from sns_buzz_lab.utils import now_iso, today_str  # noqa: E402

SCRIPTS_DIR = Path(__file__).resolve().parent


def run_script(name: str, *args: str) -> int:
    print(f"  -> python scripts/{name} {' '.join(args)}".rstrip())
    result = subprocess.run([sys.executable, str(SCRIPTS_DIR / name), *args])
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    dry = args.dry_run

    runs_path = config.STORE_FILES["runs"]
    date_str = today_str()
    the_run_id = None
    error_count = 0

    print(f"=== run_weekly_pipeline (dry_run={dry}) ===")

    # 1. Run開始記録
    if not dry:
        the_run_id = ids.run_id(runs_path, date_str, "WEEKLY")
        append_record(
            runs_path,
            {
                "run_id": the_run_id, "run_type": "WEEKLY", "started_at": now_iso(),
                "completed_at": None, "status": "RUNNING", "candidates_found": None,
                "candidates_analyzed": None, "error_count": 0, "notes": None,
            },
            id_field="run_id",
        )
        print(f"[1/14] run started: {the_run_id}")
    else:
        print("[1/14] [DRY RUN] would create a runs.jsonl entry")

    # 2. 設定読込
    project_cfg = config.load_project()
    print("[2/14] config loaded OK")

    # 3. 手動URL取込
    if dry:
        print("[3/14] [DRY RUN] skip import_manual_urls.py (would write to posts.jsonl)")
    else:
        if run_script("import_manual_urls.py") != 0:
            error_count += 1
        print("[3/14] manual URLs imported")

    # 4. 自社投稿数値取込
    if dry:
        print("[4/14] [DRY RUN] skip import_own_metrics.py (would write to own_posts/own_post_snapshots)")
    else:
        if run_script("import_own_metrics.py") != 0:
            error_count += 1
        print("[4/14] own post metrics imported")

    # 5. Raw data正規化
    if dry:
        print("[5/14] [DRY RUN] skip normalize.py (would write *.normalized.jsonl)")
    else:
        if run_script("normalize.py", "--date", date_str) != 0:
            error_count += 1
        print("[5/14] raw data normalized")

    # 6. 重複排除
    if dry:
        print("[6/14] [DRY RUN] skip deduplicate.py (would write to posts.jsonl)")
    else:
        if run_script("deduplicate.py", "--date", date_str) != 0:
            error_count += 1
        print("[6/14] deduplication complete")

    # 7. 永続JSONL検証
    validate_rc = run_script("validate_data.py")
    print(f"[7/14] validation exit code: {validate_rc}")
    if validate_rc != 0:
        print("STOPPING: ERROR-level validation issues found. Persistent data will not be rebuilt into SQLite.")
        status = "FAILED"
        error_count += 1
        if not dry:
            update_record(
                runs_path, "run_id", the_run_id,
                lambda r: {**r, "completed_at": now_iso(), "status": status, "error_count": error_count},
            )
        return 1

    # 8. SQLite再構築 (safe even in dry-run: data/runtime/ is disposable, not source of truth)
    if run_script("rebuild_runtime_db.py") != 0:
        error_count += 1
    print("[8/14] SQLite rebuilt")

    # 9. スコア計算 (writes only to disposable SQLite research_scores table)
    if run_script("calculate_scores.py") != 0:
        error_count += 1
    print("[9/14] scores calculated")

    # 10. 研究対象選定
    if dry:
        print("[10/14] [DRY RUN] skip select_research_candidates.py (would write data/exports/*.csv)")
    else:
        if run_script("select_research_candidates.py", "--limit", str(project_cfg["research"]["deep_analysis_target"])) != 0:
            error_count += 1
        print("[10/14] research candidates selected")

    # 11. CSV export
    if dry:
        print("[11/14] [DRY RUN] skip generate_exports.py (would write data/exports/*.csv)")
    else:
        if run_script("generate_exports.py") != 0:
            error_count += 1
        print("[11/14] exports generated")

    # 12. 週次レポート生成
    if dry:
        print("[12/14] [DRY RUN] skip generate_weekly_report.py (would write reports/YYYY-WXX/*)")
    else:
        report_args = ["--run-id", the_run_id] if the_run_id else []
        if run_script("generate_weekly_report.py", *report_args) != 0:
            error_count += 1
        print("[12/14] weekly report generated")

    # 13. 永続データ更新（state）
    if dry:
        print("[13/14] [DRY RUN] skip state/last_run.json update")
    else:
        last_run = json.loads(config.LAST_RUN_PATH.read_text(encoding="utf-8")) if config.LAST_RUN_PATH.exists() else {}
        completed_at = now_iso()
        last_run["last_weekly_run"] = completed_at
        if error_count == 0:
            last_run["last_successful_run"] = completed_at
        config.LAST_RUN_PATH.write_text(json.dumps(last_run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("[13/14] state/last_run.json updated")

    # 14. Run完了記録
    status = "SUCCESS" if error_count == 0 else "PARTIAL"
    if not dry:
        update_record(
            runs_path, "run_id", the_run_id,
            lambda r: {**r, "completed_at": now_iso(), "status": status, "error_count": error_count},
        )
        print(f"[14/14] run completed: status={status} error_count={error_count}")
    else:
        print(f"[14/14] [DRY RUN] would mark run status={status} error_count={error_count}")

    print(f"=== run_weekly_pipeline complete: status={status} ===")
    return 0 if status in ("SUCCESS", "PARTIAL") else 1


if __name__ == "__main__":
    raise SystemExit(main())
