import pytest

from ai_models.explainability.fault_explainer import (
    ExplanationFactor,
    FaultExplanation,
    FaultExplainer,
)


def create_overheating_telemetry():
    return {
        "rpm": 4800,
        "cht": 215,
        "egt": 880,
        "oil_pressure": 40,
        "oil_temperature": 135,
        "fuel_flow": 24,
        "vibration": 0.9,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 21,
    }


def create_normal_telemetry():
    return {
        "rpm": 4300,
        "cht": 145,
        "egt": 650,
        "oil_pressure": 50,
        "oil_temperature": 90,
        "fuel_flow": 18,
        "vibration": 0.45,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 20,
    }


def test_explainer_creation():
    explainer = FaultExplainer()

    assert explainer is not None
    assert explainer.max_factors == 5


def test_invalid_max_factors():
    with pytest.raises(ValueError):
        FaultExplainer(
            max_factors=0
        )


def test_deviation_inside_range():
    explainer = FaultExplainer()

    deviation = explainer.calculate_deviation(
        value=100,
        expected_min=80,
        expected_max=120,
    )

    assert deviation == 0.0


def test_deviation_above_range():
    explainer = FaultExplainer()

    deviation = explainer.calculate_deviation(
        value=140,
        expected_min=80,
        expected_max=120,
    )

    assert deviation == 0.5


def test_deviation_below_range():
    explainer = FaultExplainer()

    deviation = explainer.calculate_deviation(
        value=60,
        expected_min=80,
        expected_max=120,
    )

    assert deviation == 0.5


def test_invalid_deviation_range():
    explainer = FaultExplainer()

    with pytest.raises(ValueError):
        explainer.calculate_deviation(
            value=100,
            expected_min=120,
            expected_max=80,
        )


def test_severity_normal():
    explainer = FaultExplainer()

    assert (
        explainer.determine_severity(0)
        == "NORMAL"
    )


def test_severity_low():
    explainer = FaultExplainer()

    assert (
        explainer.determine_severity(0.1)
        == "LOW"
    )


def test_severity_moderate():
    explainer = FaultExplainer()

    assert (
        explainer.determine_severity(0.3)
        == "MODERATE"
    )


def test_severity_high():
    explainer = FaultExplainer()

    assert (
        explainer.determine_severity(0.7)
        == "HIGH"
    )


def test_severity_critical():
    explainer = FaultExplainer()

    assert (
        explainer.determine_severity(1.2)
        == "CRITICAL"
    )


def test_create_factor():
    explainer = FaultExplainer()

    telemetry = create_overheating_telemetry()

    factor = explainer.create_factor(
        telemetry,
        "cht",
    )

    assert isinstance(
        factor,
        ExplanationFactor,
    )

    assert factor.parameter == "cht"

    assert factor.value == 215

    assert factor.expected_min == 80

    assert factor.expected_max == 180

    assert factor.deviation > 0

    assert factor.severity in {
        "LOW",
        "MODERATE",
        "HIGH",
        "CRITICAL",
    }


def test_normal_factor():
    explainer = FaultExplainer()

    telemetry = create_normal_telemetry()

    factor = explainer.create_factor(
        telemetry,
        "cht",
    )

    assert factor.deviation == 0

    assert factor.severity == "NORMAL"


def test_invalid_parameter():
    explainer = FaultExplainer()

    telemetry = create_normal_telemetry()

    with pytest.raises(ValueError):
        explainer.create_factor(
            telemetry,
            "unknown_parameter",
        )


def test_rank_factors():
    explainer = FaultExplainer()

    telemetry = create_overheating_telemetry()

    factors = [
        explainer.create_factor(
            telemetry,
            "cht",
        ),
        explainer.create_factor(
            telemetry,
            "egt",
        ),
        explainer.create_factor(
            telemetry,
            "oil_temperature",
        ),
    ]

    ranked = explainer.rank_factors(
        factors
    )

    assert len(ranked) == 3

    assert (
        ranked[0].deviation
        >= ranked[1].deviation
    )

    assert (
        ranked[1].deviation
        >= ranked[2].deviation
    )


def test_overheating_contributing_factors():
    explainer = FaultExplainer()

    telemetry = create_overheating_telemetry()

    factors = (
        explainer.get_contributing_factors(
            telemetry,
            "overheating",
        )
    )

    assert len(factors) > 0

    assert len(factors) <= 5

    assert all(
        factor.deviation > 0
        for factor in factors
    )


def test_normal_has_no_contributing_factors():
    explainer = FaultExplainer()

    telemetry = create_normal_telemetry()

    factors = (
        explainer.get_contributing_factors(
            telemetry,
            "normal",
        )
    )

    assert factors == []


def test_invalid_fault_class():
    explainer = FaultExplainer()

    telemetry = create_normal_telemetry()

    with pytest.raises(ValueError):
        explainer.get_contributing_factors(
            telemetry,
            "unknown_fault",
        )


def test_summary_with_factors():
    explainer = FaultExplainer()

    telemetry = create_overheating_telemetry()

    factors = (
        explainer.get_contributing_factors(
            telemetry,
            "overheating",
        )
    )

    summary = explainer.generate_summary(
        predicted_fault="overheating",
        confidence=0.92,
        factors=factors,
    )

    assert "Overheating" in summary

    assert "92.0%" in summary

    assert "Cylinder Head Temperature" in summary


def test_normal_summary():
    explainer = FaultExplainer()

    summary = explainer.generate_summary(
        predicted_fault="normal",
        confidence=0.95,
        factors=[],
    )

    assert (
        "within the expected"
        in summary
    )


def test_invalid_confidence():
    explainer = FaultExplainer()

    with pytest.raises(ValueError):
        explainer.generate_summary(
            predicted_fault="overheating",
            confidence=1.5,
            factors=[],
        )


def test_overheating_recommendations():
    explainer = FaultExplainer()

    telemetry = create_overheating_telemetry()

    factors = (
        explainer.get_contributing_factors(
            telemetry,
            "overheating",
        )
    )

    recommendations = (
        explainer.generate_recommendations(
            predicted_fault="overheating",
            factors=factors,
        )
    )

    assert len(
        recommendations
    ) > 0

    assert any(
        "cooling" in recommendation.lower()
        for recommendation in recommendations
    )


def test_complete_explanation():
    explainer = FaultExplainer()

    telemetry = create_overheating_telemetry()

    result = explainer.explain(
        telemetry=telemetry,
        predicted_fault="overheating",
        confidence=0.92,
    )

    assert isinstance(
        result,
        FaultExplanation,
    )

    assert result.predicted_fault == "overheating"

    assert result.confidence == 0.92

    assert len(
        result.contributing_factors
    ) > 0

    assert len(
        result.recommendations
    ) > 0

    assert "Overheating" in result.summary


def test_complete_normal_explanation():
    explainer = FaultExplainer()

    telemetry = create_normal_telemetry()

    result = explainer.explain(
        telemetry=telemetry,
        predicted_fault="normal",
        confidence=0.99,
    )

    assert result.predicted_fault == "normal"

    assert result.confidence == 0.99

    assert result.contributing_factors == []

    assert len(
        result.recommendations
    ) > 0


def test_object_telemetry_support():
    class TelemetryObject:
        cht = 215
        egt = 880
        rpm = 4800
        oil_pressure = 40
        oil_temperature = 135
        fuel_flow = 24
        vibration = 0.9
        battery_voltage = 24
        alternator_voltage = 28
        alternator_current = 12
        injection_timing = 21

    explainer = FaultExplainer()

    result = explainer.explain(
        telemetry=TelemetryObject(),
        predicted_fault="overheating",
        confidence=0.90,
    )

    assert result.predicted_fault == "overheating"

    assert len(
        result.contributing_factors
    ) > 0