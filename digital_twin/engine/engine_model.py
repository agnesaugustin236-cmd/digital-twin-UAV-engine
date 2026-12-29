from dataclasses import dataclass
from math import exp

from digital_twin.engine.engine_spec import EngineSpecification


@dataclass
class EngineState:
    """
    Represents the calculated state of the virtual aero-piston engine.
    """

    rpm: float
    cht: float
    egt: float
    oil_pressure: float
    oil_temperature: float
    fuel_flow: float
    vibration: float
    battery_voltage: float
    alternator_voltage: float
    alternator_current: float
    injection_timing: float
    engine_load: float
    efficiency: float


class EngineModel:
    """
    Physics-inspired software model of the prototype aero-piston engine.

    The model converts operating conditions such as throttle,
    altitude and ambient temperature into engine telemetry.

    IMPORTANT:
    This is a configurable prototype model. It does not represent
    official MALE-UAV engine specifications or classified engine data.
    """

    def __init__(self, specification: EngineSpecification | None = None):
        self.specification = specification or EngineSpecification()

    def _validate_inputs(
        self,
        throttle_position: float,
        altitude: float,
        ambient_temperature: float,
    ) -> None:
        """
        Validate operating inputs before calculating engine behaviour.
        """

        if not (
            self.specification.throttle_min
            <= throttle_position
            <= self.specification.throttle_max
        ):
            raise ValueError(
                "Throttle position must be between "
                f"{self.specification.throttle_min} and "
                f"{self.specification.throttle_max}."
            )

        if altitude < 0:
            raise ValueError("Altitude cannot be negative.")

        if altitude > self.specification.maximum_simulation_altitude:
            raise ValueError(
                "Altitude exceeds the configured simulation limit."
            )

    def calculate_state(
        self,
        throttle_position: float,
        altitude: float = 0.0,
        ambient_temperature: float = 25.0,
    ) -> EngineState:
        """
        Calculate the virtual engine state.

        Parameters
        ----------
        throttle_position:
            Throttle position from 0 to 100 percent.

        altitude:
            Operating altitude used by the prototype environmental model.

        ambient_temperature:
            Ambient temperature in degrees Celsius.

        Returns
        -------
        EngineState
            Calculated virtual engine state.
        """

        self._validate_inputs(
            throttle_position,
            altitude,
            ambient_temperature,
        )

        throttle_fraction = throttle_position / 100.0

        # ---------------------------------------------------------
        # 1. Altitude effect
        # ---------------------------------------------------------
        #
        # This simplified relationship represents decreasing
        # engine performance as altitude increases.
        #
        altitude_ratio = altitude / self.specification.maximum_simulation_altitude

        altitude_factor = max(
            0.75,
            1.0 - (0.20 * altitude_ratio),
        )

        # ---------------------------------------------------------
        # 2. Ambient temperature effect
        # ---------------------------------------------------------
        #
        # Higher ambient temperature produces a small reduction
        # in the modeled operating efficiency.
        #

        reference_temperature = 25.0

        temperature_difference = (
            ambient_temperature - reference_temperature
        )

        temperature_factor = max(
            0.85,
            1.0 - (0.002 * max(temperature_difference, 0.0)),
        )

        # ---------------------------------------------------------
        # 3. Engine RPM
        # ---------------------------------------------------------

        rpm_range = (
            self.specification.normal_rpm_max
            - self.specification.idle_rpm
        )

        rpm = (
            self.specification.idle_rpm
            + (rpm_range * throttle_fraction * altitude_factor)
        )

        rpm = min(
            rpm,
            self.specification.maximum_rpm,
        )

        # ---------------------------------------------------------
        # 4. Engine load
        # ---------------------------------------------------------

        engine_load = min(
            100.0,
            max(
                0.0,
                throttle_position * altitude_factor,
            ),
        )

        # ---------------------------------------------------------
        # 5. Fuel flow
        # ---------------------------------------------------------

        fuel_range = (
            self.specification.fuel_flow_normal_max
            - self.specification.fuel_flow_normal_min
        )

        fuel_flow = (
            self.specification.fuel_flow_normal_min
            + (fuel_range * throttle_fraction)
        )

        # Higher altitude slightly increases the modeled
        # fuel-flow requirement for the same throttle setting.
        fuel_flow *= 1.0 + (0.05 * altitude_ratio)

        # Hot weather adds a small modeled fuel penalty.
        fuel_flow *= 1.0 + (
            0.02 * max(ambient_temperature - 35.0, 0.0) / 10.0
        )

        # ---------------------------------------------------------
        # 6. Exhaust Gas Temperature (EGT)
        # ---------------------------------------------------------

        egt_range = (
            self.specification.egt_normal_max
            - self.specification.egt_normal_min
        )

        egt = (
            self.specification.egt_normal_min
            + (egt_range * throttle_fraction)
        )

        # Environmental effects
        egt += max(ambient_temperature - 25.0, 0.0) * 0.8
        egt += altitude_ratio * 25.0

        # ---------------------------------------------------------
        # 7. Cylinder Head Temperature (CHT)
        # ---------------------------------------------------------

        cht_range = (
            self.specification.cht_normal_max
            - self.specification.cht_normal_min
        )

        # CHT reacts more slowly than EGT, represented here by
        # a nonlinear throttle relationship.
        thermal_load = throttle_fraction ** 1.25

        cht = (
            self.specification.cht_normal_min
            + (cht_range * thermal_load)
        )

        cht += max(ambient_temperature - 25.0, 0.0) * 0.6
        cht += altitude_ratio * 15.0

        # ---------------------------------------------------------
        # 8. Oil temperature
        # ---------------------------------------------------------

        oil_temperature_range = (
            self.specification.oil_temperature_normal_max
            - self.specification.oil_temperature_normal_min
        )

        oil_temperature = (
            self.specification.oil_temperature_normal_min
            + (oil_temperature_range * (throttle_fraction ** 1.1))
        )

        oil_temperature += max(
            ambient_temperature - 25.0,
            0.0,
        ) * 0.5

        # ---------------------------------------------------------
        # 9. Oil pressure
        # ---------------------------------------------------------

        oil_pressure_range = (
            self.specification.oil_pressure_normal_max
            - self.specification.oil_pressure_normal_min
        )

        oil_pressure = (
            self.specification.oil_pressure_normal_min
            + (
                oil_pressure_range
                * min(throttle_fraction + 0.1, 1.0)
            )
        )

        # Very high temperature slightly reduces modeled
        # oil pressure.
        oil_pressure -= max(
            oil_temperature - 110.0,
            0.0,
        ) * 0.15

        oil_pressure = max(
            0.0,
            oil_pressure,
        )

        # ---------------------------------------------------------
        # 10. Vibration
        # ---------------------------------------------------------

        # Base vibration increases with engine load.
        vibration = (
            0.15
            + (0.45 * throttle_fraction)
            + (0.15 * throttle_fraction ** 2)
        )

        # Slight altitude contribution.
        vibration += altitude_ratio * 0.10

        # ---------------------------------------------------------
        # 11. Battery voltage
        # ---------------------------------------------------------

        battery_voltage = (
            self.specification.battery_voltage_normal_min
            + (
                self.specification.battery_voltage_normal_max
                - self.specification.battery_voltage_normal_min
            )
            * 0.6
        )

        # ---------------------------------------------------------
        # 12. Alternator voltage
        # ---------------------------------------------------------

        alternator_voltage = (
            self.specification.alternator_voltage_normal_min
            + (
                self.specification.alternator_voltage_normal_max
                - self.specification.alternator_voltage_normal_min
            )
            * min(0.3 + (throttle_fraction * 0.7), 1.0)
        )

        # ---------------------------------------------------------
        # 13. Alternator current
        # ---------------------------------------------------------

        alternator_current = (
            self.specification.alternator_current_normal_min
            + (
                self.specification.alternator_current_normal_max
                - self.specification.alternator_current_normal_min
            )
            * throttle_fraction
        )

        # ---------------------------------------------------------
        # 14. Injection timing
        # ---------------------------------------------------------

        injection_timing = (
            self.specification.injection_timing_normal_min
            + (
                self.specification.injection_timing_normal_max
                - self.specification.injection_timing_normal_min
            )
            * throttle_fraction
        )

        # ---------------------------------------------------------
        # 15. Engine efficiency
        # ---------------------------------------------------------

        # Prototype efficiency model.
        #
        # Efficiency is lower at idle, improves during normal
        # operation, and decreases slightly at extreme conditions.

        efficiency = (
            0.55
            + (
                0.30
                * exp(-((throttle_fraction - 0.65) ** 2) / 0.08)
            )
        )

        efficiency *= altitude_factor
        efficiency *= temperature_factor

        efficiency = min(
            1.0,
            max(0.0, efficiency),
        )

        return EngineState(
            rpm=round(rpm, 3),
            cht=round(cht, 3),
            egt=round(egt, 3),
            oil_pressure=round(oil_pressure, 3),
            oil_temperature=round(oil_temperature, 3),
            fuel_flow=round(fuel_flow, 3),
            vibration=round(vibration, 3),
            battery_voltage=round(battery_voltage, 3),
            alternator_voltage=round(alternator_voltage, 3),
            alternator_current=round(alternator_current, 3),
            injection_timing=round(injection_timing, 3),
            engine_load=round(engine_load, 3),
            efficiency=round(efficiency, 5),
        )