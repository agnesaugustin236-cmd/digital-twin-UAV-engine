import pytest

from simulation.cyber_attacks.attack_scenarios import AttackScenarios
from simulation.cyber_attacks.false_data_injection import FalseDataInjection
from simulation.cyber_attacks.sensor_manipulation import SensorManipulation


@pytest.fixture
def telemetry():
    return {
        "rpm": 5000,
        "oil_pressure": 4.0,
        "egt": 650,
        "vibration": 1.2,
    }


def test_false_data_injection(telemetry):
    injector = FalseDataInjection()

    attacked = injector.inject(
        telemetry,
        modifications={
            "rpm": 4000,
            "oil_pressure": 2.0,
        },
    )

    assert attacked["rpm"] == 4000
    assert attacked["oil_pressure"] == 2.0
    assert attacked["_cyber_attack"] is True
    assert attacked["_attack_type"] == "false_data_injection"

    # Original telemetry must remain unchanged.
    assert telemetry["rpm"] == 5000
    assert telemetry["oil_pressure"] == 4.0


def test_sensor_manipulation(telemetry):
    manipulator = SensorManipulation()

    attacked = manipulator.scale(
        telemetry,
        sensor="oil_pressure",
        factor=0.5,
    )

    assert attacked["oil_pressure"] == 2.0
    assert attacked["_cyber_attack"] is True
    assert attacked["_target_sensor"] == "oil_pressure"

    assert telemetry["oil_pressure"] == 4.0


def test_oil_pressure_attack_scenario(telemetry):
    scenarios = AttackScenarios()

    attacked = scenarios.oil_pressure_manipulation(
        telemetry,
        factor=0.5,
    )

    assert attacked["oil_pressure"] == 2.0
    assert attacked["_cyber_attack"] is True


def test_combined_attack(telemetry):
    scenarios = AttackScenarios()

    attacked = scenarios.combined_attack(telemetry)

    assert attacked["rpm"] == 4000
    assert attacked["oil_pressure"] == 2.0
    assert attacked["egt"] == 780
    assert attacked["vibration"] == pytest.approx(2.16)

    assert attacked["_cyber_attack"] is True


def test_healthy_scenario(telemetry):
    scenarios = AttackScenarios()

    result = scenarios.healthy(telemetry)

    assert result["rpm"] == 5000
    assert result["oil_pressure"] == 4.0
    assert result["egt"] == 650
    assert result["vibration"] == 1.2

    assert result["_cyber_attack"] is False
    assert result["_attack_type"] == "none"