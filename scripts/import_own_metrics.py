#!/usr/bin/env python3
"""Imports inbox/own_post_metrics.csv into data/store/own_posts.jsonl and
data/store/own_post_snapshots.jsonl.

    python scripts/import_own_metrics.py

For each row: finds or creates the matching own_post (matched by
normalized URL), then appends a new own_post_snapshot. Re-importing a
row with the same URL + captured_at is a no-op (skipped as an existing
snapshot) — CLAUDE.md rule 4: metric snapshots are never overwritten,
only added. A row with a different captured_at for a URL already seen
creates an additional snapshot, as intended (spec section 19).
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, ids  # noqa: E402
from sns_buzz_lab.jsonl_store import append_record, read_records  # noqa: E402
from sns_buzz_lab.utils import hours_between, normalize_url, now_iso  # noqa: E402
from sns_buzz_lab.validation import is_valid_url  # noqa: E402

NUMERIC_FIELDS = [
    "views", "impressions", "reach", "non_follower_reach", "likes", "comments",
    "shares", "saves", "profile_visits", "followers_gained", "website_clicks",
    "inquiries", "bookings",
]


def _to_number(value: str | None) -> float | int | None:
    if value is None or value.strip() == "":
        return None
    try:
        f = float(value)
        return int(f) if f.is_integer() else f
    except ValueError:
        return None


def main() -> int:
    csv_path = config.OWN_POST_METRICS_PATH
    own_posts_path = config.STORE_FILES["own_posts"]
    own_snapshots_path = config.STORE_FILES["own_post_snapshots"]

    if not csv_path.exists():
        print(f"{csv_path} does not exist. Run scripts/bootstrap.py first.")
        return 1

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("inbox/own_post_metrics.csv has no rows to import.")
        return 0

    own_posts = read_records(own_posts_path)
    own_post_by_norm_url = {normalize_url(p["canonical_url"]): p["own_post_id"] for p in own_posts if p.get("canonical_url")}

    existing_snapshots = read_records(own_snapshots_path)
    existing_snapshot_keys = {(s.get("own_post_id"), s.get("captured_at")) for s in existing_snapshots}

    created_posts = created_snapshots = skipped = errors = 0

    for row in rows:
        url = (row.get("url") or "").strip()
        if not is_valid_url(url):
            errors += 1
            print(f"  skip row: invalid URL {url!r}")
            continue

        norm = normalize_url(url)
        own_post_id = own_post_by_norm_url.get(norm)
        if own_post_id is None:
            now = now_iso()
            own_post_id = ids.own_post_id(own_posts_path)
            record = {
                "own_post_id": own_post_id,
                "platform": (row.get("platform") or "").strip() or None,
                "external_post_id": None,
                "canonical_url": url,
                "published_at": (row.get("published_at") or "").strip() or None,
                "title": (row.get("title") or "").strip() or None,
                "concept": None,
                "pattern_id": (row.get("pattern_id") or "").strip() or None,
                "idea_id": None,
                "campaign": None,
                "created_at": now,
            }
            append_record(own_posts_path, record, id_field="own_post_id")
            own_post_by_norm_url[norm] = own_post_id
            created_posts += 1

        captured_at = (row.get("captured_at") or "").strip() or now_iso()
        if (own_post_id, captured_at) in existing_snapshot_keys:
            skipped += 1
            continue

        published_at = (row.get("published_at") or "").strip() or None
        post_age_hours = None
        if published_at:
            try:
                post_age_hours = round(hours_between(published_at, captured_at), 2)
            except ValueError:
                post_age_hours = None

        snapshot = {
            "snapshot_id": ids.own_post_snapshot_id(own_snapshots_path),
            "own_post_id": own_post_id,
            "captured_at": captured_at,
            "post_age_hours": post_age_hours,
            **{field: _to_number(row.get(field)) for field in NUMERIC_FIELDS},
            "reposts": None,
            "revenue_attributed": None,
            "created_at": now_iso(),
        }
        append_record(own_snapshots_path, snapshot, id_field="snapshot_id")
        existing_snapshot_keys.add((own_post_id, captured_at))
        created_snapshots += 1

    print(f"own_posts created={created_posts}, snapshots created={created_snapshots}, skipped(dup)={skipped}, errors={errors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
