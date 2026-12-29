from dataclasses import dataclass
from typing import List, Optional

from database.schemas.telemetry_schema import EngineTelemetry


@dataclass
class DigitalTwinState:
    """
    Current synchronized state of the virtual engine.
    """

    engine_id: str
    mission_id: str

    timestamp: Optional[object]

    rpm: float
    cht: float
    egt: float

    oil_pressure: float
    oil_temperature: float

    fuel_flow: float
    vibration: float

    battery_voltage: Optional[float]
    alternator_voltage: Optional[float]
    alternator_current: Optional[float]

    injection_timing: float

    ambient_temperature: Optional[float]
    altitude: Optional[float]
    throttle_position: Optional[float]

    operating_condition: Optional[str]
    fault_label: Optional[str]

    health_index: float
    synchronization_status: str


class DigitalTwinCore:
    """
    Central Digital Twin synchronization layer.

    Responsibilities:
    - Receive engine telemetry
    - Maintain the latest virtual engine state
    - Maintain telemetry history
    - Calculate a prototype health index
    - Track synchronization status
    - Provide historical telemetry for later replay/analytics

    IMPORTANT:
    The health-index calculation in this prototype is a
    rule-based foundation. The AI/ML health models will be
    implemented separately in the analytics layer.
    """

    def __init__(
        self,
        history_limit: int = 10000,
    ):
        if history_limit <= 0:
            raise ValueError(
                "history_limit must be greater than zero."
            )

        self.history_limit = history_limit

        self.current_state: Optional[DigitalTwinState] = None

        self.telemetry_history: List[EngineTelemetry] = []

        self.total_updates = 0

    # ---------------------------------------------------------
    # Health Index
    # ---------------------------------------------------------

    def _calculate_health_index(
        self,
        telemetry: EngineTelemetry,
    ) -> float:
        """
        Calculate a prototype engine health index.

        The result is normalized from:

            0   = critical condition
            100 = healthy condition

        This is intentionally a transparent rule-based baseline.
        The future AI/ML layer will provide adaptive health
        assessment and anomaly detection.
        """

        health_score = 100.0

        # -----------------------------------------------------
        # CHT
        # -----------------------------------------------------

        if telemetry.cht > 210:
            health_score -= 25
        elif telemetry.cht > 190:
            health_score -= 10

        # -----------------------------------------------------
        # EGT
        # -----------------------------------------------------

        if telemetry.egt > 850:
            health_score -= 25
        elif telemetry.egt > 800:
            health_score -= 10

        # -----------------------------------------------------
        # Oil pressure
        # -----------------------------------------------------

        if telemetry.oil_pressure < 15:
            health_score -= 25
        elif telemetry.oil_pressure < 25:
            health_score -= 10

        # -----------------------------------------------------
        # Oil temperature
        # -----------------------------------------------------

        if telemetry.oil_temperature > 130:
            health_score -= 15
        elif telemetry.oil_temperature > 120:
            health_score -= 7

        # -----------------------------------------------------
        # Vibration
        # -----------------------------------------------------

        if telemetry.vibration > 1.8:
            health_score -= 20
        elif telemetry.vibration > 1.2:
            health_score -= 10

        # -----------------------------------------------------
        # RPM
        # -----------------------------------------------------

        if telemetry.rpm > 5500:
            health_score -= 20

        # -----------------------------------------------------
        # Battery
        # -----------------------------------------------------

        if (
            telemetry.battery_voltage is not None
            and telemetry.battery_voltage < 22
        ):
            health_score -= 10

        # -----------------------------------------------------
        # Alternator
        # -----------------------------------------------------

        if (
            telemetry.alternator_voltage is not None
            and telemetry.alternator_voltage < 26
        ):
            health_score -= 5

        return round(
            max(
                0.0,
                min(
                    100.0,
                    health_score,
                ),
            ),
            2,
        )

    # ---------------------------------------------------------
    # Synchronization
    # ---------------------------------------------------------

    def update(
        self,
        telemetry: EngineTelemetry,
    ) -> DigitalTwinState:
        """
        Synchronize the Digital Twin with one telemetry record.
        """

        if not isinstance(
            telemetry,
            EngineTelemetry,
        ):
            raise TypeError(
                "telemetry must be an EngineTelemetry instance."
            )

        health_index = self._calculate_health_index(
            telemetry
        )

        self.current_state = DigitalTwinState(
            engine_id=telemetry.engine_id,
            mission_id=telemetry.mission_id,
            timestamp=telemetry.timestamp,

            rpm=telemetry.rpm,
            cht=telemetry.cht,
            egt=telemetry.egt,

            oil_pressure=telemetry.oil_pressure,
            oil_temperature=telemetry.oil_temperature,

            fuel_flow=telemetry.fuel_flow,
            vibration=telemetry.vibration,

            battery_voltage=telemetry.battery_voltage,
            alternator_voltage=telemetry.alternator_voltage,
            alternator_current=telemetry.alternator_current,

            injection_timing=telemetry.injection_timing,

            ambient_temperature=telemetry.ambient_temperature,
            altitude=telemetry.altitude,
            throttle_position=telemetry.throttle_position,

            operating_condition=telemetry.operating_condition,
            fault_label=telemetry.fault_label,

            health_index=health_index,

            synchronization_status="synchronized",
        )

        self.telemetry_history.append(
            telemetry
        )

        if len(self.telemetry_history) > self.history_limit:
            self.telemetry_history.pop(0)

        self.total_updates += 1

        return self.current_state

    # ---------------------------------------------------------
    # Current state
    # ---------------------------------------------------------

    def get_current_state(
        self,
    ) -> Optional[DigitalTwinState]:
        """
        Return the latest synchronized Digital Twin state.
        """

        return self.current_state

    # ---------------------------------------------------------
    # History
    # ---------------------------------------------------------

    def get_history(
        self,
    ) -> List[EngineTelemetry]:
        """
        Return telemetry history.
        """

        return list(
            self.telemetry_history
        )

    def get_history_count(
        self,
    ) -> int:
        """
        Return the number of stored telemetry records.
        """

        return len(
            self.telemetry_history
        )

    # ---------------------------------------------------------
    # Reset
    # ---------------------------------------------------------

    def reset(self) -> None:
        """
        Reset the current Digital Twin state and telemetry history.
        """

        self.current_state = None

        self.telemetry_history.clear()

        self.total_updates = 0