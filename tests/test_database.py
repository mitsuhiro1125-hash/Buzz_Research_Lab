from __future__ import annotations

import json

from sns_buzz_lab import database
from sns_buzz_lab.config import SCHEMA_PATH


def _write_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def make_store_files(tmp_path):
    names = [
        "runs", "accounts", "posts", "metric_snapshots", "post_analyses", "patterns",
        "pattern_links", "ideas", "own_posts", "own_post_snapshots",
    ]
    files = {name: tmp_path / f"{name}.jsonl" for name in names}
    for path in files.values():
        path.touch()
    return files


def seed_minimal_dataset(files):
    _write_jsonl(files["accounts"], [{
        "account_id": "ACC-000001", "platform": "instagram", "handle": "@sample",
        "follower_count": 1000, "fixed_watch": True,
    }])
    _write_jsonl(files["posts"], [{
        "post_id": "POST-000001", "platform": "instagram", "account_id": "ACC-000001",
        "canonical_url": "https://example.com/test-post-001",
        "published_at": "2026-07-01T00:00:00+00:00",
    }])
    _write_jsonl(files["metric_snapshots"], [{
        "snapshot_id": "SNAP-000001", "post_id": "POST-000001",
        "captured_at": "2026-07-02T00:00:00+00:00", "views": 20000, "confidence": "HIGH",
    }])
    _write_jsonl(files["post_analyses"], [{
        "analysis_id": "ANALYSIS-000001", "post_id": "POST-000001",
        "secondary_emotions": ["surprise", "curiosity"],
    }])
    _write_jsonl(files["patterns"], [{"pattern_id": "PATTERN-001", "pattern_name": "TEST DATA pattern", "evidence_count": 1}])
    _write_jsonl(files["pattern_links"], [{"post_id": "POST-000001", "pattern_id": "PATTERN-001", "is_primary": True}])
    _write_jsonl(files["ideas"], [{
        "idea_id": "IDEA-2026W29-001", "required_materials": ["洗車道具"], "required_people": ["整備士"],
    }])


def test_rebuild_creates_all_tables(tmp_path):
    files = make_store_files(tmp_path)
    sqlite_path = tmp_path / "runtime" / "sns_buzz.sqlite"
    counts = database.rebuild(sqlite_path=sqlite_path, schema_path=SCHEMA_PATH, store_files=files)

    expected_tables = {
        "runs", "accounts", "posts", "metric_snapshots", "post_analyses", "patterns",
        "pattern_links", "ideas", "own_posts", "own_post_snapshots", "research_scores",
    }
    # rebuild() only populates tables that have a JSONL source; research_scores is
    # derived data written separately by scripts/calculate_scores.py.
    assert set(counts.keys()) == expected_tables - {"research_scores"}

    conn = database.connect(sqlite_path)
    try:
        tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert expected_tables.issubset(tables)
        fk_status = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        assert fk_status == 1
        indexes = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
        assert "idx_posts_account_id" in indexes
    finally:
        conn.close()


def test_rebuild_does_not_modify_jsonl_store(tmp_path):
    files = make_store_files(tmp_path)
    seed_minimal_dataset(files)
    before = {name: path.read_text(encoding="utf-8") for name, path in files.items()}

    sqlite_path = tmp_path / "runtime" / "sns_buzz.sqlite"
    database.rebuild(sqlite_path=sqlite_path, schema_path=SCHEMA_PATH, store_files=files)

    after = {name: path.read_text(encoding="utf-8") for name, path in files.items()}
    assert before == after


def test_rebuild_is_reproducible_after_deleting_sqlite(tmp_path):
    files = make_store_files(tmp_path)
    seed_minimal_dataset(files)
    sqlite_path = tmp_path / "runtime" / "sns_buzz.sqlite"

    counts_1 = database.rebuild(sqlite_path=sqlite_path, schema_path=SCHEMA_PATH, store_files=files)
    conn = database.connect(sqlite_path)
    try:
        post_row_1 = dict(conn.execute("SELECT * FROM posts WHERE post_id = 'POST-000001'").fetchone())
    finally:
        conn.close()

    assert sqlite_path.exists()
    sqlite_path.unlink()
    assert not sqlite_path.exists()

    counts_2 = database.rebuild(sqlite_path=sqlite_path, schema_path=SCHEMA_PATH, store_files=files)
    conn = database.connect(sqlite_path)
    try:
        post_row_2 = dict(conn.execute("SELECT * FROM posts WHERE post_id = 'POST-000001'").fetchone())
    finally:
        conn.close()

    assert counts_1 == counts_2
    assert post_row_1 == post_row_2


def test_json_encoded_list_fields_round_trip(tmp_path):
    files = make_store_files(tmp_path)
    seed_minimal_dataset(files)
    sqlite_path = tmp_path / "runtime" / "sns_buzz.sqlite"
    database.rebuild(sqlite_path=sqlite_path, schema_path=SCHEMA_PATH, store_files=files)

    conn = database.connect(sqlite_path)
    try:
        row = conn.execute("SELECT secondary_emotions FROM post_analyses WHERE analysis_id = 'ANALYSIS-000001'").fetchone()
        assert json.loads(row["secondary_emotions"]) == ["surprise", "curiosity"]
    finally:
        conn.close()
