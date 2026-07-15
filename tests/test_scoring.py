from __future__ import annotations

from sns_buzz_lab import scoring

SCORING_CONFIG = {
    "buzz_labels": {
        "normal": {"min": 0, "max": 2},
        "hit": {"min": 2, "max": 5},
        "mini_buzz": {"min": 5, "max": 10},
        "buzz": {"min": 10, "max": 30},
        "mega_buzz": {"min": 30, "max": None},
    },
    "minimum_baseline_posts": 5,
    "weights": {
        "outlier_multiplier": 30,
        "velocity": 20,
        "absolute_reach": 15,
        "engagement": 15,
        "novelty": 10,
        "data_confidence": 10,
    },
    "absolute_reach_reference": {"low": 1000, "mid": 10000, "high": 100000},
}


def test_median_ignores_none():
    assert scoring.median([1, None, 2, 3]) == 2


def test_median_empty_is_none():
    assert scoring.median([]) is None
    assert scoring.median([None, None]) is None


def test_outlier_multiplier_normal_case():
    baseline = [900, 1000, 1100, 950, 1050]  # median = 1000
    result = scoring.outlier_multiplier(20000, baseline, minimum_baseline_posts=5)
    assert result.sufficient_baseline is True
    assert result.baseline_median == 1000
    assert result.multiplier == 20.0


def test_outlier_multiplier_insufficient_baseline():
    baseline = [900, 1000, 1100]  # only 3, need 5
    result = scoring.outlier_multiplier(20000, baseline, minimum_baseline_posts=5)
    assert result.sufficient_baseline is False
    assert result.multiplier is None


def test_outlier_multiplier_zero_median_avoids_division_by_zero():
    baseline = [0, 0, 0, 0, 0]
    result = scoring.outlier_multiplier(500, baseline, minimum_baseline_posts=5)
    assert result.sufficient_baseline is True
    assert result.multiplier is None
    assert result.note is not None


def test_buzz_label_bands():
    labels = SCORING_CONFIG["buzz_labels"]
    assert scoring.buzz_label(1.0, labels) == "NORMAL"
    assert scoring.buzz_label(2.0, labels) == "HIT"
    assert scoring.buzz_label(4.9, labels) == "HIT"
    assert scoring.buzz_label(5.0, labels) == "MINI_BUZZ"
    assert scoring.buzz_label(10.0, labels) == "BUZZ"
    assert scoring.buzz_label(29.9, labels) == "BUZZ"
    assert scoring.buzz_label(30.0, labels) == "MEGA_BUZZ"
    assert scoring.buzz_label(1000.0, labels) == "MEGA_BUZZ"
    assert scoring.buzz_label(None, labels) is None


def test_primary_metric_platform_priority():
    field, value = scoring.primary_metric("x", {"impressions": 500, "views": 100})
    assert field == "impressions"
    assert value == 500

    field, value = scoring.primary_metric("instagram", {"reach": 700})
    assert field == "reach"
    assert value == 700

    field, value = scoring.primary_metric("unknown_platform", {"impressions": 42})
    assert field == "impressions"
    assert value == 42

    field, value = scoring.primary_metric("x", {})
    assert field is None
    assert value is None


def test_redistribute_weights_missing_component_not_scored_as_zero():
    weights = {"a": 50, "b": 30, "c": 20}
    available = {"a": 0.5, "b": None, "c": 0.2}
    redistributed = scoring.redistribute_weights(weights, available)
    # b is missing, so its weight is spread across a and c proportionally
    assert set(redistributed) == {"a", "c"}
    assert round(sum(redistributed.values()), 6) == 100
    # a had 50/70 of the remaining weight
    assert round(redistributed["a"], 2) == round(100 * (50 / 70), 2)


def test_research_priority_score_missing_all_is_none():
    outlier = scoring.OutlierResult(None, None, 0, False, None, "no baseline")
    result = scoring.research_priority_score(outlier, None, None, None, None, None, SCORING_CONFIG)
    assert result.score is None
    assert result.missing_components


def test_research_priority_score_full_data_gives_high_score():
    outlier = scoring.OutlierResult(30.0, 1000, 10, True, "views")
    result = scoring.research_priority_score(
        outlier,
        post_age_hours=12,
        reach_value=150000,
        engagement_component=1.0,
        novelty_component=1.0,
        confidence_component=1.0,
        scoring_config=SCORING_CONFIG,
    )
    assert result.score is not None
    assert result.score > 90
    assert not result.missing_components
