"""Rebuilds data/runtime/sns_buzz.sqlite from data/store/*.jsonl.

SQLite here is purely a regenerable analysis projection (see CLAUDE.md).
This module never writes back to data/store/ — it only reads from it.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .config import SCHEMA_PATH, SQLITE_PATH, STORE_FILES
from .jsonl_store import iter_records

# Column order per table, matching db/schema.sql. Kept explicit (rather
# than introspected) so a JSONL record with unexpected extra keys can't
# silently insert into the wrong column.
TABLE_COLUMNS: dict[str, list[str]] = {
    "runs": [
        "run_id", "run_type", "started_at", "completed_at", "status",
        "candidates_found", "candidates_analyzed", "error_count", "notes",
    ],
    "accounts": [
        "account_id", "platform", "external_account_id", "handle", "display_name",
        "url", "category", "country", "language", "follower_count",
        "follower_count_captured_at", "fixed_watch", "first_seen_at", "last_seen_at",
        "created_at", "updated_at",
    ],
    "posts": [
        "post_id", "platform", "external_post_id", "canonical_url", "account_id",
        "published_at", "discovered_at", "text", "title", "language", "country",
        "media_type", "duration_seconds", "source_type", "source_query",
        "primary_category", "created_at", "updated_at",
    ],
    "metric_snapshots": [
        "snapshot_id", "post_id", "captured_at", "post_age_hours", "views",
        "impressions", "likes", "comments", "shares", "saves", "reposts",
        "bookmarks", "follower_count", "metric_source", "confidence", "created_at",
    ],
    "post_analyses": [
        "analysis_id", "post_id", "analysis_version", "analyzed_at", "surface_topic",
        "hook", "structure", "curiosity_gap", "primary_emotion", "secondary_emotions",
        "payoff", "comment_trigger", "share_trigger", "save_trigger", "rewatch_trigger",
        "why_it_worked", "buzz_essence", "novelty_score", "analysis_confidence", "model_name",
    ],
    "patterns": [
        "pattern_id", "pattern_name", "definition", "basic_structure", "primary_emotion",
        "viewer_motivation", "share_motivation", "save_motivation", "pattern_status",
        "first_seen_at", "last_seen_at", "evidence_count", "confidence", "created_at", "updated_at",
    ],
    "pattern_links": ["post_id", "pattern_id", "relevance_score", "is_primary", "linked_at"],
    "ideas": [
        "idea_id", "created_at", "source_post_id", "source_pattern_id", "title", "concept",
        "hook", "structure", "required_materials", "required_people", "difficulty",
        "cost_level", "recommended_duration", "recommended_platform", "target_emotion",
        "primary_kpi", "success_hypothesis", "risks", "originality_method", "status",
    ],
    "own_posts": [
        "own_post_id", "platform", "external_post_id", "canonical_url", "published_at",
        "title", "concept", "pattern_id", "idea_id", "campaign", "created_at",
    ],
    "own_post_snapshots": [
        "snapshot_id", "own_post_id", "captured_at", "post_age_hours", "views",
        "impressions", "reach", "non_follower_reach", "likes", "comments", "shares",
        "saves", "reposts", "profile_visits", "followers_gained", "website_clicks",
        "inquiries", "bookings", "revenue_attributed", "created_at",
    ],
}

# Fields that are stored as JSON-encoded TEXT in SQLite because they're
# lists in the JSONL record.
JSON_ENCODED_FIELDS = {"secondary_emotions", "required_materials", "required_people"}

# Fields that are booleans in JSONL but INTEGER in SQLite.
BOOL_FIELDS = {"fixed_watch", "is_primary"}

STORE_TO_TABLE = {name: name for name in STORE_FILES}


def _coerce_value(field_name: str, value: Any) -> Any:
    if value is None:
        return None
    if field_name in JSON_ENCODED_FIELDS:
        return json.dumps(value, ensure_ascii=False)
    if field_name in BOOL_FIELDS:
        return 1 if value else 0
    return value


def connect(sqlite_path: Path = SQLITE_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(sqlite_path))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def rebuild(
    sqlite_path: Path = SQLITE_PATH,
    schema_path: Path = SCHEMA_PATH,
    store_files: dict[str, Path] | None = None,
) -> dict[str, int]:
    """Delete and recreate `sqlite_path` from `store_files` (defaults to
    the canonical data/store/*.jsonl set). Returns {table: row_count}.

    Does not touch store_files — read-only with respect to the JSONL
    persistent store, per CLAUDE.md.
    """
    store_files = store_files or STORE_FILES
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    if sqlite_path.exists():
        sqlite_path.unlink()

    conn = connect(sqlite_path)
    try:
        schema_sql = schema_path.read_text(encoding="utf-8")
        conn.executescript(schema_sql)

        counts: dict[str, int] = {}
        for store_name, table in STORE_TO_TABLE.items():
            columns = TABLE_COLUMNS[table]
            path = store_files[store_name]
            rows = []
            for record in iter_records(path):
                rows.append(tuple(_coerce_value(col, record.get(col)) for col in columns))
            if rows:
                placeholders = ", ".join(["?"] * len(columns))
                col_list = ", ".join(columns)
                conn.executemany(
                    f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})", rows
                )
            counts[table] = len(rows)
        conn.commit()
        return counts
    finally:
        conn.close()
