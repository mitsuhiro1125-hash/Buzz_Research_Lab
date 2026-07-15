#!/usr/bin/env python3
"""Validates data/store/*.jsonl and prints ERROR/WARNING issues.

    python scripts/validate_data.py

Exit code is 1 if any ERROR-level issue is found (WARNINGs never fail
the run). See src/sns_buzz_lab/validation.py for the full checklist.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import validation  # noqa: E402


def main() -> int:
    issues = validation.validate_all()
    errors = [i for i in issues if i.level == "ERROR"]
    warnings = [i for i in issues if i.level == "WARNING"]

    if not issues:
        print("validation: OK, no issues found.")
        return 0

    if errors:
        print(f"ERROR ({len(errors)}):")
        for issue in errors:
            print("  " + issue.format())
    if warnings:
        print(f"WARNING ({len(warnings)}):")
        for issue in warnings:
            print("  " + issue.format())

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
