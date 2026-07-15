#!/usr/bin/env python3
"""Imports inbox/manual_urls.csv into data/store/posts.jsonl.

    python scripts/import_manual_urls.py

Rows with status blank/"pending"/"new" are processed. Each row becomes a
minimal Post record (source_type="manual"); anything the CSV didn't
provide (account_id, published_at, text, ...) is left null rather than
guessed. Already-seen URLs are marked "duplicate" and skipped — this
script never registers the same post twice (CLAUDE.md rule 11).

After processing, inbox/manual_urls.csv is rewritten in place with an
updated `status` column (imported / duplicate / error: <reason>) so
re-running is safe and idempotent.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, ids  # noqa: E402
from sns_buzz_lab.jsonl_store import append_record, read_records  # noqa: E402
from sns_buzz_lab.utils import normalize_url, now_iso  # noqa: E402
from sns_buzz_lab.validation import is_valid_url  # noqa: E402

PENDING_STATUSES = {"", "pending", "new"}


def _existing_url_index(posts: list[dict]) -> tuple[dict[str, str], dict[str, str]]:
    by_canonical: dict[str, str] = {}
    by_normalized: dict[str, str] = {}
    for post in posts:
        url = post.get("canonical_url")
        if not url:
            continue
        by_canonical[url] = post["post_id"]
        by_normalized[normalize_url(url)] = post["post_id"]
    return by_canonical, by_normalized


def main() -> int:
    csv_path = config.MANUAL_URLS_PATH
    posts_path = config.STORE_FILES["posts"]

    if not csv_path.exists():
        print(f"{csv_path} does not exist. Run scripts/bootstrap.py first.")
        return 1

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("inbox/manual_urls.csv has no rows to import.")
        return 0

    existing_posts = read_records(posts_path)
    by_canonical, by_normalized = _existing_url_index(existing_posts)

    imported = duplicate = skipped = errors = 0

    for row in rows:
        status = (row.get("status") or "").strip().lower()
        if status not in PENDING_STATUSES:
            skipped += 1
            continue

        url = (row.get("url") or "").strip()
        if not is_valid_url(url):
            row["status"] = "error: invalid URL"
            errors += 1
            continue

        if url in by_canonical:
            row["status"] = f"duplicate: already {by_canonical[url]}"
            duplicate += 1
            continue
        norm = normalize_url(url)
        if norm in by_normalized:
            row["status"] = f"duplicate: normalized match {by_normalized[norm]}"
            duplicate += 1
            continue

        now = now_iso()
        new_post_id = ids.post_id(posts_path)
        record = {
            "post_id": new_post_id,
            "platform": (row.get("platform") or "").strip() or None,
            "external_post_id": None,
            "canonical_url": url,
            "account_id": None,
            "published_at": None,
            "discovered_at": now,
            "text": None,
            "title": None,
            "language": None,
            "country": None,
            "media_type": None,
            "duration_seconds": None,
            "source_type": "manual",
            "source_query": (row.get("note") or "").strip() or None,
            "primary_category": None,
            "created_at": now,
            "updated_at": now,
        }
        append_record(posts_path, record, id_field="post_id")
        by_canonical[url] = new_post_id
        by_normalized[norm] = new_post_id
        row["status"] = "imported"
        row["added_at"] = row.get("added_at") or now
        imported += 1

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"imported={imported} duplicate={duplicate} skipped(already processed)={skipped} errors={errors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
