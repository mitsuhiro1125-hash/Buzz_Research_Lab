"""Dataclasses mirroring the record shapes in data/store/*.jsonl.

Every field defaults to None so that `from_dict` tolerates partial or
missing data (CLAUDE.md rule 2: unknown data is null, never guessed).
Required-ness and value constraints are enforced separately in
validation.py, not by these constructors.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any, TypeVar

T = TypeVar("T", bound="_Record")


class _Record:
    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items()}

    @classmethod
    def from_dict(cls: type[T], data: dict[str, Any]) -> T:
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class Run(_Record):
    run_id: str | None = None
    run_type: str | None = None  # DAILY | WEEKLY | MANUAL
    started_at: str | None = None
    completed_at: str | None = None
    status: str | None = None  # RUNNING | SUCCESS | PARTIAL | FAILED
    candidates_found: int | None = None
    candidates_analyzed: int | None = None
    error_count: int | None = None
    notes: str | None = None


@dataclass
class Account(_Record):
    account_id: str | None = None
    platform: str | None = None
    external_account_id: str | None = None
    handle: str | None = None
    display_name: str | None = None
    url: str | None = None
    category: str | None = None
    country: str | None = None
    language: str | None = None
    follower_count: int | None = None
    follower_count_captured_at: str | None = None
    fixed_watch: bool | None = None
    first_seen_at: str | None = None
    last_seen_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


@dataclass
class Post(_Record):
    post_id: str | None = None
    platform: str | None = None
    external_post_id: str | None = None
    canonical_url: str | None = None
    account_id: str | None = None
    published_at: str | None = None
    discovered_at: str | None = None
    text: str | None = None
    title: str | None = None
    language: str | None = None
    country: str | None = None
    media_type: str | None = None
    duration_seconds: float | None = None
    source_type: str | None = None
    source_query: str | None = None
    primary_category: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


@dataclass
class MetricSnapshot(_Record):
    snapshot_id: str | None = None
    post_id: str | None = None
    captured_at: str | None = None
    post_age_hours: float | None = None
    views: int | None = None
    impressions: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None
    reposts: int | None = None
    bookmarks: int | None = None
    follower_count: int | None = None
    metric_source: str | None = None
    confidence: str | None = None  # HIGH | MEDIUM | LOW
    created_at: str | None = None


@dataclass
class PostAnalysis(_Record):
    analysis_id: str | None = None
    post_id: str | None = None
    analysis_version: int | None = None
    analyzed_at: str | None = None
    surface_topic: str | None = None
    hook: str | None = None
    structure: str | None = None
    curiosity_gap: str | None = None
    primary_emotion: str | None = None
    secondary_emotions: list[str] | None = None
    payoff: str | None = None
    comment_trigger: str | None = None
    share_trigger: str | None = None
    save_trigger: str | None = None
    rewatch_trigger: str | None = None
    why_it_worked: str | None = None
    buzz_essence: str | None = None
    novelty_score: float | None = None
    analysis_confidence: str | None = None  # HIGH | MEDIUM | LOW
    model_name: str | None = None


@dataclass
class Pattern(_Record):
    pattern_id: str | None = None
    pattern_name: str | None = None
    definition: str | None = None
    basic_structure: str | None = None
    primary_emotion: str | None = None
    viewer_motivation: str | None = None
    share_motivation: str | None = None
    save_motivation: str | None = None
    pattern_status: str | None = None  # TREND | EVERGREEN | EMERGING | UNCERTAIN | DECLINING
    first_seen_at: str | None = None
    last_seen_at: str | None = None
    evidence_count: int | None = None
    confidence: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


@dataclass
class PatternLink(_Record):
    post_id: str | None = None
    pattern_id: str | None = None
    relevance_score: float | None = None
    is_primary: bool | None = None
    linked_at: str | None = None


@dataclass
class Idea(_Record):
    idea_id: str | None = None
    created_at: str | None = None
    source_post_id: str | None = None
    source_pattern_id: str | None = None
    title: str | None = None
    concept: str | None = None
    hook: str | None = None
    structure: str | None = None
    required_materials: list[str] | None = None
    required_people: list[str] | None = None
    difficulty: int | None = None
    cost_level: int | None = None
    recommended_duration: str | None = None
    recommended_platform: str | None = None
    target_emotion: str | None = None
    primary_kpi: str | None = None
    success_hypothesis: str | None = None
    risks: str | None = None
    originality_method: str | None = None
    status: str | None = None  # NEW | REVIEWING | APPROVED | REJECTED | PLANNED | FILMED | POSTED | ARCHIVED


@dataclass
class OwnPost(_Record):
    own_post_id: str | None = None
    platform: str | None = None
    external_post_id: str | None = None
    canonical_url: str | None = None
    published_at: str | None = None
    title: str | None = None
    concept: str | None = None
    pattern_id: str | None = None
    idea_id: str | None = None
    campaign: str | None = None
    created_at: str | None = None


@dataclass
class OwnPostSnapshot(_Record):
    snapshot_id: str | None = None
    own_post_id: str | None = None
    captured_at: str | None = None
    post_age_hours: float | None = None
    views: int | None = None
    impressions: int | None = None
    reach: int | None = None
    non_follower_reach: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None
    reposts: int | None = None
    profile_visits: int | None = None
    followers_gained: int | None = None
    website_clicks: int | None = None
    inquiries: int | None = None
    bookings: int | None = None
    revenue_attributed: float | None = None
    created_at: str | None = None
