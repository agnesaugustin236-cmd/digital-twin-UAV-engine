from datetime import datetime

from database.schemas.telemetry_schema import EngineTelemetry
from simulation.telemetry_generator.telemetry_generator import (
    TelemetryGenerator,
)


def test_generator_creation():
    generator = TelemetryGenerator(seed=42)

    assert generator.engine_model is not None


def test_generate_telemetry():
    generator = TelemetryGenerator(seed=42)

    telemetry = generator.generate_list(
        engine_id="ENG-001",
        mission_id="MISSION-001",
        duration_seconds=10,
        sample_interval_seconds=1,
        altitude=1000,
        ambient_temperature=25,
    )

    assert len(telemetry) == 10

    assert all(
        isinstance(item, EngineTelemetry)
        for item in telemetry
    )


def test_telemetry_identification():
    generator = TelemetryGenerator(seed=42)

    telemetry = generator.generate_list(
        engine_id="ENG-TEST",
        mission_id="MISSION-TEST",
        duration_seconds=5,
        sample_interval_seconds=1,
    )

    assert all(
        item.engine_id == "ENG-TEST"
        for item in telemetry
    )

    assert all(
        item.mission_id == "MISSION-TEST"
        for item in telemetry
    )


def test_timestamps_progress():
    generator = TelemetryGenerator(seed=42)

    telemetry = generator.generate_list(
        engine_id="ENG-001",
        mission_id="MISSION-001",
        duration_seconds=5,
        sample_interval_seconds=1,
    )

    timestamps = [
        item.timestamp
        for item in telemetry
    ]

    assert all(
        isinstance(timestamp, datetime)
        for timestamp in timestamps
    )

    for first, second in zip(
        timestamps,
        timestamps[1:],
    ):
        assert second > first


def test_engine_values_are_positive():
    generator = TelemetryGenerator(seed=42)

    telemetry = generator.generate_list(
        engine_id="ENG-001",
        mission_id="MISSION-001",
        duration_seconds=10,
        sample_interval_seconds=1,
    )

    for item in telemetry:
        assert item.rpm > 0
        assert item.cht > 0
        assert item.egt > 0
        assert item.oil_pressure >= 0
        assert item.oil_temperature > 0
        assert item.fuel_flow >= 0
        assert item.vibration >= 0


def test_throttle_changes_engine_rpm():
    generator = TelemetryGenerator(seed=42)

    telemetry = generator.generate_list(
        engine_id="ENG-001",
        mission_id="MISSION-001",
        duration_seconds=60,
        sample_interval_seconds=1,
    )

    rpm_values = [
        item.rpm
        for item in telemetry
    ]

    assert max(rpm_values) > min(rpm_values)


def test_high_altitude_generation():
    generator = TelemetryGenerator(seed=42)

    sea_level = generator.generate_list(
        engine_id="ENG-001",
        mission_id="MISSION-SEA",
        duration_seconds=10,
        sample_interval_seconds=1,
        altitude=0,
        ambient_temperature=25,
    )

    high_altitude = generator.generate_list(
        engine_id="ENG-001",
        mission_id="MISSION-HIGH",
        duration_seconds=10,
        sample_interval_seconds=1,
        altitude=8000,
        ambient_temperature=25,
    )

    average_sea_level_rpm = sum(
        item.rpm for item in sea_level
    ) / len(sea_level)

    average_high_altitude_rpm = sum(
        item.rpm for item in high_altitude
    ) / len(high_altitude)

    assert average_high_altitude_rpm < average_sea_level_rpm


def test_hot_weather_generation():
    generator = TelemetryGenerator(seed=42)

    normal_weather = generator.generate_list(
        engine_id="ENG-001",
        mission_id="MISSION-NORMAL",
        duration_seconds=10,
        sample_interval_seconds=1,
        altitude=0,
        ambient_temperature=25,
    )

    hot_weather = generator.generate_list(
        engine_id="ENG-001",
        mission_id="MISSION-HOT",
        duration_seconds=10,
        sample_interval_seconds=1,
        altitude=0,
        ambient_temperature=45,
    )

    average_normal_cht = sum(
        item.cht for item in normal_weather
    ) / len(normal_weather)

    average_hot_cht = sum(
        item.cht for item in hot_weather
    ) / len(hot_weather)

    assert average_hot_cht > average_normal_cht


def test_invalid_duration():
    generator = TelemetryGenerator(seed=42)

    try:
        list(
            generator.generate(
                engine_id="ENG-001",
                mission_id="MISSION-001",
                duration_seconds=0,
            )
        )
        assert False
    except ValueError:
        assert True


def test_invalid_sample_interval():
    generator = TelemetryGenerator(seed=42)

    try:
        list(
            generator.generate(
                engine_id="ENG-001",
                mission_id="MISSION-001",
                duration_seconds=10,
                sample_interval_seconds=0,
            )
        )
        assert False
    except ValueError:
        assert True