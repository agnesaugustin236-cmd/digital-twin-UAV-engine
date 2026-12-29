import math

import pytest

from ai_models.rul_prediction.rul_estimator import (
    RULEstimate,
    RULEstimator,
)


def test_estimator_creation():
    estimator = RULEstimator()

    assert estimator is not None

    assert estimator.failure_threshold == 30.0

    assert estimator.critical_steps == 10.0

    assert estimator.low_steps == 50.0

    assert estimator.moderate_steps == 150.0

    assert estimator.high_steps == 300.0


def test_degradation_rate():
    estimator = RULEstimator()

    history = [
        100,
        98,
        96,
        94,
        92,
    ]

    rate = (
        estimator.calculate_degradation_rate(
            history
        )
    )

    assert rate == -2.0


def test_improving_rate():
    estimator = RULEstimator()

    history = [
        80,
        82,
        84,
        86,
    ]

    rate = (
        estimator.calculate_degradation_rate(
            history
        )
    )

    assert rate == 2.0


def test_single_value_rate():
    estimator = RULEstimator()

    rate = (
        estimator.calculate_degradation_rate(
            [90]
        )
    )

    assert rate == 0.0


def test_trend_slope():
    estimator = RULEstimator()

    history = [
        100,
        98,
        96,
        94,
        92,
    ]

    slope = (
        estimator.calculate_trend_slope(
            history
        )
    )

    assert slope == -2.0


def test_rul_estimation():
    estimator = RULEstimator(
        failure_threshold=30
    )

    rul = estimator.estimate_rul(
        current_health=90,
        degradation_rate=-2,
    )

    assert rul == 30.0


def test_rul_zero_at_failure_threshold():
    estimator = RULEstimator(
        failure_threshold=30
    )

    rul = estimator.estimate_rul(
        current_health=30,
        degradation_rate=-2,
    )

    assert rul == 0.0


def test_rul_zero_below_failure_threshold():
    estimator = RULEstimator(
        failure_threshold=30
    )

    rul = estimator.estimate_rul(
        current_health=20,
        degradation_rate=-2,
    )

    assert rul == 0.0


def test_rul_for_improving_engine():
    estimator = RULEstimator()

    rul = estimator.estimate_rul(
        current_health=90,
        degradation_rate=2,
    )

    assert math.isinf(rul)


def test_rul_for_stable_engine():
    estimator = RULEstimator()

    rul = estimator.estimate_rul(
        current_health=90,
        degradation_rate=0,
    )

    assert math.isinf(rul)


def test_trend_based_rul():
    estimator = RULEstimator(
        failure_threshold=30
    )

    rul = (
        estimator.estimate_rul_from_trend(
            current_health=90,
            trend_slope=-3,
        )
    )

    assert rul == 20.0


def test_failure_step():
    estimator = RULEstimator(
        failure_threshold=30
    )

    failure_step = (
        estimator.estimate_failure_step(
            history_length=11,
            current_health=90,
            degradation_rate=-2,
        )
    )

    assert failure_step == 40.0


def test_infinite_failure_step():
    estimator = RULEstimator()

    failure_step = (
        estimator.estimate_failure_step(
            history_length=10,
            current_health=90,
            degradation_rate=0,
        )
    )

    assert math.isinf(
        failure_step
    )


def test_critical_rul_category():
    estimator = RULEstimator()

    assert (
        estimator.determine_rul_category(
            5
        )
        == "CRITICAL"
    )


def test_low_rul_category():
    estimator = RULEstimator()

    assert (
        estimator.determine_rul_category(
            30
        )
        == "LOW"
    )


def test_moderate_rul_category():
    estimator = RULEstimator()

    assert (
        estimator.determine_rul_category(
            100
        )
        == "MODERATE"
    )


def test_high_rul_category():
    estimator = RULEstimator()

    assert (
        estimator.determine_rul_category(
            250
        )
        == "HIGH"
    )


def test_very_high_rul_category():
    estimator = RULEstimator()

    assert (
        estimator.determine_rul_category(
            500
        )
        == "VERY_HIGH"
    )


def test_infinite_rul_category():
    estimator = RULEstimator()

    assert (
        estimator.determine_rul_category(
            float("inf")
        )
        == "VERY_HIGH"
    )


def test_confidence_single_value():
    estimator = RULEstimator()

    confidence = (
        estimator.calculate_confidence(
            [90]
        )
    )

    assert confidence == 0.0


def test_confidence_degrading_history():
    estimator = RULEstimator()

    history = [
        100,
        98,
        96,
        94,
        92,
        90,
    ]

    confidence = (
        estimator.calculate_confidence(
            history
        )
    )

    assert confidence > 0.0

    assert confidence <= 1.0


def test_complete_assessment():
    estimator = RULEstimator(
        failure_threshold=30
    )

    history = [
        100,
        98,
        96,
        94,
        92,
    ]

    result = estimator.assess(
        history
    )

    assert isinstance(
        result,
        RULEstimate,
    )

    assert result.current_health == 92

    assert result.failure_threshold == 30

    assert result.degradation_rate == -2

    assert result.trend_slope == -2

    assert result.rul_steps == 31.0

    assert result.projected_failure_step == 35.0

    assert result.rul_category == "LOW"

    assert 0 <= result.confidence <= 1


def test_empty_history():
    estimator = RULEstimator()

    with pytest.raises(ValueError):
        estimator.assess([])


def test_invalid_health_value():
    estimator = RULEstimator()

    with pytest.raises(ValueError):
        estimator.assess(
            [100, 95, 110]
        )


def test_negative_health_value():
    estimator = RULEstimator()

    with pytest.raises(ValueError):
        estimator.assess(
            [100, 95, -1]
        )


def test_non_numeric_health():
    estimator = RULEstimator()

    with pytest.raises(ValueError):
        estimator.assess(
            [100, "invalid", 90]
        )


def test_invalid_failure_threshold():
    with pytest.raises(ValueError):
        RULEstimator(
            failure_threshold=0
        )

    with pytest.raises(ValueError):
        RULEstimator(
            failure_threshold=100
        )


def test_invalid_rul_thresholds():
    with pytest.raises(ValueError):
        RULEstimator(
            critical_steps=0
        )

    with pytest.raises(ValueError):
        RULEstimator(
            critical_steps=50,
            low_steps=20,
        )

    with pytest.raises(ValueError):
        RULEstimator(
            low_steps=100,
            moderate_steps=50,
        )

    with pytest.raises(ValueError):
        RULEstimator(
            moderate_steps=300,
            high_steps=100,
        )


def test_invalid_current_health():
    estimator = RULEstimator()

    with pytest.raises(ValueError):
        estimator.estimate_rul(
            current_health=101,
            degradation_rate=-2,
        )

    with pytest.raises(ValueError):
        estimator.estimate_rul(
            current_health=-1,
            degradation_rate=-2,
        )


def test_invalid_history_length():
    estimator = RULEstimator()

    with pytest.raises(ValueError):
        estimator.estimate_failure_step(
            history_length=0,
            current_health=90,
            degradation_rate=-2,
        )