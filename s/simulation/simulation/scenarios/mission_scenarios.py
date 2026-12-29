from datetime import datetime, timedelta, timezone
from typing import Iterator, Optional

from database.schemas.telemetry_schema import EngineTelemetry
from digital_twin.engine.engine_model import EngineModel
from simulation.telemetry_generator.telemetry_generator import TelemetryGenerator


class MissionScenarioSimulator:
    """
    Generates simulated telemetry for MALE UAV engine mission scenarios.

    Supported scenarios:
        - high_altitude
        - endurance
        - hot_weather
        - rapid_throttle
        - full_mission

    The implementation preserves the original public API while adding
    full-mission simulation support.
    """

    SUPPORTED_SCENARIOS = {
        "high_altitude",
        "endurance",
        "hot_weather",
        "rapid_throttle",
        "full_mission",
    }

    def __init__(
        self,
        telemetry_generator: Optional[TelemetryGenerator] = None,
        engine_model: Optional[EngineModel] = None,
        seed: int = 42,
    ):
        """
        Create a mission simulator.

        `seed` is retained for compatibility with the original API.
        """

        self.engine_model = engine_model or EngineModel()

        if telemetry_generator is not None:
            self.telemetry_generator = telemetry_generator
        else:
            self.telemetry_generator = TelemetryGenerator(
                engine_model=self.engine_model,
                seed=seed,
            )

        self.seed = seed

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def _validate_scenario(self, scenario: str) -> str:
        if not isinstance(scenario, str):
            raise TypeError("scenario must be a string.")

        normalized_scenario = scenario.strip().lower()

        if normalized_scenario not in self.SUPPORTED_SCENARIOS:
            supported = ", ".join(sorted(self.SUPPORTED_SCENARIOS))

            raise ValueError(
                f"Unsupported scenario: {scenario}. "
                f"Supported scenarios: {supported}"
            )

        return normalized_scenario

    # ------------------------------------------------------------------
    # High Altitude Mission
    # ------------------------------------------------------------------

    def high_altitude_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        sample_interval_seconds: float = 1.0,
        altitude: float = 8000.0,
        ambient_temperature: float = 5.0,
        humidity: float = 40.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Simulate high-altitude engine operation.

        The altitude argument is intentionally preserved because it is
        part of the original public API and test suite.
        """

        # Preserve original high-altitude validation.
        if altitude <= 0:
            raise ValueError(
                "altitude must be greater than zero for high-altitude "
                "mission."
            )

        if altitude < 1000.0:
            raise ValueError(
                "High-altitude mission requires altitude of at least "
                "1000 meters."
            )

        return self.telemetry_generator.generate(
            engine_id=engine_id,
            mission_id=mission_id,
            duration_seconds=duration_seconds,
            sample_interval_seconds=sample_interval_seconds,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
            humidity=humidity,
            throttle_position=60.0,
            mission_phase="high_altitude",
            operating_condition="high_altitude",
        )

    # ------------------------------------------------------------------
    # Endurance Mission
    # ------------------------------------------------------------------

    def endurance_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 300,
        sample_interval_seconds: float = 1.0,
        altitude: float = 5000.0,
        ambient_temperature: float = 25.0,
        humidity: float = 50.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Simulate long-duration endurance operation.
        """

        return self.telemetry_generator.generate(
            engine_id=engine_id,
            mission_id=mission_id,
            duration_seconds=duration_seconds,
            sample_interval_seconds=sample_interval_seconds,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
            humidity=humidity,
            throttle_position=55.0,
            mission_phase="endurance",
            operating_condition="endurance",
        )

    # ------------------------------------------------------------------
    # Hot Weather Mission
    # ------------------------------------------------------------------

    def hot_weather_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 120,
        sample_interval_seconds: float = 1.0,
        altitude: float = 3000.0,
        ambient_temperature: float = 45.0,
        humidity: float = 30.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Simulate engine operation under hot-weather conditions.

        The original API expects hot-weather operation to use an
        elevated ambient temperature.
        """

        # Preserve the original hot-weather requirement.
        if ambient_temperature < 35.0:
            raise ValueError(
                "Hot-weather mission requires ambient_temperature "
                "of at least 35 degrees Celsius."
            )

        return self.telemetry_generator.generate(
            engine_id=engine_id,
            mission_id=mission_id,
            duration_seconds=duration_seconds,
            sample_interval_seconds=sample_interval_seconds,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
            humidity=humidity,
            throttle_position=70.0,
            mission_phase="cruise",
            operating_condition="hot_weather",
        )

    # ------------------------------------------------------------------
    # Rapid Throttle Mission
    # ------------------------------------------------------------------

    def rapid_throttle_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        sample_interval_seconds: float = 1.0,
        altitude: float = 5000.0,
        ambient_temperature: float = 21.0,
        humidity: float = 50.0,
    ) -> Iterator[EngineTelemetry]:
        """
        Simulate rapid throttle transitions.
        """

        throttle_profile = (
            20.0,
            80.0,
            30.0,
            90.0,
            40.0,
            75.0,
            25.0,
            85.0,
        )

        return self.telemetry_generator.generate(
            engine_id=engine_id,
            mission_id=mission_id,
            duration_seconds=duration_seconds,
            sample_interval_seconds=sample_interval_seconds,
            altitude=altitude,
            ambient_temperature=ambient_temperature,
            humidity=humidity,
            mission_phase="rapid_throttle",
            operating_condition="rapid_throttle",
            throttle_profile=throttle_profile,
        )

    # ------------------------------------------------------------------
    # Full Mission Phase Durations
    # ------------------------------------------------------------------

    def _build_phase_durations(
        self,
        duration_seconds: int,
    ) -> dict:
        """
        Divide total mission duration into seven phases.

        Percentages:

            Take-off        10%
            Climb           15%
            Cruise          15%
            High altitude   15%
            Endurance       25%
            Rapid throttle  10%
            Landing         10%
        """

        if not isinstance(duration_seconds, int):
            raise TypeError("duration_seconds must be an integer.")

        if duration_seconds < 7:
            raise ValueError(
                "duration_seconds must be at least 7 seconds "
                "for a full mission."
            )

        percentages = {
            "take_off": 0.10,
            "climb": 0.15,
            "cruise": 0.15,
            "high_altitude": 0.15,
            "endurance": 0.25,
            "rapid_throttle": 0.10,
            "landing": 0.10,
        }

        phase_names = list(percentages.keys())

        durations = {}
        allocated = 0

        for phase_name in phase_names[:-1]:
            phase_duration = max(
                1,
                int(duration_seconds * percentages[phase_name]),
            )

            durations[phase_name] = phase_duration
            allocated += phase_duration

        remaining = duration_seconds - allocated

        if remaining < 1:
            raise ValueError(
                "Mission duration is too small to allocate all phases."
            )

        durations["landing"] = remaining

        return durations

    # ------------------------------------------------------------------
    # Full Mission
    # ------------------------------------------------------------------

    def full_mission(
        self,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 700,
        sample_interval_seconds: float = 1.0,
        ambient_temperature: float = 25.0,
        humidity: float = 50.0,
        start_time: Optional[datetime] = None,
    ) -> Iterator[EngineTelemetry]:
        """
        Simulate a complete MALE UAV engine mission.

        Mission phases:

            1. Take-off
            2. Climb
            3. Cruise
            4. High altitude
            5. Endurance
            6. Rapid throttle
            7. Landing

        Telemetry timestamps remain continuous across phases.
        """

        if not isinstance(engine_id, str) or not engine_id.strip():
            raise ValueError("engine_id must be a non-empty string.")

        if not isinstance(mission_id, str) or not mission_id.strip():
            raise ValueError("mission_id must be a non-empty string.")

        if duration_seconds <= 0:
            raise ValueError(
                "duration_seconds must be greater than zero."
            )

        if sample_interval_seconds <= 0:
            raise ValueError(
                "sample_interval_seconds must be greater than zero."
            )

        if not 0.0 <= humidity <= 100.0:
            raise ValueError(
                "humidity must be between 0 and 100."
            )

        if start_time is None:
            start_time = datetime.now(timezone.utc)

        if start_time.tzinfo is None:
            start_time = start_time.replace(tzinfo=timezone.utc)

        phase_durations = self._build_phase_durations(
            duration_seconds
        )

        phase_definitions = [
            {
                "name": "take_off",
                "altitude": 500.0,
                "temperature_offset": 0.0,
                "throttle": 85.0,
                "condition": "take_off",
                "throttle_profile": None,
            },
            {
                "name": "climb",
                "altitude": 3000.0,
                "temperature_offset": -2.0,
                "throttle": 80.0,
                "condition": "climb",
                "throttle_profile": None,
            },
            {
                "name": "cruise",
                "altitude": 5000.0,
                "temperature_offset": -4.0,
                "throttle": 65.0,
                "condition": "cruise",
                "throttle_profile": None,
            },
            {
                "name": "high_altitude",
                "altitude": 8000.0,
                "temperature_offset": -8.0,
                "throttle": 60.0,
                "condition": "high_altitude",
                "throttle_profile": None,
            },
            {
                "name": "endurance",
                "altitude": 7000.0,
                "temperature_offset": -7.0,
                "throttle": 55.0,
                "condition": "endurance",
                "throttle_profile": None,
            },
            {
                "name": "rapid_throttle",
                "altitude": 5000.0,
                "temperature_offset": -4.0,
                "throttle": None,
                "condition": "rapid_throttle",
                "throttle_profile": (
                    25.0,
                    85.0,
                    35.0,
                    90.0,
                    30.0,
                    80.0,
                    40.0,
                    75.0,
                ),
            },
            {
                "name": "landing",
                "altitude": 500.0,
                "temperature_offset": 0.0,
                "throttle": 30.0,
                "condition": "landing",
                "throttle_profile": None,
            },
        ]

        current_start_time = start_time

        for phase in phase_definitions:
            phase_name = phase["name"]
            phase_duration = phase_durations[phase_name]

            phase_temperature = (
                ambient_temperature
                + phase["temperature_offset"]
            )

            telemetry_iterator = self.telemetry_generator.generate(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=phase_duration,
                sample_interval_seconds=sample_interval_seconds,
                altitude=phase["altitude"],
                ambient_temperature=phase_temperature,
                humidity=humidity,
                throttle_position=phase["throttle"],
                mission_phase=phase_name,
                operating_condition=phase["condition"],
                throttle_profile=phase["throttle_profile"],
                start_time=current_start_time,
            )

            for telemetry in telemetry_iterator:
                yield telemetry

            current_start_time = (
                current_start_time
                + timedelta(seconds=phase_duration)
            )

    # ------------------------------------------------------------------
    # Generic Scenario Generator
    # ------------------------------------------------------------------

    def generate(
        self,
        scenario: str,
        engine_id: str,
        mission_id: str,
        duration_seconds: int = 60,
        sample_interval_seconds: float = 1.0,
        ambient_temperature: float = 25.0,
        humidity: float = 50.0,
        start_time: Optional[datetime] = None,
    ) -> Iterator[EngineTelemetry]:
        """
        Generate telemetry for the requested scenario.
        """

        normalized_scenario = self._validate_scenario(
            scenario
        )

        if normalized_scenario == "high_altitude":
            return self.high_altitude_mission(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                sample_interval_seconds=sample_interval_seconds,
                altitude=8000.0,
                ambient_temperature=ambient_temperature,
                humidity=humidity,
            )

        if normalized_scenario == "endurance":
            return self.endurance_mission(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                sample_interval_seconds=sample_interval_seconds,
                altitude=5000.0,
                ambient_temperature=ambient_temperature,
                humidity=humidity,
            )

        if normalized_scenario == "hot_weather":
            return self.hot_weather_mission(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                sample_interval_seconds=sample_interval_seconds,
                altitude=3000.0,
                ambient_temperature=ambient_temperature,
                humidity=humidity,
            )

        if normalized_scenario == "rapid_throttle":
            return self.rapid_throttle_mission(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                sample_interval_seconds=sample_interval_seconds,
                altitude=5000.0,
                ambient_temperature=ambient_temperature,
                humidity=humidity,
            )

        if normalized_scenario == "full_mission":
            return self.full_mission(
                engine_id=engine_id,
                mission_id=mission_id,
                duration_seconds=duration_seconds,
                sample_interval_seconds=sample_interval_seconds,
                ambient_temperature=ambient_temperature,
                humidity=humidity,
                start_time=start_time,
            )

        raise ValueError(
            f"Unsupported scenario: {scenario}"
        )