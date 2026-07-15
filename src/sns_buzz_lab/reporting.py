"""Small helpers shared by scripts/generate_weekly_report.py.

Keeps Markdown formatting (numbers, tables, missing-data placeholders)
in one place so every report section renders "N/A"/"データなし"
consistently instead of ad hoc strings scattered across scripts.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import REPORTS_DIR


def format_number(value: Any, suffix: str = "") -> str:
    if value is None:
        return "データなし"
    if isinstance(value, float):
        if value.is_integer():
            value = int(value)
        else:
            return f"{value:,.2f}{suffix}"
    return f"{value:,}{suffix}"


def format_multiplier(value: float | None) -> str:
    if value is None:
        return "算出不能（比較対象データ不足）"
    return f"{value:.1f}倍"


def format_score(value: float | None) -> str:
    if value is None:
        return "算出不能"
    return f"{value:.1f} / 100"


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        cells = [str(c) if c is not None else "データなし" for c in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def report_week_dir(year: int, week: int) -> Path:
    return REPORTS_DIR / f"{year}-W{week:02d}"


def write_report(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
