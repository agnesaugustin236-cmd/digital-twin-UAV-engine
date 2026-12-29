from dataclasses import dataclass


@dataclass(frozen=True)
class EnvironmentState:
    """
    Environmental state used by the MALE UAV Digital Twin
    simulation.

    These values are software simulation parameters for the
    prototype and are not real or classified aircraft data.
    """

    altitude: float
    ambient_temperature: float
    ambient_pressure: float
    humidity: float
    throttle_position: float
    engine_load: float


class EnvironmentModel:
    """
    Generates environmental conditions for simulated UAV
    mission phases.

    The model provides:

    - altitude
    - ambient temperature
    - ambient pressure
    - humidity
    - throttle position
    - engine load
    """

    MIN_ALTITUDE = 0.0
    MAX_ALTITUDE = 10000.0

    MIN_TEMPERATURE = -50.0
    MAX_TEMPERATURE = 60.0

    MIN_HUMIDITY = 0.0
    MAX_HUMIDITY = 100.0

    MIN_THROTTLE = 0.0
    MAX_THROTTLE = 100.0

    def __init__(
        self,
        reference_pressure: float = 1013.25,
    ):
        """
        Parameters
        ----------
        reference_pressure:
            Sea-level atmospheric pressure in hPa.
        """

        if reference_pressure <= 0:
            raise ValueError(
                "reference_pressure must be greater than zero."
            )

        self.reference_pressure = reference_pressure

    # =========================================================
    # VALIDATION
    # =========================================================

    def _validate_altitude(
        self,
        altitude: float,
    ) -> None:

        if not (
            self.MIN_ALTITUDE
            <= altitude
            <= self.MAX_ALTITUDE
        ):
            raise ValueError(
                "Altitude must be between "
                f"{self.MIN_ALTITUDE} and "
                f"{self.MAX_ALTITUDE} meters."
            )

    def _validate_temperature(
        self,
        temperature: float,
    ) -> None:

        if not (
            self.MIN_TEMPERATURE
            <= temperature
            <= self.MAX_TEMPERATURE
        ):
            raise ValueError(
                "Ambient temperature must be between "
                f"{self.MIN_TEMPERATURE} and "
                f"{self.MAX_TEMPERATURE} degrees Celsius."
            )

    def _validate_humidity(
        self,
        humidity: float,
    ) -> None:

        if not (
            self.MIN_HUMIDITY
            <= humidity
            <= self.MAX_HUMIDITY
        ):
            raise ValueError(
                "Humidity must be between 0 and 100 percent."
            )

    def _validate_throttle(
        self,
        throttle_position: float,
    ) -> None:

        if not (
            self.MIN_THROTTLE
            <= throttle_position
            <= self.MAX_THROTTLE
        ):
            raise ValueError(
                "Throttle position must be between "
                "0 and 100 percent."
            )

    # =========================================================
    # AMBIENT PRESSURE
    # =========================================================

    def calculate_pressure(
        self,
        altitude: float,
    ) -> float:
        """
        Calculate simplified atmospheric pressure from altitude.

        The result is expressed in hPa.

        This is a prototype environmental relationship and is
        not intended for certified aviation calculations.
        """

        self._validate_altitude(
            altitude
        )

        pressure = (
            self.reference_pressure
            * (
                1.0
                - 2.25577e-5 * altitude
            )
            ** 5.25588
        )

        return max(
            250.0,
            pressure,
        )

    # =========================================================
    # ENGINE LOAD
    # =========================================================

    def calculate_engine_load(
        self,
        throttle_position: float,
    ) -> float:
        """
        Convert throttle position into simulated engine load.

        For the prototype model, engine load follows throttle
        position directly.
        """

        self._validate_throttle(
            throttle_position
        )

        return round(
            throttle_position,
            2,
        )

    # =========================================================
    # COMPLETE ENVIRONMENT
    # =========================================================

    def calculate(
        self,
        altitude: float,
        ambient_temperature: float,
        humidity: float,
        throttle_position: float,
    ) -> EnvironmentState:
        """
        Generate the complete environmental state.
        """

        self._validate_altitude(
            altitude
        )

        self._validate_temperature(
            ambient_temperature
        )

        self._validate_humidity(
            humidity
        )

        self._validate_throttle(
            throttle_position
        )

        ambient_pressure = (
            self.calculate_pressure(
                altitude
            )
        )

        engine_load = (
            self.calculate_engine_load(
                throttle_position
            )
        )

        return EnvironmentState(
            altitude=round(
                altitude,
                2,
            ),
            ambient_temperature=round(
                ambient_temperature,
                2,
            ),
            ambient_pressure=round(
                ambient_pressure,
                2,
            ),
            humidity=round(
                humidity,
                2,
            ),
            throttle_position=round(
                throttle_position,
                2,
            ),
            engine_load=round(
                engine_load,
                2,
            ),
        )