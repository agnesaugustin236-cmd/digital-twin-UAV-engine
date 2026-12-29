from database.schemas.telemetry_schema import EngineTelemetry
from digital_twin.twin_core.digital_twin_core import (
    DigitalTwinCore,
    DigitalTwinState,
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


def test_digital_twin_creation():
    twin = DigitalTwinCore()

    assert twin is not None
    assert twin.current_state is None
    assert twin.get_history_count() == 0
    assert twin.total_updates == 0


def test_digital_twin_update():
    twin = DigitalTwinCore()

    telemetry = create_sample_telemetry()

    state = twin.update(
        telemetry
    )

    assert isinstance(
        state,
        DigitalTwinState,
    )

    assert state.engine_id == "ENG-001"
    assert state.mission_id == "MISSION-001"

    assert state.rpm == telemetry.rpm
    assert state.cht == telemetry.cht
    assert state.egt == telemetry.egt

    assert state.synchronization_status == "synchronized"


def test_current_state():
    twin = DigitalTwinCore()

    telemetry = create_sample_telemetry()

    twin.update(
        telemetry
    )

    state = twin.get_current_state()

    assert state is not None
    assert state.engine_id == "ENG-001"


def test_history_storage():
    twin = DigitalTwinCore()

    telemetry = create_sample_telemetry()

    twin.update(telemetry)
    twin.update(telemetry)

    assert twin.get_history_count() == 2

    history = twin.get_history()

    assert len(history) == 2
    assert history[0].engine_id == "ENG-001"


def test_health_index_normal_engine():
    twin = DigitalTwinCore()

    telemetry = create_sample_telemetry()

    state = twin.update(
        telemetry
    )

    assert 0 <= state.health_index <= 100

    assert state.health_index == 100


def test_health_index_overheating():
    twin = DigitalTwinCore()

    telemetry = create_sample_telemetry()

    overheating = telemetry.model_copy(
        update={
            "cht": 205,
            "egt": 820,
            "oil_temperature": 125,
        }
    )

    state = twin.update(
        overheating
    )

    assert state.health_index < 100


def test_health_index_critical_condition():
    twin = DigitalTwinCore()

    telemetry = create_sample_telemetry()

    critical = telemetry.model_copy(
        update={
            "cht": 220,
            "egt": 900,
            "oil_pressure": 10,
            "oil_temperature": 140,
            "vibration": 2.0,
        }
    )

    state = twin.update(
        critical
    )

    assert state.health_index < 50


def test_history_limit():
    twin = DigitalTwinCore(
        history_limit=3
    )

    telemetry = create_sample_telemetry()

    for _ in range(5):
        twin.update(
            telemetry
        )

    assert twin.get_history_count() == 3
    assert twin.total_updates == 5


def test_reset():
    twin = DigitalTwinCore()

    telemetry = create_sample_telemetry()

    twin.update(
        telemetry
    )

    assert twin.get_current_state() is not None
    assert twin.get_history_count() == 1
    assert twin.total_updates == 1

    twin.reset()

    assert twin.get_current_state() is None
    assert twin.get_history_count() == 0
    assert twin.total_updates == 0


def test_invalid_history_limit():
    try:
        DigitalTwinCore(
            history_limit=0
        )
        assert False
    except ValueError:
        assert True


def test_invalid_telemetry():
    twin = DigitalTwinCore()

    try:
        twin.update(
            "invalid telemetry"
        )
        assert False
    except TypeError:
        assert True