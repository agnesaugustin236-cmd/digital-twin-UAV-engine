from datetime import datetime, timedelta, timezone
from typing import Iterator, Optional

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

        # Gradual variation during the simulated mission.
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

    def generate(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        sample_interval_seconds: float = 1.0,
        altitude: float = 0.0,
        ambient_temperature: float = 25.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Generate a sequence of EngineTelemetry records.

        Parameters
        ----------
        engine_id:
            Unique engine identifier.

        mission_id:
            Mission identifier.

        duration_seconds:
            Total simulated duration.

        sample_interval_seconds:
            Time between telemetry samples.

        altitude:
            Simulated operating altitude.

        ambient_temperature:
            Simulated ambient temperature.

        Yields
        ------
        EngineTelemetry
            One telemetry record per simulation step.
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

        # EnvironmentModel supports up to 10,000 m.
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
                f"{self.environment_model.MAX_TEMPERATURE} degrees Celsius."
            )

        total_samples = max(
            1,
            int(duration_seconds / sample_interval_seconds),
        )

        start_time = datetime.now(timezone.utc)

        for sample_index in range(total_samples):

            # ------------------------------------------------
            # Throttle
            # ------------------------------------------------

            throttle_position = (
                self._generate_throttle_profile(
                    sample_index=sample_index,
                    total_samples=total_samples,
                )
            )

            # ------------------------------------------------
            # Environmental state
            # ------------------------------------------------

            humidity = self._generate_humidity(
                sample_index=sample_index,
                total_samples=total_samples,
            )

            environment = self.environment_model.calculate(
                altitude=altitude,
                ambient_temperature=ambient_temperature,
                humidity=humidity,
                throttle_position=throttle_position,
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
                start_time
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
                # Environment values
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

                mission_phase="normal",

                operating_condition="normal",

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
            )
        )