from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from deduplicate import DedupeIndex, deduplicate_candidates  # noqa: E402


def test_same_external_id_is_duplicate():
    existing = [{"post_id": "POST-000001", "platform": "x", "external_post_id": "123", "canonical_url": "https://x.com/a/status/123"}]
    candidates = [{"platform": "x", "external_post_id": "123", "canonical_url": "https://x.com/a/status/123?utm_source=test"}]
    unique, duplicates = deduplicate_candidates(candidates, existing)
    assert unique == []
    assert len(duplicates) == 1
    assert duplicates[0]["_duplicate_of"] == "POST-000001"


def test_same_canonical_url_is_duplicate():
    existing = [{"post_id": "POST-000001", "platform": "instagram", "canonical_url": "https://www.instagram.com/p/abc/"}]
    candidates = [{"platform": "instagram", "canonical_url": "https://www.instagram.com/p/abc/"}]
    unique, duplicates = deduplicate_candidates(candidates, existing)
    assert unique == []
    assert len(duplicates) == 1


def test_trailing_slash_and_tracking_params_are_still_duplicate():
    existing = [{"post_id": "POST-000001", "platform": "instagram", "canonical_url": "https://www.instagram.com/p/abc"}]
    candidates = [{"platform": "instagram", "canonical_url": "https://www.instagram.com/p/abc/?igshid=xyz"}]
    unique, duplicates = deduplicate_candidates(candidates, existing)
    assert unique == []
    assert len(duplicates) == 1


def test_genuinely_new_post_is_unique():
    existing = [{"post_id": "POST-000001", "platform": "instagram", "canonical_url": "https://www.instagram.com/p/abc/"}]
    candidates = [{"platform": "instagram", "canonical_url": "https://www.instagram.com/p/different/"}]
    unique, duplicates = deduplicate_candidates(candidates, existing)
    assert len(unique) == 1
    assert duplicates == []


def test_duplicate_within_same_batch_is_detected():
    candidates = [
        {"platform": "tiktok", "external_post_id": "999", "canonical_url": "https://tiktok.com/@a/video/999"},
        {"platform": "tiktok", "external_post_id": "999", "canonical_url": "https://tiktok.com/@a/video/999"},
    ]
    unique, duplicates = deduplicate_candidates(candidates, existing_posts=[])
    assert len(unique) == 1
    assert len(duplicates) == 1


def test_candidate_without_any_identifier_is_rejected():
    candidates = [{"platform": "instagram"}]
    unique, duplicates = deduplicate_candidates(candidates, existing_posts=[])
    assert unique == []
    assert len(duplicates) == 1
    assert "no usable identifier" in duplicates[0]["_reject_reason"]


def test_dedupe_index_priority_external_id_over_url():
    index = DedupeIndex([{"post_id": "POST-000001", "platform": "x", "external_post_id": "1", "canonical_url": "https://x.com/a/status/1"}])
    match = index.match({"platform": "x", "external_post_id": "1", "canonical_url": "https://x.com/completely/different"})
    assert match == "POST-000001"
