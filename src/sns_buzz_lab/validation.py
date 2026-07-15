"""Validation checks for data/store/*.jsonl.

Used by scripts/validate_data.py and by rebuild_runtime_db.py (which
refuses to build on ERROR-level issues). See spec section 39 for the
required checklist; this module implements it as a reusable library so
both scripts and tests can call it directly.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .config import STORE_FILES
from .jsonl_store import JsonlStoreError, iter_records
from .utils import normalize_url

NUMERIC_NONNEGATIVE_FIELDS = [
    "views", "impressions", "likes", "comments", "shares", "saves", "reposts",
    "bookmarks", "follower_count", "reach", "non_follower_reach", "profile_visits",
    "followers_gained", "website_clicks", "inquiries", "bookings", "revenue_attributed",
    "post_age_hours",
]


@dataclass
class Issue:
    level: str  # "ERROR" | "WARNING"
    store: str
    record_id: str | None
    field: str | None
    message: str

    def format(self) -> str:
        rid = self.record_id or "(no id)"
        fld = f".{self.field}" if self.field else ""
        return f"[{self.level}] {self.store}:{rid}{fld} — {self.message}"


def is_valid_url(url: Any) -> bool:
    if not isinstance(url, str) or not url:
        return False
    parts = urlsplit(url)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def is_iso_datetime(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def is_future(value: Any, now: datetime | None = None) -> bool:
    if not is_iso_datetime(value):
        return False
    now = now or datetime.now(timezone.utc)
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt > now


def _safe_load(store_name: str, path: Path, issues: list[Issue]) -> list[dict[str, Any]]:
    try:
        return list(iter_records(path))
    except JsonlStoreError as exc:
        issues.append(Issue("ERROR", store_name, None, None, f"corrupt JSONL file: {exc}"))
        return []


def validate_all(store_files: dict[str, Path] | None = None) -> list[Issue]:
    store_files = store_files or STORE_FILES
    issues: list[Issue] = []

    accounts = _safe_load("accounts", store_files["accounts"], issues)
    posts = _safe_load("posts", store_files["posts"], issues)
    metric_snapshots = _safe_load("metric_snapshots", store_files["metric_snapshots"], issues)
    post_analyses = _safe_load("post_analyses", store_files["post_analyses"], issues)
    patterns = _safe_load("patterns", store_files["patterns"], issues)
    pattern_links = _safe_load("pattern_links", store_files["pattern_links"], issues)
    ideas = _safe_load("ideas", store_files["ideas"], issues)
    own_posts = _safe_load("own_posts", store_files["own_posts"], issues)
    own_post_snapshots = _safe_load("own_post_snapshots", store_files["own_post_snapshots"], issues)

    account_ids = {a.get("account_id") for a in accounts if a.get("account_id")}
    post_ids = {p.get("post_id") for p in posts if p.get("post_id")}
    pattern_ids = {p.get("pattern_id") for p in patterns if p.get("pattern_id")}
    own_post_ids = {p.get("own_post_id") for p in own_posts if p.get("own_post_id")}
    idea_ids = {i.get("idea_id") for i in ideas if i.get("idea_id")}

    now = datetime.now(timezone.utc)

    # --- accounts ---
    for a in accounts:
        aid = a.get("account_id")
        if not aid:
            issues.append(Issue("ERROR", "accounts", None, "account_id", "missing required account_id"))
        if not a.get("platform"):
            issues.append(Issue("ERROR", "accounts", aid, "platform", "missing required platform"))
        if a.get("url") is not None and not is_valid_url(a.get("url")):
            issues.append(Issue("WARNING", "accounts", aid, "url", f"not a valid http(s) URL: {a.get('url')!r}"))
        fc = a.get("follower_count")
        if fc is not None and fc < 0:
            issues.append(Issue("ERROR", "accounts", aid, "follower_count", "negative follower_count"))
        if fc is None:
            issues.append(Issue("WARNING", "accounts", aid, "follower_count", "follower_count not available"))

    # --- posts ---
    seen_platform_ext: dict[tuple, str] = {}
    seen_canonical: dict[str, str] = {}
    seen_normalized: dict[str, str] = {}
    for p in posts:
        pid = p.get("post_id")
        if not pid:
            issues.append(Issue("ERROR", "posts", None, "post_id", "missing required post_id"))
        if not p.get("platform"):
            issues.append(Issue("ERROR", "posts", pid, "platform", "missing required platform"))
        url = p.get("canonical_url")
        if not is_valid_url(url):
            issues.append(Issue("ERROR", "posts", pid, "canonical_url", f"not a valid http(s) URL: {url!r}"))
        aid = p.get("account_id")
        if aid and aid not in account_ids:
            issues.append(Issue("ERROR", "posts", pid, "account_id", f"references unknown account_id {aid!r}"))
        pub = p.get("published_at")
        if pub is not None:
            if not is_iso_datetime(pub):
                issues.append(Issue("ERROR", "posts", pid, "published_at", f"not ISO 8601: {pub!r}"))
            elif is_future(pub, now):
                issues.append(Issue("ERROR", "posts", pid, "published_at", f"published_at is in the future: {pub!r}"))

        ext_key = (p.get("platform"), p.get("external_post_id"))
        if p.get("platform") and p.get("external_post_id"):
            if ext_key in seen_platform_ext:
                issues.append(
                    Issue("ERROR", "posts", pid, None,
                          f"duplicate platform+external_post_id, also used by {seen_platform_ext[ext_key]}")
                )
            else:
                seen_platform_ext[ext_key] = pid
        elif url and is_valid_url(url):
            if url in seen_canonical:
                issues.append(Issue("ERROR", "posts", pid, "canonical_url",
                                     f"duplicate canonical_url, also used by {seen_canonical[url]}"))
            else:
                seen_canonical[url] = pid
            norm = normalize_url(url)
            if norm in seen_normalized:
                issues.append(Issue("WARNING", "posts", pid, "canonical_url",
                                     f"normalized URL duplicates {seen_normalized[norm]}"))
            else:
                seen_normalized[norm] = pid

    # --- metric_snapshots ---
    seen_snap_key: dict[tuple, str] = {}
    for s in metric_snapshots:
        sid = s.get("snapshot_id")
        if not sid:
            issues.append(Issue("ERROR", "metric_snapshots", None, "snapshot_id", "missing required snapshot_id"))
        pid = s.get("post_id")
        if not pid:
            issues.append(Issue("ERROR", "metric_snapshots", sid, "post_id", "missing required post_id"))
        elif pid not in post_ids:
            issues.append(Issue("ERROR", "metric_snapshots", sid, "post_id", f"references unknown post_id {pid!r}"))
        cap = s.get("captured_at")
        if cap is not None:
            if not is_iso_datetime(cap):
                issues.append(Issue("ERROR", "metric_snapshots", sid, "captured_at", f"not ISO 8601: {cap!r}"))
            elif is_future(cap, now):
                issues.append(Issue("ERROR", "metric_snapshots", sid, "captured_at", f"captured_at is in the future: {cap!r}"))
        for field_name in NUMERIC_NONNEGATIVE_FIELDS:
            value = s.get(field_name)
            if value is not None and value < 0:
                issues.append(Issue("ERROR", "metric_snapshots", sid, field_name, f"negative value: {value}"))
        key = (pid, cap)
        if pid and cap:
            if key in seen_snap_key:
                issues.append(Issue("WARNING", "metric_snapshots", sid, None,
                                     f"same post_id+captured_at already recorded as {seen_snap_key[key]}"))
            else:
                seen_snap_key[key] = sid

    # --- post_analyses ---
    for a in post_analyses:
        aid = a.get("analysis_id")
        pid = a.get("post_id")
        if not aid:
            issues.append(Issue("ERROR", "post_analyses", None, "analysis_id", "missing required analysis_id"))
        if not pid:
            issues.append(Issue("ERROR", "post_analyses", aid, "post_id", "missing required post_id"))
        elif pid not in post_ids:
            issues.append(Issue("ERROR", "post_analyses", aid, "post_id", f"references unknown post_id {pid!r}"))

    # --- patterns ---
    for p in patterns:
        if not p.get("pattern_id"):
            issues.append(Issue("ERROR", "patterns", None, "pattern_id", "missing required pattern_id"))
        ec = p.get("evidence_count")
        if ec is not None and ec < 5 and p.get("pattern_status") not in (None, "UNCERTAIN", "EMERGING"):
            issues.append(Issue("WARNING", "patterns", p.get("pattern_id"), "pattern_status",
                                 f"evidence_count={ec} is low for status {p.get('pattern_status')!r}"))

    # --- pattern_links ---
    for link in pattern_links:
        pid = link.get("post_id")
        ptid = link.get("pattern_id")
        if pid not in post_ids:
            issues.append(Issue("ERROR", "pattern_links", None, "post_id", f"references unknown post_id {pid!r}"))
        if ptid not in pattern_ids:
            issues.append(Issue("ERROR", "pattern_links", None, "pattern_id", f"references unknown pattern_id {ptid!r}"))

    # --- ideas ---
    for idea in ideas:
        iid = idea.get("idea_id")
        if not iid:
            issues.append(Issue("ERROR", "ideas", None, "idea_id", "missing required idea_id"))
        sp = idea.get("source_post_id")
        if sp and sp not in post_ids:
            issues.append(Issue("ERROR", "ideas", iid, "source_post_id", f"references unknown post_id {sp!r}"))
        spat = idea.get("source_pattern_id")
        if spat and spat not in pattern_ids:
            issues.append(Issue("ERROR", "ideas", iid, "source_pattern_id", f"references unknown pattern_id {spat!r}"))

    # --- own_posts ---
    for op in own_posts:
        oid = op.get("own_post_id")
        if not oid:
            issues.append(Issue("ERROR", "own_posts", None, "own_post_id", "missing required own_post_id"))
        if op.get("pattern_id") and op.get("pattern_id") not in pattern_ids:
            issues.append(Issue("ERROR", "own_posts", oid, "pattern_id", f"references unknown pattern_id {op.get('pattern_id')!r}"))
        if op.get("idea_id") and op.get("idea_id") not in idea_ids:
            issues.append(Issue("ERROR", "own_posts", oid, "idea_id", f"references unknown idea_id {op.get('idea_id')!r}"))

    # --- own_post_snapshots ---
    for s in own_post_snapshots:
        sid = s.get("snapshot_id")
        oid = s.get("own_post_id")
        if not sid:
            issues.append(Issue("ERROR", "own_post_snapshots", None, "snapshot_id", "missing required snapshot_id"))
        if not oid:
            issues.append(Issue("ERROR", "own_post_snapshots", sid, "own_post_id", "missing required own_post_id"))
        elif oid not in own_post_ids:
            issues.append(Issue("ERROR", "own_post_snapshots", sid, "own_post_id", f"references unknown own_post_id {oid!r}"))
        for field_name in NUMERIC_NONNEGATIVE_FIELDS:
            value = s.get(field_name)
            if value is not None and value < 0:
                issues.append(Issue("ERROR", "own_post_snapshots", sid, field_name, f"negative value: {value}"))

    return issues


def has_errors(issues: list[Issue]) -> bool:
    return any(i.level == "ERROR" for i in issues)
