from datetime import datetime, timedelta, timezone
from typing import Iterator, Optional, Sequence

import numpy as np

from database.schemas.telemetry_schema import EngineTelemetry
from digital_twin.engine.engine_model import EngineModel
from simulation.environment.environment_model import EnvironmentModel


class TelemetryGenerator:
    """
    Generates simulated engine telemetry from the virtual
    aero-piston engine model and environmental model.

    The generator is designed for:
    - simulation
    - Digital Twin development
    - AI/ML dataset generation
    - mission replay testing
    - dashboard testing

    It does not represent real or classified engine telemetry.
    """

    def __init__(
        self,
        engine_model: Optional[EngineModel] = None,
        environment_model: Optional[EnvironmentModel] = None,
        seed: Optional[int] = 42,
    ):
        self.engine_model = engine_model or EngineModel()

        self.environment_model = (
            environment_model or EnvironmentModel()
        )

        self.random_generator = np.random.default_rng(seed)

    def _add_noise(
        self,
        value: float,
        standard_deviation: float,
    ) -> float:
        """
        Add controlled Gaussian sensor noise.
        """

        noise = self.random_generator.normal(
            loc=0.0,
            scale=standard_deviation,
        )

        return float(value + noise)

    def _generate_throttle_profile(
        self,
        sample_index: int,
        total_samples: int,
    ) -> float:
        """
        Generate a smooth throttle profile for a normal mission.

        The profile:
        - starts at low throttle
        - increases during the mission
        - reaches cruise operation
        - varies gradually
        """

        if total_samples <= 1:
            return 50.0

        progress = sample_index / (total_samples - 1)

        if progress < 0.10:
            throttle = 25.0 + (
                progress / 0.10
            ) * 25.0

        elif progress < 0.30:
            throttle = 50.0 + (
                (progress - 0.10) / 0.20
            ) * 15.0

        elif progress < 0.80:
            throttle = 65.0

        else:
            throttle = 65.0 - (
                (progress - 0.80) / 0.20
            ) * 40.0

        return float(
            np.clip(
                throttle,
                0.0,
                100.0,
            )
        )

    def _generate_humidity(
        self,
        sample_index: int,
        total_samples: int,
    ) -> float:
        """
        Generate a smooth simulated relative humidity profile.

        This is a prototype simulation value.
        """

        if total_samples <= 1:
            return 50.0

        progress = sample_index / (total_samples - 1)

        humidity = (
            55.0
            - 10.0 * progress
            + 5.0 * np.sin(progress * np.pi)
        )

        return float(
            np.clip(
                humidity,
                0.0,
                100.0,
            )
        )

    def _validate_inputs(
        self,
        duration_seconds: int,
        sample_interval_seconds: float,
        altitude: float,
        ambient_temperature: float,
        humidity: Optional[float],
        throttle_position: Optional[float],
    ) -> None:
        """
        Validate telemetry generation inputs.
        """

        if duration_seconds <= 0:
            raise ValueError(
                "duration_seconds must be greater than zero."
            )

        if sample_interval_seconds <= 0:
            raise ValueError(
                "sample_interval_seconds must be greater than zero."
            )

        if altitude < 0:
            raise ValueError(
                "Altitude cannot be negative."
            )

        if altitude > self.environment_model.MAX_ALTITUDE:
            raise ValueError(
                "Altitude cannot exceed "
                f"{self.environment_model.MAX_ALTITUDE} meters."
            )

        if not (
            self.environment_model.MIN_TEMPERATURE
            <= ambient_temperature
            <= self.environment_model.MAX_TEMPERATURE
        ):
            raise ValueError(
                "Ambient temperature must be between "
                f"{self.environment_model.MIN_TEMPERATURE} and "
                f"{self.environment_model.MAX_TEMPERATURE} "
                "degrees Celsius."
            )

        if humidity is not None:
            if not (
                self.environment_model.MIN_HUMIDITY
                <= humidity
                <= self.environment_model.MAX_HUMIDITY
            ):
                raise ValueError(
                    "Humidity must be between "
                    f"{self.environment_model.MIN_HUMIDITY} and "
                    f"{self.environment_model.MAX_HUMIDITY}."
                )

        if throttle_position is not None:
            if not (
                self.environment_model.MIN_THROTTLE
                <= throttle_position
                <= self.environment_model.MAX_THROTTLE
            ):
                raise ValueError(
                    "Throttle position must be between "
                    f"{self.environment_model.MIN_THROTTLE} and "
                    f"{self.environment_model.MAX_THROTTLE}."
                )

    def generate(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        sample_interval_seconds: float = 1.0,
        altitude: float = 0.0,
        ambient_temperature: float = 25.0,
        humidity: Optional[float] = None,
        throttle_position: Optional[float] = None,
        mission_phase: str = "normal",
        operating_condition: str = "normal",
        throttle_profile: Optional[Sequence[float]] = None,
        start_time: Optional[datetime] = None,
    ) -> Iterator[EngineTelemetry]:
        """
        Generate a sequence of EngineTelemetry records.

        Existing callers can continue using the original arguments.

        Optional mission controls allow the mission simulator to provide:
        - fixed humidity
        - fixed throttle
        - mission phase
        - operating condition
        - custom throttle profile
        - continuous mission timestamps
        """

        self._validate_inputs(
            duration_seconds=duration_seconds,
            sample_interval_seconds=sample_interval_seconds,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
            humidity=humidity,
            throttle_position=throttle_position,
        )

        if throttle_profile is not None:
            if len(throttle_profile) == 0:
                raise ValueError(
                    "throttle_profile cannot be empty."
                )

            for value in throttle_profile:
                if not (
                    self.environment_model.MIN_THROTTLE
                    <= float(value)
                    <= self.environment_model.MAX_THROTTLE
                ):
                    raise ValueError(
                        "Every throttle_profile value must be between "
                        f"{self.environment_model.MIN_THROTTLE} and "
                        f"{self.environment_model.MAX_THROTTLE}."
                    )

        total_samples = max(
            1,
            int(duration_seconds / sample_interval_seconds),
        )

        simulation_start_time = (
            start_time
            if start_time is not None
            else datetime.now(timezone.utc)
        )

        for sample_index in range(total_samples):

            # ------------------------------------------------
            # Throttle
            # ------------------------------------------------

            if throttle_profile is not None:
                current_throttle = float(
                    throttle_profile[
                        sample_index % len(throttle_profile)
                    ]
                )

            elif throttle_position is not None:
                current_throttle = float(
                    throttle_position
                )

            else:
                current_throttle = (
                    self._generate_throttle_profile(
                        sample_index=sample_index,
                        total_samples=total_samples,
                    )
                )

            # ------------------------------------------------
            # Humidity
            # ------------------------------------------------

            if humidity is not None:
                current_humidity = float(humidity)

            else:
                current_humidity = self._generate_humidity(
                    sample_index=sample_index,
                    total_samples=total_samples,
                )

            # ------------------------------------------------
            # Environmental state
            # ------------------------------------------------

            environment = self.environment_model.calculate(
                altitude=altitude,
                ambient_temperature=ambient_temperature,
                humidity=current_humidity,
                throttle_position=current_throttle,
            )

            # ------------------------------------------------
            # Engine state
            # ------------------------------------------------

            state = self.engine_model.calculate_state(
                throttle_position=(
                    environment.throttle_position
                ),
                altitude=environment.altitude,
                ambient_temperature=(
                    environment.ambient_temperature
                ),
            )

            # ------------------------------------------------
            # Timestamp
            # ------------------------------------------------

            timestamp = (
                simulation_start_time
                + timedelta(
                    seconds=(
                        sample_index
                        * sample_interval_seconds
                    )
                )
            )

            # ------------------------------------------------
            # Telemetry
            # ------------------------------------------------

            telemetry = EngineTelemetry(
                engine_id=engine_id,
                mission_id=mission_id,
                timestamp=timestamp,

                rpm=self._add_noise(
                    state.rpm,
                    8.0,
                ),

                cht=self._add_noise(
                    state.cht,
                    1.5,
                ),

                egt=self._add_noise(
                    state.egt,
                    3.0,
                ),

                oil_pressure=max(
                    0.0,
                    self._add_noise(
                        state.oil_pressure,
                        0.8,
                    ),
                ),

                oil_temperature=self._add_noise(
                    state.oil_temperature,
                    1.0,
                ),

                fuel_flow=max(
                    0.0,
                    self._add_noise(
                        state.fuel_flow,
                        0.15,
                    ),
                ),

                vibration=max(
                    0.0,
                    self._add_noise(
                        state.vibration,
                        0.03,
                    ),
                ),

                battery_voltage=max(
                    0.0,
                    self._add_noise(
                        state.battery_voltage,
                        0.05,
                    ),
                ),

                alternator_voltage=max(
                    0.0,
                    self._add_noise(
                        state.alternator_voltage,
                        0.05,
                    ),
                ),

                alternator_current=max(
                    0.0,
                    self._add_noise(
                        state.alternator_current,
                        0.10,
                    ),
                ),

                injection_timing=self._add_noise(
                    state.injection_timing,
                    0.10,
                ),

                # ------------------------------------------------
                # Environment
                # ------------------------------------------------

                ambient_temperature=self._add_noise(
                    environment.ambient_temperature,
                    0.20,
                ),

                ambient_pressure=self._add_noise(
                    environment.ambient_pressure,
                    0.50,
                ),

                humidity=float(
                    np.clip(
                        self._add_noise(
                            environment.humidity,
                            0.50,
                        ),
                        0.0,
                        100.0,
                    )
                ),

                altitude=max(
                    0.0,
                    self._add_noise(
                        environment.altitude,
                        1.0,
                    ),
                ),

                throttle_position=float(
                    np.clip(
                        self._add_noise(
                            environment.throttle_position,
                            0.5,
                        ),
                        0.0,
                        100.0,
                    )
                ),

                engine_load=float(
                    np.clip(
                        self._add_noise(
                            environment.engine_load,
                            0.5,
                        ),
                        0.0,
                        100.0,
                    )
                ),

                # ------------------------------------------------
                # Mission context
                # ------------------------------------------------

                mission_phase=mission_phase,

                operating_condition=operating_condition,

                fault_label=None,
            )

            yield telemetry

    def generate_list(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        sample_interval_seconds: float = 1.0,
        altitude: float = 0.0,
        ambient_temperature: float = 25.0,
        humidity: Optional[float] = None,
        throttle_position: Optional[float] = None,
        mission_phase: str = "normal",
        operating_condition: str = "normal",
        throttle_profile: Optional[Sequence[float]] = None,
        start_time: Optional[datetime] = None,
    ) -> list[EngineTelemetry]:
        """
        Generate telemetry and return it as a list.
        """

        return list(
            self.generate(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                sample_interval_seconds=sample_interval_seconds,
                altitude=altitude,
                ambient_temperature=ambient_temperature,
                humidity=humidity,
                throttle_position=throttle_position,
                mission_phase=mission_phase,
                operating_condition=operating_condition,
                throttle_profile=throttle_profile,
                start_time=start_time,
            )
        )