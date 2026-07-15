"""Buzz scoring: outlier multiplier, velocity, engagement, and the
composite Research Priority Score.

Design rules this module follows (see CLAUDE.md / README section on
scoring for the rationale):

- Different platforms' raw numbers are never compared directly; each
  platform has its own "primary metric" (views/impressions/reach) and
  scores are computed as normalized 0-1 components before combining.
- A missing component is never silently scored as 0 — its weight is
  redistributed proportionally across the components that ARE
  available (see `redistribute_weights`).
- Every score this module returns comes with an `explanation`/breakdown
  so results are never a black box (spec section 17.5).
- The outlier multiplier is only computed when the baseline has enough
  comparable posts (`minimum_baseline_posts`); otherwise it is reported
  as unavailable rather than guessed.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Any

# Per-platform priority order of which metric represents "reach" for
# that platform. The first available (non-None) field in the snapshot
# is used. This intentionally keeps platforms from being compared on
# raw numbers that don't mean the same thing (CLAUDE.md rule 7).
PLATFORM_METRIC_PRIORITY: dict[str, list[str]] = {
    "instagram": ["views", "reach", "impressions"],
    "x": ["impressions", "views"],
    "youtube_shorts": ["views", "impressions"],
    "tiktok": ["views", "impressions"],
}
DEFAULT_METRIC_PRIORITY = ["views", "impressions", "reach"]

ENGAGEMENT_FIELDS = ["likes", "comments", "shares", "saves", "reposts", "bookmarks"]

CONFIDENCE_SCORE = {"HIGH": 1.0, "MEDIUM": 0.6, "LOW": 0.3}

# Proxy weighting for "reached this metric level within N hours".
# This is NOT a true growth-rate (that needs >=2 time-separated
# snapshots of the same post) — it rewards posts that already look
# strong while still fresh. Documented here so it stays legible.
VELOCITY_BUCKET_WEIGHTS = [
    (24, 1.0),
    (72, 0.7),
    (168, 0.4),
]
VELOCITY_BEYOND_LAST_BUCKET_WEIGHT = 0.15


def primary_metric(platform: str | None, snapshot: dict[str, Any]) -> tuple[str | None, float | None]:
    """Return (field_name, value) for the metric that represents reach
    on this platform, or (None, None) if nothing usable is present."""
    priority = PLATFORM_METRIC_PRIORITY.get((platform or "").lower(), DEFAULT_METRIC_PRIORITY)
    for field_name in priority:
        value = snapshot.get(field_name)
        if isinstance(value, (int, float)):
            return field_name, float(value)
    return None, None


def median(values: list[float]) -> float | None:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return statistics.median(clean)


@dataclass
class OutlierResult:
    multiplier: float | None
    baseline_median: float | None
    baseline_count: int
    sufficient_baseline: bool
    metric_field: str | None
    note: str | None = None


def outlier_multiplier(
    target_value: float | None,
    baseline_values: list[float],
    minimum_baseline_posts: int,
    metric_field: str | None = None,
) -> OutlierResult:
    """target ÷ median(baseline) — the "how many times normal" score.

    Uses the median (not mean) of the account's own past comparable
    posts, per spec section 17.1, so a single mega-hit in the baseline
    doesn't distort the comparison.
    """
    baseline_count = len(baseline_values)
    if baseline_count < minimum_baseline_posts:
        return OutlierResult(
            multiplier=None,
            baseline_median=median(baseline_values),
            baseline_count=baseline_count,
            sufficient_baseline=False,
            metric_field=metric_field,
            note=f"baseline has only {baseline_count} posts, need >= {minimum_baseline_posts}",
        )
    baseline_med = median(baseline_values)
    if target_value is None:
        return OutlierResult(None, baseline_med, baseline_count, True, metric_field, "target metric missing")
    if not baseline_med:
        return OutlierResult(None, baseline_med, baseline_count, True, metric_field, "baseline median is 0")
    return OutlierResult(target_value / baseline_med, baseline_med, baseline_count, True, metric_field, None)


def buzz_label(multiplier: float | None, buzz_labels_config: dict[str, Any]) -> str | None:
    """Map an outlier multiplier to NORMAL/HIT/MINI_BUZZ/BUZZ/MEGA_BUZZ."""
    if multiplier is None:
        return None
    # Sort bands by their min so overlapping/out-of-order config is still handled predictably.
    bands = sorted(buzz_labels_config.items(), key=lambda kv: kv[1]["min"])
    for name, bounds in bands:
        lo = bounds["min"]
        hi = bounds.get("max")
        if multiplier >= lo and (hi is None or multiplier < hi):
            return name.upper()
    return None


def velocity_bucket_label(post_age_hours: float | None, buckets_hours: list[int]) -> str:
    if post_age_hours is None:
        return "UNKNOWN"
    edges = sorted(buckets_hours)
    prev = 0
    for edge in edges:
        if post_age_hours <= edge:
            return f"{prev}-{edge}h"
        prev = edge
    return f"{prev}h+"


def velocity_score(post_age_hours: float | None) -> float | None:
    if post_age_hours is None:
        return None
    for edge, weight in VELOCITY_BUCKET_WEIGHTS:
        if post_age_hours <= edge:
            return weight
    return VELOCITY_BEYOND_LAST_BUCKET_WEIGHT


def engagement_score(snapshot: dict[str, Any], reach_value: float | None) -> float | None:
    """Sum of available engagement fields / reach, normalized against a
    10% engagement-rate reference point (soft cap at 1.0)."""
    if not reach_value:
        return None
    available = [snapshot.get(f) for f in ENGAGEMENT_FIELDS if isinstance(snapshot.get(f), (int, float))]
    if not available:
        return None
    engagement_rate = sum(available) / reach_value
    reference_rate = 0.10
    return min(1.0, engagement_rate / reference_rate)


def absolute_reach_score(reach_value: float | None, reference: dict[str, float]) -> float | None:
    """Log-scale normalize reach_value against low/mid/high anchors from
    config/scoring.yaml (absolute_reach_reference). 0 at 0, ~0.5 at mid,
    1.0 at/above high."""
    if reach_value is None or reach_value <= 0:
        return 0.0 if reach_value == 0 else None
    import math

    low, mid, high = reference["low"], reference["mid"], reference["high"]
    if reach_value >= high:
        return 1.0
    if reach_value <= low:
        return 0.1 * (reach_value / low)
    if reach_value <= mid:
        span = math.log10(mid) - math.log10(low)
        pos = math.log10(reach_value) - math.log10(low)
        return 0.1 + 0.4 * (pos / span if span else 0)
    span = math.log10(high) - math.log10(mid)
    pos = math.log10(reach_value) - math.log10(mid)
    return 0.5 + 0.5 * (pos / span if span else 0)


def data_confidence_score(confidence: str | None) -> float | None:
    if not confidence:
        return None
    return CONFIDENCE_SCORE.get(confidence.upper())


def redistribute_weights(
    weights_config: dict[str, float], available_components: dict[str, float | None]
) -> dict[str, float]:
    """Proportionally spread the weight of missing components across the
    components that ARE available, so missing data never scores as 0
    (CLAUDE.md rule 2 / spec 17.4)."""
    present = {k: w for k, w in weights_config.items() if available_components.get(k) is not None}
    total_present_weight = sum(present.values())
    if total_present_weight == 0:
        return {}
    total_weight = sum(weights_config.values())
    return {k: (w / total_present_weight) * total_weight for k, w in present.items()}


@dataclass
class ResearchPriorityResult:
    score: float | None
    components: dict[str, dict[str, Any]] = field(default_factory=dict)
    missing_components: list[str] = field(default_factory=list)
    explanation: str = ""


def research_priority_score(
    outlier: OutlierResult,
    post_age_hours: float | None,
    reach_value: float | None,
    engagement_component: float | None,
    novelty_component: float | None,
    confidence_component: float | None,
    scoring_config: dict[str, Any],
) -> ResearchPriorityResult:
    """0-100 composite score with a fully transparent breakdown.

    Each raw component is first normalized to 0-1:
      - outlier_multiplier: multiplier / 30, capped at 1.0 (30x = MEGA_BUZZ floor)
      - velocity: see velocity_score()
      - absolute_reach: see absolute_reach_score()
      - engagement / novelty / data_confidence: passed in already 0-1
    Missing components are excluded and their weight redistributed
    (never treated as 0) per CLAUDE.md rule 2.
    """
    weights_config = scoring_config["weights"]
    reference = scoring_config["absolute_reach_reference"]

    raw_components: dict[str, float | None] = {
        "outlier_multiplier": (
            min(1.0, outlier.multiplier / 30.0) if outlier.multiplier is not None else None
        ),
        "velocity": velocity_score(post_age_hours),
        "absolute_reach": absolute_reach_score(reach_value, reference),
        "engagement": engagement_component,
        "novelty": novelty_component,
        "data_confidence": confidence_component,
    }

    effective_weights = redistribute_weights(weights_config, raw_components)
    missing = [k for k, v in raw_components.items() if v is None]

    if not effective_weights:
        return ResearchPriorityResult(
            score=None,
            components={},
            missing_components=missing,
            explanation="no scoreable components available (all data missing)",
        )

    components: dict[str, dict[str, Any]] = {}
    total = 0.0
    for name, weight in effective_weights.items():
        raw = raw_components[name]
        contribution = raw * weight
        total += contribution
        components[name] = {
            "raw_score_0_1": round(raw, 4),
            "original_weight": weights_config[name],
            "effective_weight": round(weight, 4),
            "contribution_points": round(contribution, 4),
        }

    explanation = (
        f"score = sum(raw_0_1 * effective_weight) over {list(effective_weights)}; "
        f"missing components {missing} had their weight redistributed proportionally."
    )
    return ResearchPriorityResult(
        score=round(total, 2), components=components, missing_components=missing, explanation=explanation
    )
