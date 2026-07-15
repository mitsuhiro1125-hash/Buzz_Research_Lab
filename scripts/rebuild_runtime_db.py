#!/usr/bin/env python3
"""Rebuilds data/runtime/sns_buzz.sqlite from data/store/*.jsonl.

    python scripts/rebuild_runtime_db.py [--force]

This is the single most important reproducibility guarantee in this
project (CLAUDE.md rule 13): delete data/runtime/sns_buzz.sqlite at any
time and this script recreates it, byte-for-byte equivalent in content,
purely from the persistent JSONL stores. It never modifies
data/store/*.jsonl.

By default this refuses to rebuild if data/store/*.jsonl has ERROR-level
validation issues (e.g. a post referencing an account that doesn't
exist) since inserting that into SQLite would just hide the problem.
Pass --force to rebuild anyway (WARNINGs never block).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import database, validation  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="rebuild even if ERROR-level issues are found")
    args = parser.parse_args()

    issues = validation.validate_all()
    errors = [i for i in issues if i.level == "ERROR"]
    warnings = [i for i in issues if i.level == "WARNING"]

    if errors and not args.force:
        print(f"Refusing to rebuild: {len(errors)} ERROR-level issue(s) in data/store/*.jsonl")
        for issue in errors[:30]:
            print("  " + issue.format())
        print("\nFix the data, or re-run with --force to rebuild anyway.")
        return 1

    if errors and args.force:
        print(f"WARNING: rebuilding despite {len(errors)} ERROR-level issue(s) (--force)")
    if warnings:
        print(f"{len(warnings)} WARNING-level issue(s) found (not blocking):")
        for issue in warnings[:10]:
            print("  " + issue.format())

    counts = database.rebuild()
    print(f"\nRebuilt {database.SQLITE_PATH}")
    for table, n in counts.items():
        print(f"  {table}: {n} row(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
