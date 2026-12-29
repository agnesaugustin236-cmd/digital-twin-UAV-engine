from dataclasses import dataclass
from typing import Optional

from digital_twin.engine.engine_model import EngineModel


@dataclass(frozen=True)
class ExpectedEngineState:
    """
    Expected healthy engine behaviour.

    These values are generated from the same EngineModel used by
    the Digital Twin simulation. This keeps the expected-behaviour
    model consistent with the virtual engine model.
    """

    expected_cht: float
    expected_egt: float
    expected_oil_pressure: float
    expected_fuel_flow: float


@dataclass(frozen=True)
class EngineDeviation:
    """
    Difference between actual telemetry and expected engine behaviour.

    Positive deviation:
        actual value is above expected.

    Negative deviation:
        actual value is below expected.
    """

    cht_deviation: float
    egt_deviation: float
    oil_pressure_deviation: float
    fuel_flow_deviation: float


class ExpectedEngineBehavior:
    """
    Calculate expected healthy engine behaviour and compare it
    against observed telemetry.

    IMPORTANT
    ---------
    EngineModel is the single source of truth for the prototype's
    healthy engine behaviour.

    This class does not create a second physics model. Instead, it
    calls EngineModel.calculate_state() and exposes the relevant
    expected values required by the Digital Twin evaluation layer.

    Humidity is accepted for compatibility with the environmental
    model and future extensions. The current EngineModel does not
    use humidity in its calculate_state() equation.
    """

    def __init__(
        self,
        engine_model: Optional[EngineModel] = None,
    ):
        self.engine_model = engine_model or EngineModel()

    # ---------------------------------------------------------
    # VALIDATION
    # ---------------------------------------------------------

    def _validate_inputs(
        self,
        rpm: float,
        throttle_position: float,
        altitude: float,
        ambient_temperature: float,
        humidity: float,
    ) -> None:
        if rpm < 0:
            raise ValueError(
                "rpm cannot be negative."
            )

        if throttle_position < 0 or throttle_position > 100:
            raise ValueError(
                "throttle_position must be between 0 and 100."
            )

        if altitude < 0:
            raise ValueError(
                "altitude cannot be negative."
            )

        if humidity < 0 or humidity > 100:
            raise ValueError(
                "humidity must be between 0 and 100."
            )

        # EngineModel performs its own temperature validation.
        if not isinstance(ambient_temperature, (int, float)):
            raise TypeError(
                "ambient_temperature must be numeric."
            )

    # ---------------------------------------------------------
    # EXPECTED STATE
    # ---------------------------------------------------------

    def calculate_expected_state(
        self,
        rpm: float,
        throttle_position: float,
        altitude: float = 0.0,
        ambient_temperature: float = 25.0,
        humidity: float = 50.0,
    ) -> ExpectedEngineState:
        """
        Calculate the expected healthy engine state.

        Parameters
        ----------
        rpm:
            Observed engine RPM.

            RPM is accepted because the public API represents
            telemetry inputs. The current EngineModel derives
            healthy RPM from throttle and environmental conditions,
            so RPM itself is not used to calculate the expected
            thermal/fuel values.

        throttle_position:
            Current throttle position, 0-100%.

        altitude:
            Operating altitude.

        ambient_temperature:
            Ambient temperature in degrees Celsius.

        humidity:
            Relative humidity percentage.

            The current EngineModel does not yet use humidity in
            its engine-state equations, but the parameter is kept
            here so the expected-behaviour interface remains
            compatible with the environmental model.

        Returns
        -------
        ExpectedEngineState
            Expected healthy CHT, EGT, oil pressure and fuel flow.
        """

        self._validate_inputs(
            rpm=rpm,
            throttle_position=throttle_position,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
            humidity=humidity,
        )

        engine_state = self.engine_model.calculate_state(
            throttle_position=throttle_position,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
        )

        return ExpectedEngineState(
            expected_cht=round(
                engine_state.cht,
                3,
            ),
            expected_egt=round(
                engine_state.egt,
                3,
            ),
            expected_oil_pressure=round(
                engine_state.oil_pressure,
                3,
            ),
            expected_fuel_flow=round(
                engine_state.fuel_flow,
                3,
            ),
        )

    # ---------------------------------------------------------
    # DEVIATION CALCULATION
    # ---------------------------------------------------------

    def calculate_deviation(
        self,
        expected_state: ExpectedEngineState,
        actual_cht: float,
        actual_egt: float,
        actual_oil_pressure: float,
        actual_fuel_flow: float,
    ) -> EngineDeviation:
        """
        Calculate actual-vs-expected deviation.
        """

        return EngineDeviation(
            cht_deviation=round(
                actual_cht - expected_state.expected_cht,
                3,
            ),
            egt_deviation=round(
                actual_egt - expected_state.expected_egt,
                3,
            ),
            oil_pressure_deviation=round(
                actual_oil_pressure
                - expected_state.expected_oil_pressure,
                3,
            ),
            fuel_flow_deviation=round(
                actual_fuel_flow
                - expected_state.expected_fuel_flow,
                3,
            ),
        )

    # ---------------------------------------------------------
    # COMPLETE EVALUATION
    # ---------------------------------------------------------

    def evaluate(
        self,
        rpm: float,
        throttle_position: float,
        altitude: float = 0.0,
        ambient_temperature: float = 25.0,
        humidity: float = 50.0,
        actual_cht: float = 0.0,
        actual_egt: float = 0.0,
        actual_oil_pressure: float = 0.0,
        actual_fuel_flow: float = 0.0,
    ):
        """
        Calculate expected state and actual-vs-expected deviation.

        Returns
        -------
        tuple
            (
                ExpectedEngineState,
                EngineDeviation
            )
        """

        expected_state = self.calculate_expected_state(
            rpm=rpm,
            throttle_position=throttle_position,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
            humidity=humidity,
        )

        deviation = self.calculate_deviation(
            expected_state=expected_state,
            actual_cht=actual_cht,
            actual_egt=actual_egt,
            actual_oil_pressure=actual_oil_pressure,
            actual_fuel_flow=actual_fuel_flow,
        )

        return expected_state, deviation