from database.schemas.telemetry_schema import EngineTelemetry
from simulation.faults.fault_injector import FaultInjector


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


def test_fault_injector_creation():
    injector = FaultInjector(seed=42)

    assert injector is not None


def test_supported_faults():
    injector = FaultInjector()

    assert "normal" in injector.SUPPORTED_FAULTS
    assert "misfire" in injector.SUPPORTED_FAULTS
    assert "injector_abnormality" in injector.SUPPORTED_FAULTS
    assert "coding_degradation" in injector.SUPPORTED_FAULTS
    assert "lubrication_issue" in injector.SUPPORTED_FAULTS
    assert "sensor_drift" in injector.SUPPORTED_FAULTS
    assert "sensor_failure" in injector.SUPPORTED_FAULTS
    assert "combustion_instability" in injector.SUPPORTED_FAULTS
    assert "overheating" in injector.SUPPORTED_FAULTS
    assert "abnormal_vibration" in injector.SUPPORTED_FAULTS


def test_misfire_injection():
    injector = FaultInjector(seed=42)
    telemetry = create_sample_telemetry()

    result = injector.inject(
        telemetry,
        "misfire",
        severity=1.0,
    )

    assert result.fault_label == "misfire"
    assert result.operating_condition == "misfire"
    assert result.rpm < telemetry.rpm
    assert result.vibration > telemetry.vibration


def test_injector_abnormality():
    injector = FaultInjector(seed=42)
    telemetry = create_sample_telemetry()

    result = injector.inject(
        telemetry,
        "injector_abnormality",
        severity=1.0,
    )

    assert result.fault_label == "injector_abnormality"
    assert result.fuel_flow > telemetry.fuel_flow
    assert result.egt > telemetry.egt
    assert result.injection_timing > telemetry.injection_timing


def test_lubrication_issue():
    injector = FaultInjector(seed=42)
    telemetry = create_sample_telemetry()

    result = injector.inject(
        telemetry,
        "lubrication_issue",
        severity=1.0,
    )

    assert result.fault_label == "lubrication_issue"
    assert result.oil_pressure < telemetry.oil_pressure
    assert result.oil_temperature > telemetry.oil_temperature


def test_overheating():
    injector = FaultInjector(seed=42)
    telemetry = create_sample_telemetry()

    result = injector.inject(
        telemetry,
        "overheating",
        severity=1.0,
    )

    assert result.fault_label == "overheating"
    assert result.cht > telemetry.cht
    assert result.egt > telemetry.egt
    assert result.oil_temperature > telemetry.oil_temperature


def test_abnormal_vibration():
    injector = FaultInjector(seed=42)
    telemetry = create_sample_telemetry()

    result = injector.inject(
        telemetry,
        "abnormal_vibration",
        severity=1.0,
    )

    assert result.fault_label == "abnormal_vibration"
    assert result.vibration > telemetry.vibration


def test_sensor_drift():
    injector = FaultInjector(seed=42)
    telemetry = create_sample_telemetry()

    result = injector.inject(
        telemetry,
        "sensor_drift",
        severity=1.0,
    )

    assert result.fault_label == "sensor_drift"
    assert result.cht > telemetry.cht
    assert result.egt > telemetry.egt


def test_sensor_failure():
    injector = FaultInjector(seed=42)
    telemetry = create_sample_telemetry()

    result = injector.inject(
        telemetry,
        "sensor_failure",
        severity=1.0,
    )

    assert result.fault_label == "sensor_failure"
    assert result.cht < telemetry.cht
    assert result.egt < telemetry.egt


def test_progressive_fault():
    injector = FaultInjector(seed=42)
    telemetry = create_sample_telemetry()

    low_progress = injector.inject_progressive_fault(
        telemetry,
        "overheating",
        severity=1.0,
        fault_progress=0.2,
    )

    high_progress = injector.inject_progressive_fault(
        telemetry,
        "overheating",
        severity=1.0,
        fault_progress=1.0,
    )

    assert high_progress.cht > low_progress.cht
    assert high_progress.egt > low_progress.egt
    assert (
        high_progress.oil_temperature
        > low_progress.oil_temperature
    )


def test_invalid_fault():
    injector = FaultInjector()
    telemetry = create_sample_telemetry()

    try:
        injector.inject(
            telemetry,
            "unknown_fault",
        )
        assert False
    except ValueError:
        assert True


def test_invalid_severity():
    injector = FaultInjector()
    telemetry = create_sample_telemetry()

    try:
        injector.inject(
            telemetry,
            "misfire",
            severity=1.5,
        )
        assert False
    except ValueError:
        assert True


def test_normal_condition():
    injector = FaultInjector()
    telemetry = create_sample_telemetry()

    result = injector.inject(
        telemetry,
        "normal",
    )

    assert result.fault_label is None
    assert result.operating_condition == "normal"
    assert result.rpm == telemetry.rpm
    assert result.cht == telemetry.cht
    assert result.egt == telemetry.egt