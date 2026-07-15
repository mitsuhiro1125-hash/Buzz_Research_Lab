"""Small shared helpers: timestamps, URL normalization, hashing, ratios."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Query-string keys stripped during URL normalization because they carry
# tracking/session noise rather than identifying the resource.
_TRACKING_PARAM_PREFIXES = ("utm_", "igshid", "igsh", "fbclid", "gclid", "si", "feature", "ref")


def now_iso() -> str:
    """Current UTC time as an ISO 8601 string with timezone offset."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def iso_year_week(dt: datetime | None = None) -> tuple[int, int]:
    dt = dt or datetime.now(timezone.utc)
    iso = dt.isocalendar()
    return iso[0], iso[1]


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value)


def hours_between(earlier_iso: str, later_iso: str) -> float:
    earlier = parse_iso(earlier_iso)
    later = parse_iso(later_iso)
    return (later - earlier).total_seconds() / 3600.0


def normalize_url(url: str) -> str:
    """Lowercase scheme/host, strip fragment + tracking params, drop trailing slash.

    Used as the last-resort de-duplication key (see CLAUDE.md rule 11:
    platform+external_post_id > canonical_url > normalized URL).
    """
    if not url:
        return url
    parts = urlsplit(url.strip())
    scheme = (parts.scheme or "https").lower()
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/") or ""
    query_pairs = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not any(k.lower() == p or k.lower().startswith(p) for p in _TRACKING_PARAM_PREFIXES)
    ]
    query = urlencode(sorted(query_pairs))
    return urlunsplit((scheme, netloc, path, query, ""))


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def safe_ratio(numerator: float | int | None, denominator: float | int | None) -> float | None:
    """Divide, returning None (not 0 or an exception) when data is missing/zero."""
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator
