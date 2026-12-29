from digital_twin.engine.engine_spec import EngineSpecification


def test_engine_specification():
    specification = EngineSpecification()

    assert specification.engine_type == "Aero-Piston Prototype Engine"

    assert specification.idle_rpm > 0
    assert specification.normal_rpm_min < specification.normal_rpm_max
    assert specification.maximum_rpm > specification.normal_rpm_max

    assert specification.cht_normal_min < specification.cht_normal_max
    assert specification.egt_normal_min < specification.egt_normal_max

    assert (
        specification.oil_pressure_normal_min
        < specification.oil_pressure_normal_max
    )

    assert (
        specification.oil_temperature_normal_min
        < specification.oil_temperature_normal_max
    )

    assert specification.vibration_normal_max > 0

    assert specification.throttle_min == 0.0
    assert specification.throttle_max == 100.0


def test_supported_conditions():
    specification = EngineSpecification()

    assert specification.is_supported_condition("normal")
    assert specification.is_supported_condition("misfire")
    assert specification.is_supported_condition("injector_abnormality")
    assert specification.is_supported_condition("overheating")
    assert specification.is_supported_condition("abnormal_vibration")

    assert not specification.is_supported_condition("unknown_condition")


def test_parameter_ranges():
    specification = EngineSpecification()

    ranges = specification.get_parameter_ranges()

    assert "rpm" in ranges
    assert "cht" in ranges
    assert "egt" in ranges
    assert "oil_pressure" in ranges
    assert "oil_temperature" in ranges
    assert "fuel_flow" in ranges
    assert "vibration" in ranges
    assert "battery_voltage" in ranges
    assert "alternator_voltage" in ranges
    assert "injection_timing" in ranges