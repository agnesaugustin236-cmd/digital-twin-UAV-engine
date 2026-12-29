from datetime import datetime, timezone

from database.schemas.telemetry_schema import EngineTelemetry


def test_engine_telemetry_schema():
    telemetry = EngineTelemetry(
        engine_id="ENG-001",
        mission_id="MISSION-001",
        timestamp=datetime.now(timezone.utc),
        rpm=4500,
        cht=165,
        egt=680,
        oil_pressure=45,
        oil_temperature=90,
        fuel_flow=18,
        vibration=0.45,
        battery_voltage=24,
        alternator_voltage=28,
        alternator_current=12,
        injection_timing=18,
        ambient_temperature=30,
        altitude=5000,
        throttle_position=65,
        operating_condition="NORMAL",
    )

    assert telemetry.engine_id == "ENG-001"
    assert telemetry.mission_id == "MISSION-001"
    assert telemetry.rpm == 4500
    assert telemetry.cht == 165
    assert telemetry.egt == 680