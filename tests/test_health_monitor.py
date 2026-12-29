from database.schemas.telemetry_schema import EngineTelemetry
from maintenance.health_monitor import (
    HealthAssessment,
    HealthMonitor,
)


def create_sample_telemetry():
    return EngineTelemetry(
        engine_id="ENG-001",
        mission_id="MISSION-001",
        timestamp="2026-08-30T00:00:00Z",

        rpm=4500,
        cht=150,
        egt=650,

        oil_pressure=50,
        oil_temperature=90,

        fuel_flow=18,
        vibration=0.5,

        battery_voltage=24,
        alternator_voltage=28,
        alternator_current=12,

        injection_timing=20,

        ambient_temperature=25,
        altitude=2000,
        throttle_position=65,

        operating_condition="normal",
        fault_label=None,
    )


def test_health_monitor_creation():
    monitor = HealthMonitor()

    assert monitor is not None
    assert len(
        monitor.monitored_parameters
    ) == 11


def test_health_assessment_creation():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    result = monitor.assess(
        telemetry
    )

    assert isinstance(
        result,
        HealthAssessment,
    )


def test_normal_engine_health():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    result = monitor.assess(
        telemetry
    )

    assert 0 <= result.health_index <= 100

    assert result.health_status == "HEALTHY"

    assert result.alerts == []

    assert (
        result.recommendations
        == ["No immediate maintenance action required."]
    )


def test_parameter_scores_exist():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    result = monitor.assess(
        telemetry
    )

    assert "rpm" in result.parameter_scores
    assert "cht" in result.parameter_scores
    assert "egt" in result.parameter_scores
    assert "oil_pressure" in result.parameter_scores
    assert "oil_temperature" in result.parameter_scores
    assert "fuel_flow" in result.parameter_scores
    assert "vibration" in result.parameter_scores
    assert "battery_voltage" in result.parameter_scores
    assert "alternator_voltage" in result.parameter_scores
    assert "alternator_current" in result.parameter_scores
    assert "injection_timing" in result.parameter_scores


def test_parameter_scores_are_bounded():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    result = monitor.assess(
        telemetry
    )

    for score in result.parameter_scores.values():
        assert 0 <= score <= 100


def test_high_temperature_warning():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    modified = telemetry.model_copy(
        update={
            "cht": 200,
            "egt": 820,
            "oil_temperature": 125,
        }
    )

    result = monitor.assess(
        modified
    )

    assert result.health_index < 100

    assert (
        result.health_status
        in ["DEGRADED", "WARNING", "CRITICAL"]
    )

    assert any(
        "Cylinder Head Temperature"
        in alert
        for alert in result.alerts
    )

    assert any(
        "Exhaust Gas Temperature"
        in alert
        for alert in result.alerts
    )


def test_low_oil_pressure():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    modified = telemetry.model_copy(
        update={
            "oil_pressure": 15,
        }
    )

    result = monitor.assess(
        modified
    )

    assert result.health_index < 100

    assert any(
        "oil pressure"
        in alert.lower()
        for alert in result.alerts
    )

    assert any(
        "lubrication"
        in recommendation.lower()
        for recommendation in result.recommendations
    )


def test_abnormal_vibration():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    modified = telemetry.model_copy(
        update={
            "vibration": 1.8,
        }
    )

    result = monitor.assess(
        modified
    )

    assert result.health_index < 100

    assert any(
        "vibration"
        in alert.lower()
        for alert in result.alerts
    )


def test_low_battery():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    modified = telemetry.model_copy(
        update={
            "battery_voltage": 21,
        }
    )

    result = monitor.assess(
        modified
    )

    assert result.health_index < 100

    assert any(
        "battery"
        in alert.lower()
        for alert in result.alerts
    )


def test_low_alternator_voltage():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    modified = telemetry.model_copy(
        update={
            "alternator_voltage": 24,
        }
    )

    result = monitor.assess(
        modified
    )

    assert result.health_index < 100

    assert any(
        "alternator"
        in alert.lower()
        for alert in result.alerts
    )


def test_injection_timing_deviation():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    modified = telemetry.model_copy(
        update={
            "injection_timing": 32,
        }
    )

    result = monitor.assess(
        modified
    )

    assert result.health_index < 100

    assert any(
        "injection timing"
        in alert.lower()
        for alert in result.alerts
    )


def test_fault_label_generates_alert():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    modified = telemetry.model_copy(
        update={
            "fault_label": "misfire",
            "operating_condition": "misfire",
        }
    )

    result = monitor.assess(
        modified
    )

    assert any(
        "misfire"
        in alert.lower()
        for alert in result.alerts
    )


def test_critical_condition():
    monitor = HealthMonitor()

    telemetry = create_sample_telemetry()

    modified = telemetry.model_copy(
        update={
            "cht": 220,
            "egt": 900,
            "oil_pressure": 10,
            "oil_temperature": 140,
            "vibration": 2.0,
            "battery_voltage": 20,
            "alternator_voltage": 22,
        }
    )

    result = monitor.assess(
        modified
    )

    assert result.health_index < 50

    assert result.health_status == "CRITICAL"

    assert len(result.alerts) > 0

    assert len(
        result.recommendations
    ) > 0


def test_invalid_telemetry():
    monitor = HealthMonitor()

    try:
        monitor.assess(
            "invalid telemetry"
        )
        assert False
    except TypeError:
        assert True