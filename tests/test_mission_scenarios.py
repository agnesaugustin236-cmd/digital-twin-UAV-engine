from database.schemas.telemetry_schema import EngineTelemetry
from simulation.scenarios.mission_scenarios import (
    MissionScenarioSimulator,
)


def test_simulator_creation():
    simulator = MissionScenarioSimulator(seed=42)

    assert simulator is not None
    assert simulator.engine_model is not None
    assert simulator.telemetry_generator is not None


def test_supported_scenarios():
    simulator = MissionScenarioSimulator()

    assert "high_altitude" in simulator.SUPPORTED_SCENARIOS
    assert "endurance" in simulator.SUPPORTED_SCENARIOS
    assert "hot_weather" in simulator.SUPPORTED_SCENARIOS
    assert "rapid_throttle" in simulator.SUPPORTED_SCENARIOS


def test_high_altitude_mission():
    simulator = MissionScenarioSimulator(seed=42)

    telemetry = list(
        simulator.high_altitude_mission(
            engine_id="ENG-001",
            mission_id="MISSION-HIGH",
            duration_seconds=10,
            altitude=8000,
            ambient_temperature=15,
        )
    )

    assert len(telemetry) == 10

    assert all(
        isinstance(item, EngineTelemetry)
        for item in telemetry
    )

    assert all(
        item.altitude > 7000
        for item in telemetry
    )


def test_endurance_mission():
    simulator = MissionScenarioSimulator(seed=42)

    telemetry = list(
        simulator.endurance_mission(
            engine_id="ENG-001",
            mission_id="MISSION-ENDURANCE",
            duration_seconds=30,
            altitude=5000,
            ambient_temperature=25,
        )
    )

    assert len(telemetry) == 30

    assert all(
        item.mission_id == "MISSION-ENDURANCE"
        for item in telemetry
    )


def test_hot_weather_mission():
    simulator = MissionScenarioSimulator(seed=42)

    telemetry = list(
        simulator.hot_weather_mission(
            engine_id="ENG-001",
            mission_id="MISSION-HOT",
            duration_seconds=10,
            altitude=2000,
            ambient_temperature=45,
        )
    )

    assert len(telemetry) == 10

    assert all(
        item.ambient_temperature > 40
        for item in telemetry
    )


def test_rapid_throttle_mission():
    simulator = MissionScenarioSimulator(seed=42)

    telemetry = list(
        simulator.rapid_throttle_mission(
            engine_id="ENG-001",
            mission_id="MISSION-THROTTLE",
            duration_seconds=16,
            altitude=2000,
            ambient_temperature=25,
        )
    )

    assert len(telemetry) == 16

    throttle_values = [
        item.throttle_position
        for item in telemetry
    ]

    assert max(throttle_values) > 70
    assert min(throttle_values) < 40


def test_rapid_throttle_changes_rpm():
    simulator = MissionScenarioSimulator(seed=42)

    telemetry = list(
        simulator.rapid_throttle_mission(
            engine_id="ENG-001",
            mission_id="MISSION-THROTTLE",
            duration_seconds=16,
            altitude=2000,
            ambient_temperature=25,
        )
    )

    rpm_values = [
        item.rpm
        for item in telemetry
    ]

    assert max(rpm_values) > min(rpm_values)


def test_generic_scenario_generator():
    simulator = MissionScenarioSimulator(seed=42)

    telemetry = list(
        simulator.generate(
            scenario="high_altitude",
            engine_id="ENG-001",
            mission_id="MISSION-GENERIC",
            duration_seconds=5,
        )
    )

    assert len(telemetry) == 5

    assert all(
        item.mission_id == "MISSION-GENERIC"
        for item in telemetry
    )


def test_invalid_scenario():
    simulator = MissionScenarioSimulator()

    try:
        list(
            simulator.generate(
                scenario="unknown_scenario",
                engine_id="ENG-001",
                mission_id="MISSION-001",
                duration_seconds=5,
            )
        )
        assert False
    except ValueError:
        assert True


def test_invalid_high_altitude():
    simulator = MissionScenarioSimulator()

    try:
        list(
            simulator.high_altitude_mission(
                engine_id="ENG-001",
                mission_id="MISSION-001",
                duration_seconds=5,
                altitude=0,
            )
        )
        assert False
    except ValueError:
        assert True


def test_invalid_hot_weather():
    simulator = MissionScenarioSimulator()

    try:
        list(
            simulator.hot_weather_mission(
                engine_id="ENG-001",
                mission_id="MISSION-001",
                duration_seconds=5,
                ambient_temperature=25,
            )
        )
        assert False
    except ValueError:
        assert True