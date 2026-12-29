import pytest

from ai_models.degradation.degradation_tracker import (
    DegradationAssessment,
    DegradationTracker,
)


def test_tracker_creation():
    tracker = DegradationTracker()

    assert tracker is not None
    assert tracker.stable_threshold == 0.05
    assert tracker.moderate_rate == -1.0
    assert tracker.high_rate == -3.0
    assert tracker.critical_rate == -5.0


def test_single_health_value_rate():
    tracker = DegradationTracker()

    rate = tracker.calculate_degradation_rate(
        [95]
    )

    assert rate == 0.0


def test_degradation_rate():
    tracker = DegradationTracker()

    history = [
        100,
        98,
        96,
        94,
        92,
    ]

    rate = tracker.calculate_degradation_rate(
        history
    )

    assert rate == -2.0


def test_improving_rate():
    tracker = DegradationTracker()

    history = [
        80,
        82,
        84,
        86,
        88,
    ]

    rate = tracker.calculate_degradation_rate(
        history
    )

    assert rate == 2.0


def test_trend_slope():
    tracker = DegradationTracker()

    history = [
        100,
        98,
        96,
        94,
        92,
    ]

    slope = tracker.calculate_trend_slope(
        history
    )

    assert slope == -2.0


def test_stable_trend():
    tracker = DegradationTracker()

    direction = (
        tracker.determine_trend_direction(
            0.01
        )
    )

    assert direction == "STABLE"


def test_improving_trend():
    tracker = DegradationTracker()

    direction = (
        tracker.determine_trend_direction(
            2.0
        )
    )

    assert direction == "IMPROVING"


def test_degrading_trend():
    tracker = DegradationTracker()

    direction = (
        tracker.determine_trend_direction(
            -2.0
        )
    )

    assert direction == "DEGRADING"


def test_none_degradation():
    tracker = DegradationTracker()

    level = (
        tracker.determine_degradation_level(
            0.0
        )
    )

    assert level == "NONE"


def test_low_degradation():
    tracker = DegradationTracker()

    level = (
        tracker.determine_degradation_level(
            -0.5
        )
    )

    assert level == "LOW"


def test_moderate_degradation():
    tracker = DegradationTracker()

    level = (
        tracker.determine_degradation_level(
            -1.5
        )
    )

    assert level == "MODERATE"


def test_high_degradation():
    tracker = DegradationTracker()

    level = (
        tracker.determine_degradation_level(
            -3.5
        )
    )

    assert level == "HIGH"


def test_critical_degradation():
    tracker = DegradationTracker()

    level = (
        tracker.determine_degradation_level(
            -5.5
        )
    )

    assert level == "CRITICAL"


def test_health_projection():
    tracker = DegradationTracker()

    projected = tracker.project_health(
        current_health=90,
        trend_slope=-2,
        future_steps=5,
    )

    assert projected == 80


def test_projection_is_clamped():
    tracker = DegradationTracker()

    projected = tracker.project_health(
        current_health=10,
        trend_slope=-5,
        future_steps=10,
    )

    assert projected == 0


def test_complete_assessment():
    tracker = DegradationTracker()

    history = [
        100,
        98,
        96,
        94,
        92,
    ]

    result = tracker.assess(
        health_history=history,
        future_steps=4,
    )

    assert isinstance(
        result,
        DegradationAssessment,
    )

    assert result.health_start == 100
    assert result.health_current == 92

    assert result.health_change == -8

    assert result.degradation_rate == -2

    assert result.trend_slope == -2

    assert result.trend_direction == "DEGRADING"

    assert result.degradation_level == "MODERATE"

    assert result.projected_health == 84


def test_improving_assessment():
    tracker = DegradationTracker()

    history = [
        80,
        82,
        84,
        86,
        88,
    ]

    result = tracker.assess(
        history
    )

    assert result.trend_direction == "IMPROVING"

    assert result.degradation_level == "NONE"


def test_stable_assessment():
    tracker = DegradationTracker()

    history = [
        90,
        90.01,
        89.99,
        90.0,
        90.01,
    ]

    result = tracker.assess(
        history
    )

    assert result.trend_direction == "STABLE"

    assert result.degradation_level == "NONE"


def test_empty_history():
    tracker = DegradationTracker()

    with pytest.raises(ValueError):
        tracker.assess([])


def test_invalid_health_value():
    tracker = DegradationTracker()

    with pytest.raises(ValueError):
        tracker.assess(
            [100, 95, 120]
        )


def test_negative_health_value():
    tracker = DegradationTracker()

    with pytest.raises(ValueError):
        tracker.assess(
            [100, 95, -5]
        )


def test_non_numeric_health():
    tracker = DegradationTracker()

    with pytest.raises(ValueError):
        tracker.assess(
            [100, "bad", 90]
        )


def test_negative_future_steps():
    tracker = DegradationTracker()

    with pytest.raises(ValueError):
        tracker.project_health(
            current_health=90,
            trend_slope=-2,
            future_steps=-1,
        )


def test_invalid_thresholds():
    with pytest.raises(ValueError):
        DegradationTracker(
            stable_threshold=-1
        )

    with pytest.raises(ValueError):
        DegradationTracker(
            moderate_rate=1
        )

    with pytest.raises(ValueError):
        DegradationTracker(
            moderate_rate=-1,
            high_rate=-0.5,
        )

    with pytest.raises(ValueError):
        DegradationTracker(
            high_rate=-3,
            critical_rate=-2,
        )