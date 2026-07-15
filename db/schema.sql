-- SNS Buzz Research Lab - SQLite schema
--
-- IMPORTANT: This database is a disposable, regenerable projection of
-- data/store/*.jsonl (see CLAUDE.md). It is rebuilt by
-- scripts/rebuild_runtime_db.py and must never be treated as the
-- source of truth. Nothing should write here that isn't first written
-- to a JSONL store.

PRAGMA foreign_keys = ON;

CREATE TABLE runs (
    run_id              TEXT PRIMARY KEY,
    run_type            TEXT,
    started_at          TEXT,
    completed_at        TEXT,
    status              TEXT,
    candidates_found    INTEGER,
    candidates_analyzed INTEGER,
    error_count         INTEGER,
    notes               TEXT
);

CREATE TABLE accounts (
    account_id                  TEXT PRIMARY KEY,
    platform                    TEXT,
    external_account_id         TEXT,
    handle                      TEXT,
    display_name                TEXT,
    url                         TEXT,
    category                    TEXT,
    country                     TEXT,
    language                    TEXT,
    follower_count               INTEGER,
    follower_count_captured_at  TEXT,
    fixed_watch                 INTEGER,
    first_seen_at               TEXT,
    last_seen_at                TEXT,
    created_at                  TEXT,
    updated_at                  TEXT
);

CREATE TABLE posts (
    post_id            TEXT PRIMARY KEY,
    platform           TEXT,
    external_post_id   TEXT,
    canonical_url      TEXT,
    account_id         TEXT REFERENCES accounts(account_id),
    published_at       TEXT,
    discovered_at      TEXT,
    text               TEXT,
    title              TEXT,
    language           TEXT,
    country            TEXT,
    media_type         TEXT,
    duration_seconds   REAL,
    source_type        TEXT,
    source_query       TEXT,
    primary_category   TEXT,
    created_at         TEXT,
    updated_at         TEXT
);
CREATE INDEX idx_posts_account_id ON posts(account_id);
CREATE INDEX idx_posts_platform_external ON posts(platform, external_post_id);
CREATE INDEX idx_posts_canonical_url ON posts(canonical_url);

CREATE TABLE metric_snapshots (
    snapshot_id      TEXT PRIMARY KEY,
    post_id          TEXT REFERENCES posts(post_id),
    captured_at      TEXT,
    post_age_hours   REAL,
    views            INTEGER,
    impressions      INTEGER,
    likes            INTEGER,
    comments         INTEGER,
    shares           INTEGER,
    saves            INTEGER,
    reposts          INTEGER,
    bookmarks        INTEGER,
    follower_count   INTEGER,
    metric_source    TEXT,
    confidence       TEXT,
    created_at       TEXT
);
CREATE INDEX idx_metric_snapshots_post_id ON metric_snapshots(post_id);
CREATE INDEX idx_metric_snapshots_captured_at ON metric_snapshots(captured_at);

CREATE TABLE post_analyses (
    analysis_id          TEXT PRIMARY KEY,
    post_id              TEXT REFERENCES posts(post_id),
    analysis_version     INTEGER,
    analyzed_at          TEXT,
    surface_topic        TEXT,
    hook                 TEXT,
    structure            TEXT,
    curiosity_gap        TEXT,
    primary_emotion      TEXT,
    secondary_emotions   TEXT, -- JSON array
    payoff               TEXT,
    comment_trigger      TEXT,
    share_trigger        TEXT,
    save_trigger         TEXT,
    rewatch_trigger      TEXT,
    why_it_worked        TEXT,
    buzz_essence         TEXT,
    novelty_score        REAL,
    analysis_confidence  TEXT,
    model_name           TEXT
);
CREATE INDEX idx_post_analyses_post_id ON post_analyses(post_id);

CREATE TABLE patterns (
    pattern_id        TEXT PRIMARY KEY,
    pattern_name      TEXT,
    definition        TEXT,
    basic_structure   TEXT,
    primary_emotion   TEXT,
    viewer_motivation TEXT,
    share_motivation  TEXT,
    save_motivation   TEXT,
    pattern_status    TEXT,
    first_seen_at     TEXT,
    last_seen_at      TEXT,
    evidence_count    INTEGER,
    confidence        TEXT,
    created_at        TEXT,
    updated_at        TEXT
);

CREATE TABLE pattern_links (
    post_id          TEXT REFERENCES posts(post_id),
    pattern_id       TEXT REFERENCES patterns(pattern_id),
    relevance_score  REAL,
    is_primary       INTEGER,
    linked_at        TEXT,
    PRIMARY KEY (post_id, pattern_id)
);
CREATE INDEX idx_pattern_links_pattern_id ON pattern_links(pattern_id);

CREATE TABLE ideas (
    idea_id               TEXT PRIMARY KEY,
    created_at            TEXT,
    source_post_id        TEXT REFERENCES posts(post_id),
    source_pattern_id     TEXT REFERENCES patterns(pattern_id),
    title                 TEXT,
    concept               TEXT,
    hook                  TEXT,
    structure             TEXT,
    required_materials    TEXT, -- JSON array
    required_people       TEXT, -- JSON array
    difficulty            INTEGER,
    cost_level            INTEGER,
    recommended_duration  TEXT,
    recommended_platform  TEXT,
    target_emotion        TEXT,
    primary_kpi           TEXT,
    success_hypothesis    TEXT,
    risks                 TEXT,
    originality_method    TEXT,
    status                TEXT
);

CREATE TABLE own_posts (
    own_post_id       TEXT PRIMARY KEY,
    platform          TEXT,
    external_post_id  TEXT,
    canonical_url     TEXT,
    published_at      TEXT,
    title             TEXT,
    concept           TEXT,
    pattern_id        TEXT REFERENCES patterns(pattern_id),
    idea_id           TEXT REFERENCES ideas(idea_id),
    campaign          TEXT,
    created_at        TEXT
);

CREATE TABLE own_post_snapshots (
    snapshot_id           TEXT PRIMARY KEY,
    own_post_id           TEXT REFERENCES own_posts(own_post_id),
    captured_at           TEXT,
    post_age_hours        REAL,
    views                 INTEGER,
    impressions           INTEGER,
    reach                 INTEGER,
    non_follower_reach    INTEGER,
    likes                 INTEGER,
    comments              INTEGER,
    shares                INTEGER,
    saves                 INTEGER,
    reposts               INTEGER,
    profile_visits        INTEGER,
    followers_gained      INTEGER,
    website_clicks        INTEGER,
    inquiries             INTEGER,
    bookings              INTEGER,
    revenue_attributed    REAL,
    created_at            TEXT
);
CREATE INDEX idx_own_post_snapshots_own_post_id ON own_post_snapshots(own_post_id);

-- Computed by scripts/calculate_scores.py. Derived data, not a source
-- of truth; safe to drop/rebuild along with everything else.
CREATE TABLE research_scores (
    post_id                    TEXT REFERENCES posts(post_id),
    snapshot_id                TEXT REFERENCES metric_snapshots(snapshot_id),
    computed_at                TEXT,
    metric_field                TEXT,
    target_value                REAL,
    baseline_median              REAL,
    baseline_count               INTEGER,
    sufficient_baseline          INTEGER,
    outlier_multiplier          REAL,
    buzz_label                  TEXT,
    velocity_bucket              TEXT,
    research_priority_score      REAL,
    components_json              TEXT,
    explanation                  TEXT,
    PRIMARY KEY (post_id, snapshot_id)
);
CREATE INDEX idx_research_scores_score ON research_scores(research_priority_score);
