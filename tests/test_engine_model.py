from digital_twin.engine.engine_model import EngineModel
from digital_twin.engine.engine_spec import EngineSpecification


def test_engine_model_creation():
    model = EngineModel()

    assert isinstance(model.specification, EngineSpecification)


def test_engine_state_generation():
    model = EngineModel()

    state = model.calculate_state(
        throttle_position=50.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    assert state.rpm > 0
    assert state.cht > 0
    assert state.egt > 0
    assert state.oil_pressure > 0
    assert state.oil_temperature > 0
    assert state.fuel_flow > 0
    assert state.vibration >= 0
    assert state.battery_voltage > 0
    assert state.alternator_voltage > 0
    assert state.alternator_current > 0
    assert state.injection_timing > 0
    assert 0 <= state.engine_load <= 100
    assert 0 <= state.efficiency <= 1


def test_rpm_increases_with_throttle():
    model = EngineModel()

    low_throttle = model.calculate_state(
        throttle_position=20.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    high_throttle = model.calculate_state(
        throttle_position=80.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    assert high_throttle.rpm > low_throttle.rpm


def test_fuel_flow_increases_with_throttle():
    model = EngineModel()

    low_throttle = model.calculate_state(
        throttle_position=20.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    high_throttle = model.calculate_state(
        throttle_position=80.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    assert high_throttle.fuel_flow > low_throttle.fuel_flow


def test_temperature_increases_with_throttle():
    model = EngineModel()

    low_throttle = model.calculate_state(
        throttle_position=20.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    high_throttle = model.calculate_state(
        throttle_position=80.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    assert high_throttle.cht > low_throttle.cht
    assert high_throttle.egt > low_throttle.egt


def test_altitude_changes_engine_state():
    model = EngineModel()

    sea_level = model.calculate_state(
        throttle_position=70.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    high_altitude = model.calculate_state(
        throttle_position=70.0,
        altitude=8000.0,
        ambient_temperature=25.0,
    )

    assert high_altitude.rpm < sea_level.rpm
    assert high_altitude.engine_load < sea_level.engine_load


def test_hot_weather_changes_engine_state():
    model = EngineModel()

    normal_weather = model.calculate_state(
        throttle_position=70.0,
        altitude=0.0,
        ambient_temperature=25.0,
    )

    hot_weather = model.calculate_state(
        throttle_position=70.0,
        altitude=0.0,
        ambient_temperature=45.0,
    )

    assert hot_weather.cht > normal_weather.cht
    assert hot_weather.egt > normal_weather.egt
    assert hot_weather.oil_temperature > normal_weather.oil_temperature


def test_invalid_throttle_is_rejected():
    model = EngineModel()

    try:
        model.calculate_state(
            throttle_position=120.0,
            altitude=0.0,
            ambient_temperature=25.0,
        )
        assert False
    except ValueError:
        assert True


def test_invalid_altitude_is_rejected():
    model = EngineModel()

    try:
        model.calculate_state(
            throttle_position=50.0,
            altitude=-100.0,
            ambient_temperature=25.0,
        )
        assert False
    except ValueError:
        assert True