#!/usr/bin/env python3
"""Deduplicates normalized candidates and appends new posts to
data/store/posts.jsonl.

    python scripts/deduplicate.py --date 2026-07-14

Priority order for deciding "is this the same post I already have?"
(CLAUDE.md rule 11 / spec section 22):

    1. platform + external_post_id
    2. canonical_url (exact)
    3. normalized URL

Text-similarity-only matching is deliberately NOT implemented — the
spec explicitly forbids deleting/merging posts on body-text similarity
alone, since near-identical captions can be genuinely different posts.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, ids  # noqa: E402
from sns_buzz_lab.jsonl_store import append_record, iter_records, read_records  # noqa: E402
from sns_buzz_lab.utils import normalize_url, now_iso, today_str  # noqa: E402


class DedupeIndex:
    """In-memory index of already-known posts, used to classify a batch
    of new candidates as unique / duplicate without re-scanning the
    store file for every single candidate."""

    def __init__(self, existing_posts: list[dict]):
        self.by_platform_ext: dict[tuple, str] = {}
        self.by_canonical: dict[str, str] = {}
        self.by_normalized: dict[str, str] = {}
        for post in existing_posts:
            pid = post.get("post_id")
            if post.get("platform") and post.get("external_post_id"):
                self.by_platform_ext[(post["platform"], post["external_post_id"])] = pid
            url = post.get("canonical_url")
            if url:
                self.by_canonical[url] = pid
                self.by_normalized[normalize_url(url)] = pid

    def match(self, candidate: dict) -> str | None:
        platform = candidate.get("platform")
        ext_id = candidate.get("external_post_id")
        if platform and ext_id and (platform, ext_id) in self.by_platform_ext:
            return self.by_platform_ext[(platform, ext_id)]
        url = candidate.get("canonical_url")
        if url and url in self.by_canonical:
            return self.by_canonical[url]
        if url:
            norm = normalize_url(url)
            if norm in self.by_normalized:
                return self.by_normalized[norm]
        return None

    def register(self, candidate: dict, post_id: str) -> None:
        platform = candidate.get("platform")
        ext_id = candidate.get("external_post_id")
        if platform and ext_id:
            self.by_platform_ext[(platform, ext_id)] = post_id
        url = candidate.get("canonical_url")
        if url:
            self.by_canonical[url] = post_id
            self.by_normalized[normalize_url(url)] = post_id


def deduplicate_candidates(candidates: list[dict], existing_posts: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split `candidates` into (unique, duplicates) against `existing_posts`
    AND against each other within the same batch."""
    index = DedupeIndex(existing_posts)
    unique: list[dict] = []
    duplicates: list[dict] = []
    for candidate in candidates:
        if not candidate.get("canonical_url") and not (candidate.get("platform") and candidate.get("external_post_id")):
            duplicates.append({**candidate, "_reject_reason": "no usable identifier (no URL / platform+external_id)"})
            continue
        match = index.match(candidate)
        if match:
            duplicates.append({**candidate, "_duplicate_of": match})
        else:
            unique.append(candidate)
            index.register(candidate, post_id="(pending)")
    return unique, duplicates


def append_unique_posts(unique: list[dict], posts_path: Path) -> list[str]:
    new_ids = []
    for candidate in unique:
        now = now_iso()
        post_id = ids.post_id(posts_path)
        record = {
            "post_id": post_id,
            "platform": candidate.get("platform"),
            "external_post_id": candidate.get("external_post_id"),
            "canonical_url": candidate.get("canonical_url"),
            "account_id": None,
            "published_at": candidate.get("published_at"),
            "discovered_at": now,
            "text": candidate.get("text"),
            "title": candidate.get("title"),
            "language": candidate.get("language"),
            "country": candidate.get("country"),
            "media_type": candidate.get("media_type"),
            "duration_seconds": candidate.get("duration_seconds"),
            "source_type": candidate.get("source") or "unknown",
            "source_query": candidate.get("source_query"),
            "primary_category": None,
            "created_at": now,
            "updated_at": now,
        }
        append_record(posts_path, record, id_field="post_id")
        new_ids.append(post_id)
    return new_ids


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=today_str(), help="YYYY-MM-DD subfolder under data/raw/ (default: today)")
    args = parser.parse_args()

    raw_dir = config.RAW_DIR / args.date
    normalized_files = sorted(raw_dir.glob("*.normalized.jsonl")) if raw_dir.exists() else []
    if not normalized_files:
        print(f"no *.normalized.jsonl files under {raw_dir} — nothing to deduplicate. Run scripts/normalize.py first.")
        return 0

    candidates: list[dict] = []
    for path in normalized_files:
        candidates.extend(iter_records(path))

    posts_path = config.STORE_FILES["posts"]
    existing_posts = read_records(posts_path)
    unique, duplicates = deduplicate_candidates(candidates, existing_posts)
    new_ids = append_unique_posts(unique, posts_path)

    print(f"candidates={len(candidates)} unique_added={len(new_ids)} duplicates={len(duplicates)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
