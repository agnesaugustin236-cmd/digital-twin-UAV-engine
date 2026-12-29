from typing import Iterator, Optional

from database.schemas.telemetry_schema import EngineTelemetry
from digital_twin.engine.engine_model import EngineModel
from simulation.telemetry_generator.telemetry_generator import (
    TelemetryGenerator,
)


class MissionScenarioSimulator:
    """
    Generates mission-specific engine telemetry scenarios.

    Supported scenarios:
    - High-altitude operation
    - Endurance mission
    - Hot-weather operation
    - Rapid throttle transitions

    IMPORTANT:
    These are software simulation scenarios for the prototype
    Digital Twin. They are not representations of classified
    or real MALE-UAV mission profiles.
    """

    SUPPORTED_SCENARIOS = (
        "high_altitude",
        "endurance",
        "hot_weather",
        "rapid_throttle",
    )

    def __init__(
        self,
        engine_model: Optional[EngineModel] = None,
        seed: Optional[int] = 42,
    ):
        self.engine_model = engine_model or EngineModel()

        self.telemetry_generator = TelemetryGenerator(
            engine_model=self.engine_model,
            seed=seed,
        )

    def _validate_scenario(
        self,
        scenario: str,
    ) -> str:
        """
        Validate and normalize a scenario name.
        """

        normalized_scenario = scenario.strip().lower()

        if normalized_scenario not in self.SUPPORTED_SCENARIOS:
            raise ValueError(
                f"Unsupported scenario: {scenario}. "
                f"Supported scenarios: "
                f"{', '.join(self.SUPPORTED_SCENARIOS)}"
            )

        return normalized_scenario

    def _validate_duration(
        self,
        duration_seconds: int,
    ) -> None:
        """
        Validate mission duration.
        """

        if duration_seconds <= 0:
            raise ValueError(
                "duration_seconds must be greater than zero."
            )

    def high_altitude_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        altitude: float = 8000.0,
        ambient_temperature: float = 15.0,
        sample_interval_seconds: float = 1.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Generate a high-altitude mission.

        The altitude is passed directly to the existing telemetry
        generation pipeline so the EngineModel calculates the
        corresponding engine response.
        """

        self._validate_duration(duration_seconds)

        if altitude <= 0:
            raise ValueError(
                "High-altitude mission requires altitude greater than zero."
            )

        return self.telemetry_generator.generate(
            engine_id=engine_id,
            mission_id=mission_id,
            duration_seconds=duration_seconds,
            sample_interval_seconds=sample_interval_seconds,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
        )

    def endurance_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 300,
        altitude: float = 5000.0,
        ambient_temperature: float = 25.0,
        sample_interval_seconds: float = 1.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Generate a long-duration endurance mission.

        The default duration is longer than the other scenarios,
        allowing the generated telemetry to represent sustained
        operation.
        """

        self._validate_duration(duration_seconds)

        return self.telemetry_generator.generate(
            engine_id=engine_id,
            mission_id=mission_id,
            duration_seconds=duration_seconds,
            sample_interval_seconds=sample_interval_seconds,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
        )

    def hot_weather_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        altitude: float = 2000.0,
        ambient_temperature: float = 45.0,
        sample_interval_seconds: float = 1.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Generate a hot-weather operating scenario.
        """

        self._validate_duration(duration_seconds)

        if ambient_temperature <= 35.0:
            raise ValueError(
                "Hot-weather mission requires ambient temperature "
                "greater than 35 degrees Celsius."
            )

        return self.telemetry_generator.generate(
            engine_id=engine_id,
            mission_id=mission_id,
            duration_seconds=duration_seconds,
            sample_interval_seconds=sample_interval_seconds,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
        )

    def rapid_throttle_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        altitude: float = 2000.0,
        ambient_temperature: float = 25.0,
        sample_interval_seconds: float = 1.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Generate a mission containing rapid throttle transitions.

        This scenario intentionally uses a custom throttle profile
        instead of the normal mission profile.
        """

        self._validate_duration(duration_seconds)

        if sample_interval_seconds <= 0:
            raise ValueError(
                "sample_interval_seconds must be greater than zero."
            )

        total_samples = max(
            1,
            int(duration_seconds / sample_interval_seconds),
        )

        from datetime import datetime, timedelta, timezone

        import numpy as np

        start_time = datetime.now(timezone.utc)

        throttle_profile = [
            20.0,
            80.0,
            30.0,
            90.0,
            40.0,
            75.0,
            25.0,
            85.0,
        ]

        for sample_index in range(total_samples):
            throttle_position = throttle_profile[
                sample_index % len(throttle_profile)
            ]

            state = self.engine_model.calculate_state(
                throttle_position=throttle_position,
                altitude=altitude,
                ambient_temperature=ambient_temperature,
            )

            timestamp = (
                start_time
                + timedelta(
                    seconds=sample_index
                    * sample_interval_seconds
                )
            )

            telemetry = EngineTelemetry(
                engine_id=engine_id,
                mission_id=mission_id,
                timestamp=timestamp,

                rpm=float(
                    state.rpm
                    + np.random.default_rng(
                        sample_index + 42
                    ).normal(0.0, 8.0)
                ),

                cht=float(
                    state.cht
                    + np.random.default_rng(
                        sample_index + 142
                    ).normal(0.0, 1.5)
                ),

                egt=float(
                    state.egt
                    + np.random.default_rng(
                        sample_index + 242
                    ).normal(0.0, 3.0)
                ),

                oil_pressure=max(
                    0.0,
                    float(
                        state.oil_pressure
                        + np.random.default_rng(
                            sample_index + 342
                        ).normal(0.0, 0.8)
                    ),
                ),

                oil_temperature=float(
                    state.oil_temperature
                    + np.random.default_rng(
                        sample_index + 442
                    ).normal(0.0, 1.0)
                ),

                fuel_flow=max(
                    0.0,
                    float(
                        state.fuel_flow
                        + np.random.default_rng(
                            sample_index + 542
                        ).normal(0.0, 0.15)
                    ),
                ),

                vibration=max(
                    0.0,
                    float(
                        state.vibration
                        + np.random.default_rng(
                            sample_index + 642
                        ).normal(0.0, 0.03)
                    ),
                ),

                battery_voltage=float(
                    state.battery_voltage
                ),

                alternator_voltage=float(
                    state.alternator_voltage
                ),

                alternator_current=float(
                    state.alternator_current
                ),

                injection_timing=float(
                    state.injection_timing
                ),

                ambient_temperature=float(
                    ambient_temperature
                ),

                altitude=float(
                    altitude
                ),

                throttle_position=float(
                    throttle_position
                ),

                operating_condition="rapid_throttle",

                fault_label=None,
            )

            yield telemetry

    def generate(
        self,
        scenario: str,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        altitude: Optional[float] = None,
        ambient_temperature: Optional[float] = None,
        sample_interval_seconds: float = 1.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Generate telemetry for a selected mission scenario.
        """

        normalized_scenario = self._validate_scenario(
            scenario
        )

        if normalized_scenario == "high_altitude":
            selected_altitude = (
                altitude
                if altitude is not None
                else 8000.0
            )

            selected_temperature = (
                ambient_temperature
                if ambient_temperature is not None
                else 15.0
            )

            return self.high_altitude_mission(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                altitude=selected_altitude,
                ambient_temperature=selected_temperature,
                sample_interval_seconds=sample_interval_seconds,
            )

        if normalized_scenario == "endurance":
            selected_altitude = (
                altitude
                if altitude is not None
                else 5000.0
            )

            selected_temperature = (
                ambient_temperature
                if ambient_temperature is not None
                else 25.0
            )

            return self.endurance_mission(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                altitude=selected_altitude,
                ambient_temperature=selected_temperature,
                sample_interval_seconds=sample_interval_seconds,
            )

        if normalized_scenario == "hot_weather":
            selected_altitude = (
                altitude
                if altitude is not None
                else 2000.0
            )

            selected_temperature = (
                ambient_temperature
                if ambient_temperature is not None
                else 45.0
            )

            return self.hot_weather_mission(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                altitude=selected_altitude,
                ambient_temperature=selected_temperature,
                sample_interval_seconds=sample_interval_seconds,
            )

        return self.rapid_throttle_mission(
            engine_id=engine_id,
            mission_id=mission_id,
            duration_seconds=duration_seconds,
            altitude=(
                altitude
                if altitude is not None
                else 2000.0
            ),
            ambient_temperature=(
                ambient_temperature
                if ambient_temperature is not None
                else 25.0
            ),
            sample_interval_seconds=sample_interval_seconds,
        )