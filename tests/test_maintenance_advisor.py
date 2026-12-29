import math

import pytest

from maintenance.advisory.maintenance_advisor import (
    MaintenanceAdvisory,
    MaintenanceAdvisor,
)


def test_advisor_creation():
    advisor = MaintenanceAdvisor()

    assert advisor is not None
    assert advisor.monitor_health_threshold == 90.0
    assert advisor.scheduled_health_threshold == 75.0
    assert advisor.urgent_health_threshold == 50.0
    assert advisor.critical_health_threshold == 30.0


def test_health_priority_normal():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_health_priority(95)
        == "NORMAL"
    )


def test_health_priority_monitor():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_health_priority(85)
        == "MONITOR"
    )


def test_health_priority_scheduled():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_health_priority(70)
        == "SCHEDULED"
    )


def test_health_priority_urgent():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_health_priority(45)
        == "URGENT"
    )


def test_health_priority_critical():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_health_priority(20)
        == "CRITICAL"
    )


def test_invalid_health_index():
    advisor = MaintenanceAdvisor()

    with pytest.raises(ValueError):
        advisor.determine_health_priority(
            101
        )


def test_rul_priority_none():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_rul_priority(100)
        is None
    )


def test_rul_priority_urgent():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_rul_priority(40)
        == "URGENT"
    )


def test_rul_priority_critical():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_rul_priority(5)
        == "CRITICAL"
    )


def test_infinite_rul_priority():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_rul_priority(
            float("inf")
        )
        is None
    )


def test_degradation_priority():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_degradation_priority(
            "CRITICAL"
        )
        == "CRITICAL"
    )

    assert (
        advisor.determine_degradation_priority(
            "HIGH"
        )
        == "URGENT"
    )

    assert (
        advisor.determine_degradation_priority(
            "MODERATE"
        )
        == "SCHEDULED"
    )

    assert (
        advisor.determine_degradation_priority(
            "LOW"
        )
        == "MONITOR"
    )

    assert (
        advisor.determine_degradation_priority(
            "NONE"
        )
        is None
    )


def test_invalid_degradation_level():
    advisor = MaintenanceAdvisor()

    with pytest.raises(ValueError):
        advisor.determine_degradation_priority(
            "UNKNOWN_LEVEL"
        )


def test_fault_priority_normal():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_fault_priority(
            "normal",
            0.99,
        )
        is None
    )


def test_fault_priority_overheating():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_fault_priority(
            "overheating",
            0.90,
        )
        == "URGENT"
    )


def test_fault_priority_misfire():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_fault_priority(
            "misfire",
            0.90,
        )
        == "SCHEDULED"
    )


def test_low_confidence_fault():
    advisor = MaintenanceAdvisor()

    assert (
        advisor.determine_fault_priority(
            "overheating",
            0.50,
        )
        == "MONITOR"
    )


def test_invalid_fault_confidence():
    advisor = MaintenanceAdvisor()

    with pytest.raises(ValueError):
        advisor.determine_fault_priority(
            "overheating",
            1.5,
        )


def test_normal_health_status():
    advisor = MaintenanceAdvisor()

    status = advisor.normalize_health_status(
        None,
        95,
    )

    assert status == "HEALTHY"


def test_degraded_health_status():
    advisor = MaintenanceAdvisor()

    status = advisor.normalize_health_status(
        None,
        70,
    )

    assert status == "DEGRADED"


def test_critical_health_status():
    advisor = MaintenanceAdvisor()

    status = advisor.normalize_health_status(
        None,
        20,
    )

    assert status == "CRITICAL"


def test_supplied_health_status():
    advisor = MaintenanceAdvisor()

    status = advisor.normalize_health_status(
        "WARNING",
        90,
    )

    assert status == "WARNING"


def test_build_reasons():
    advisor = MaintenanceAdvisor()

    health = {
        "health_index": 45,
        "health_status": "WARNING",
    }

    fault = {
        "predicted_fault": "overheating",
        "confidence": 0.90,
    }

    degradation = {
        "degradation_level": "HIGH",
    }

    rul = {
        "rul_steps": 20,
    }

    explanation = {
        "contributing_factors": [
            {
                "parameter": "cht",
                "severity": "CRITICAL",
            }
        ]
    }

    reasons = advisor.build_reasons(
        health_index=45,
        health_status="WARNING",
        predicted_fault="overheating",
        fault_confidence=0.90,
        degradation_level="HIGH",
        rul_steps=20,
        explanation=explanation,
    )

    assert len(reasons) > 0

    assert any(
        "45.00" in reason
        for reason in reasons
    )

    assert any(
        "Overheating" in reason
        for reason in reasons
    )


def test_normal_recommendations():
    advisor = MaintenanceAdvisor()

    recommendations = (
        advisor.build_recommendations(
            priority="NORMAL",
            predicted_fault="normal",
        )
    )

    assert len(
        recommendations
    ) > 0


def test_overheating_recommendations():
    advisor = MaintenanceAdvisor()

    recommendations = (
        advisor.build_recommendations(
            priority="URGENT",
            predicted_fault="overheating",
        )
    )

    assert any(
        "cooling" in recommendation.lower()
        for recommendation in recommendations
    )


def test_advisory_normal_case():
    advisor = MaintenanceAdvisor()

    result = advisor.assess(
        health_assessment={
            "health_index": 95,
            "health_status": "HEALTHY",
        },
        fault_result={
            "predicted_fault": "normal",
            "confidence": 0.98,
        },
        degradation_assessment={
            "degradation_level": "NONE",
        },
        rul_estimate={
            "rul_steps": float("inf"),
            "rul_category": "VERY_HIGH",
        },
    )

    assert isinstance(
        result,
        MaintenanceAdvisory,
    )

    assert result.priority == "NORMAL"

    assert result.action == "CONTINUE MISSION"

    assert result.predicted_fault == "normal"

    assert result.health_index == 95

    assert math.isinf(
        result.rul_steps
    )


def test_advisory_overheating_case():
    advisor = MaintenanceAdvisor()

    result = advisor.assess(
        health_assessment={
            "health_index": 45,
            "health_status": "WARNING",
        },
        anomaly_result={
            "is_anomaly": True,
        },
        fault_result={
            "predicted_fault": "overheating",
            "confidence": 0.92,
        },
        degradation_assessment={
            "degradation_level": "HIGH",
        },
        rul_estimate={
            "rul_steps": 25,
            "rul_category": "LOW",
        },
        explanation={
            "contributing_factors": [
                {
                    "parameter": "cht",
                    "severity": "CRITICAL",
                },
                {
                    "parameter": "egt",
                    "severity": "CRITICAL",
                },
            ],
            "recommendations": [
                "Inspect engine cooling system."
            ],
        },
    )

    assert result.priority == "URGENT"

    assert result.action == "INSPECTION REQUIRED"

    assert result.predicted_fault == "overheating"

    assert result.fault_confidence == 0.92

    assert result.health_index == 45

    assert result.degradation_level == "HIGH"

    assert result.rul_steps == 25

    assert len(
        result.reasons
    ) > 0

    assert len(
        result.recommendations
    ) > 0


def test_advisory_critical_case():
    advisor = MaintenanceAdvisor()

    result = advisor.assess(
        health_assessment={
            "health_index": 25,
            "health_status": "CRITICAL",
        },
        fault_result={
            "predicted_fault": "lubrication_issue",
            "confidence": 0.95,
        },
        degradation_assessment={
            "degradation_level": "CRITICAL",
        },
        rul_estimate={
            "rul_steps": 5,
            "rul_category": "CRITICAL",
        },
    )

    assert result.priority == "CRITICAL"

    assert (
        result.action
        == "MISSION STOP / IMMEDIATE INSPECTION"
    )

    assert result.rul_steps == 5


def test_advisory_rul_can_escalate_priority():
    advisor = MaintenanceAdvisor()

    result = advisor.assess(
        health_assessment={
            "health_index": 90,
            "health_status": "HEALTHY",
        },
        fault_result={
            "predicted_fault": "normal",
            "confidence": 0.95,
        },
        degradation_assessment={
            "degradation_level": "NONE",
        },
        rul_estimate={
            "rul_steps": 5,
            "rul_category": "CRITICAL",
        },
    )

    assert result.priority == "CRITICAL"


def test_dictionary_and_object_inputs():
    advisor = MaintenanceAdvisor()

    class Health:
        health_index = 70
        health_status = "DEGRADED"

    class Fault:
        predicted_fault = "misfire"
        confidence = 0.85

    class Degradation:
        degradation_level = "MODERATE"

    class RUL:
        rul_steps = 100
        rul_category = "MODERATE"

    result = advisor.assess(
        health_assessment=Health(),
        fault_result=Fault(),
        degradation_assessment=Degradation(),
        rul_estimate=RUL(),
    )

    assert result.priority == "SCHEDULED"

    assert result.predicted_fault == "misfire"

    assert result.rul_steps == 100


def test_invalid_constructor_thresholds():
    with pytest.raises(ValueError):
        MaintenanceAdvisor(
            monitor_health_threshold=50,
            scheduled_health_threshold=75,
        )

    with pytest.raises(ValueError):
        MaintenanceAdvisor(
            critical_rul_steps=50,
            urgent_rul_steps=10,
        )

    with pytest.raises(ValueError):
        MaintenanceAdvisor(
            fault_confidence_threshold=0,
        )