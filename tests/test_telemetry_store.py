from datetime import datetime, timezone

import pytest

from database.models.telemetry_model import TelemetryRecord
from database.telemetry_store import TelemetryStore


def create_telemetry(
    engine_id="ENG-001",
    mission_id="MISSION-001",
    minute=0,
):
    return TelemetryRecord(
        engine_id=engine_id,
        mission_id=mission_id,
        timestamp=datetime(
            2026,
            8,
            30,
            10,
            minute,
            tzinfo=timezone.utc,
        ),
        rpm=4300,
        cht=145,
        egt=650,
        oil_pressure=50,
        oil_temperature=90,
        fuel_flow=18,
        vibration=0.45,
        battery_voltage=24,
        alternator_voltage=28,
        alternator_current=12,
        injection_timing=20,
        ambient_temperature=25,
        altitude=2000,
        throttle_position=60,
        operating_condition="normal",
        fault_label=None,
    )


def test_store_creation():
    store = TelemetryStore()

    assert store.count() == 0
    assert store.get_all() == []


def test_save_telemetry():
    store = TelemetryStore()

    telemetry = create_telemetry()

    result = store.save(
        telemetry
    )

    assert result == telemetry
    assert store.count() == 1


def test_save_requires_telemetry_record():
    store = TelemetryStore()

    with pytest.raises(TypeError):
        store.save(
            "invalid telemetry"
        )


def test_get_all():
    store = TelemetryStore()

    first = create_telemetry(
        minute=0
    )

    second = create_telemetry(
        minute=1
    )

    store.save(first)
    store.save(second)

    records = store.get_all()

    assert len(records) == 2
    assert records[0] == first
    assert records[1] == second


def test_get_all_returns_copy():
    store = TelemetryStore()

    store.save(
        create_telemetry()
    )

    records = store.get_all()

    records.clear()

    assert store.count() == 1


def test_get_by_engine():
    store = TelemetryStore()

    store.save(
        create_telemetry(
            engine_id="ENG-001"
        )
    )

    store.save(
        create_telemetry(
            engine_id="ENG-002",
            minute=1,
        )
    )

    store.save(
        create_telemetry(
            engine_id="ENG-001",
            minute=2,
        )
    )

    records = store.get_by_engine(
        "ENG-001"
    )

    assert len(records) == 2

    assert all(
        record.engine_id == "ENG-001"
        for record in records
    )


def test_get_by_mission():
    store = TelemetryStore()

    store.save(
        create_telemetry(
            mission_id="MISSION-001"
        )
    )

    store.save(
        create_telemetry(
            mission_id="MISSION-002",
            minute=1,
        )
    )

    records = store.get_by_mission(
        "MISSION-002"
    )

    assert len(records) == 1

    assert (
        records[0].mission_id
        == "MISSION-002"
    )


def test_latest():
    store = TelemetryStore()

    first = create_telemetry(
        minute=0
    )

    second = create_telemetry(
        minute=5
    )

    store.save(first)
    store.save(second)

    result = store.latest()

    assert result == second


def test_latest_for_engine():
    store = TelemetryStore()

    engine_one = create_telemetry(
        engine_id="ENG-001",
        minute=5,
    )

    engine_two = create_telemetry(
        engine_id="ENG-002",
        minute=10,
    )

    engine_one_later = create_telemetry(
        engine_id="ENG-001",
        minute=15,
    )

    store.save(engine_one)
    store.save(engine_two)
    store.save(engine_one_later)

    result = store.latest(
        engine_id="ENG-001"
    )

    assert result == engine_one_later


def test_latest_empty_store():
    store = TelemetryStore()

    assert store.latest() is None


def test_latest_unknown_engine():
    store = TelemetryStore()

    store.save(
        create_telemetry()
    )

    assert (
        store.latest(
            engine_id="UNKNOWN"
        )
        is None
    )


def test_get_between():
    store = TelemetryStore()

    first = create_telemetry(
        minute=0
    )

    second = create_telemetry(
        minute=5
    )

    third = create_telemetry(
        minute=10
    )

    store.save(first)
    store.save(second)
    store.save(third)

    records = store.get_between(
        start_time=first.timestamp,
        end_time=second.timestamp,
    )

    assert len(records) == 2

    assert first in records
    assert second in records
    assert third not in records


def test_get_between_by_engine():
    store = TelemetryStore()

    first = create_telemetry(
        engine_id="ENG-001",
        minute=0,
    )

    second = create_telemetry(
        engine_id="ENG-002",
        minute=1,
    )

    store.save(first)
    store.save(second)

    records = store.get_between(
        start_time=first.timestamp,
        end_time=second.timestamp,
        engine_id="ENG-001",
    )

    assert len(records) == 1
    assert records[0] == first


def test_invalid_time_range():
    store = TelemetryStore()

    start = datetime(
        2026,
        8,
        30,
        12,
        0,
        tzinfo=timezone.utc,
    )

    end = datetime(
        2026,
        8,
        30,
        11,
        0,
        tzinfo=timezone.utc,
    )

    with pytest.raises(ValueError):
        store.get_between(
            start,
            end,
        )


def test_clear():
    store = TelemetryStore()

    store.save(
        create_telemetry()
    )

    store.save(
        create_telemetry(
            minute=1
        )
    )

    assert store.count() == 2

    store.clear()

    assert store.count() == 0
    assert store.get_all() == []


def test_multiple_engines():
    store = TelemetryStore()

    for index in range(5):
        store.save(
            create_telemetry(
                engine_id="ENG-001",
                minute=index,
            )
        )

    for index in range(3):
        store.save(
            create_telemetry(
                engine_id="ENG-002",
                minute=index,
            )
        )

    assert len(
        store.get_by_engine("ENG-001")
    ) == 5

    assert len(
        store.get_by_engine("ENG-002")
    ) == 3

    assert store.count() == 8