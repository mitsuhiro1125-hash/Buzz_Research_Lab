from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sns_buzz_lab import validation


def _write_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def make_store_files(tmp_path):
    names = [
        "accounts", "posts", "metric_snapshots", "post_analyses", "patterns",
        "pattern_links", "ideas", "own_posts", "own_post_snapshots",
    ]
    files = {name: tmp_path / f"{name}.jsonl" for name in names}
    for path in files.values():
        path.touch()
    return files


def test_is_valid_url():
    assert validation.is_valid_url("https://example.com/test-post-001") is True
    assert validation.is_valid_url("not a url") is False
    assert validation.is_valid_url(None) is False
    assert validation.is_valid_url("") is False


def test_is_future():
    now = datetime(2026, 7, 14, tzinfo=timezone.utc)
    future = (now + timedelta(days=1)).isoformat()
    past = (now - timedelta(days=1)).isoformat()
    assert validation.is_future(future, now=now) is True
    assert validation.is_future(past, now=now) is False


def test_negative_numbers_flagged_as_error(tmp_path):
    files = make_store_files(tmp_path)
    _write_jsonl(files["accounts"], [{"account_id": "ACC-000001", "platform": "instagram", "follower_count": -5}])
    issues = validation.validate_all(files)
    assert any(i.level == "ERROR" and i.field == "follower_count" for i in issues)


def test_missing_required_id_is_error(tmp_path):
    files = make_store_files(tmp_path)
    _write_jsonl(files["posts"], [{"platform": "instagram", "canonical_url": "https://example.com/test-post-001"}])
    issues = validation.validate_all(files)
    assert any(i.level == "ERROR" and i.field == "post_id" for i in issues)


def test_invalid_url_is_error_for_posts(tmp_path):
    files = make_store_files(tmp_path)
    _write_jsonl(files["posts"], [{"post_id": "POST-000001", "platform": "instagram", "canonical_url": "not-a-url"}])
    issues = validation.validate_all(files)
    assert any(i.level == "ERROR" and i.field == "canonical_url" for i in issues)


def test_future_published_at_is_error(tmp_path):
    files = make_store_files(tmp_path)
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    _write_jsonl(files["posts"], [{
        "post_id": "POST-000001", "platform": "instagram",
        "canonical_url": "https://example.com/test-post-001", "published_at": future,
    }])
    issues = validation.validate_all(files)
    assert any(i.level == "ERROR" and i.field == "published_at" for i in issues)


def test_unknown_reference_is_error(tmp_path):
    files = make_store_files(tmp_path)
    _write_jsonl(files["metric_snapshots"], [{
        "snapshot_id": "SNAP-000001", "post_id": "POST-999999", "captured_at": "2026-07-14T00:00:00+00:00",
    }])
    issues = validation.validate_all(files)
    assert any(i.level == "ERROR" and "unknown post_id" in i.message for i in issues)


def test_corrupt_jsonl_reported_as_error(tmp_path):
    files = make_store_files(tmp_path)
    files["posts"].write_text('{"post_id": "POST-000001"}\nTHIS IS NOT JSON\n', encoding="utf-8")
    issues = validation.validate_all(files)
    assert any(i.level == "ERROR" and "corrupt JSONL" in i.message for i in issues)


def test_valid_minimal_dataset_has_no_errors(tmp_path):
    files = make_store_files(tmp_path)
    _write_jsonl(files["accounts"], [{
        "account_id": "ACC-000001", "platform": "instagram", "url": "https://example.com/acc",
        "follower_count": 1000,
    }])
    _write_jsonl(files["posts"], [{
        "post_id": "POST-000001", "platform": "instagram", "account_id": "ACC-000001",
        "canonical_url": "https://example.com/test-post-001",
        "published_at": "2026-07-01T00:00:00+00:00",
    }])
    issues = validation.validate_all(files)
    errors = [i for i in issues if i.level == "ERROR"]
    assert errors == []
