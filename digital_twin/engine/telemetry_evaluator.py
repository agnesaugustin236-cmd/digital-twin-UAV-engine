from dataclasses import dataclass

from database.schemas.telemetry_schema import EngineTelemetry

from digital_twin.engine.expected_behavior import (
    ExpectedEngineBehavior,
    ExpectedEngineState,
    EngineDeviation,
)


@dataclass(frozen=True)
class TelemetryBehaviorEvaluation:
    """
    Result of comparing actual telemetry with the Digital Twin's
    expected engine behaviour.
    """

    expected_state: ExpectedEngineState
    deviation: EngineDeviation
    overall_deviation_score: float
    status: str


class TelemetryEvaluator:
    """
    Connects EngineTelemetry with the Digital Twin expected-behaviour
    model.

    This class does not modify the original telemetry record.
    """

    def __init__(
        self,
        expected_behavior: ExpectedEngineBehavior | None = None,
    ):
        self.expected_behavior = (
            expected_behavior
            or ExpectedEngineBehavior()
        )

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_telemetry(
        telemetry: EngineTelemetry,
    ) -> None:
        if not isinstance(telemetry, EngineTelemetry):
            raise TypeError(
                "telemetry must be an EngineTelemetry instance."
            )

    # ------------------------------------------------------------------
    # Overall Deviation Score
    # ------------------------------------------------------------------

    @staticmethod
    def _calculate_overall_deviation(
        deviation: EngineDeviation,
    ) -> float:
        """
        Calculate a normalized overall deviation score.

        The score is intentionally simple and explainable for the
        software prototype.

        Lower score  -> closer to expected behaviour
        Higher score -> larger deviation
        """

        cht_component = abs(
            deviation.cht_deviation
        ) / 20.0

        egt_component = abs(
            deviation.egt_deviation
        ) / 50.0

        oil_component = abs(
            deviation.oil_pressure_deviation
        ) / 2.0

        fuel_component = abs(
            deviation.fuel_flow_deviation
        ) / 5.0

        score = (
            cht_component
            + egt_component
            + oil_component
            + fuel_component
        ) / 4.0

        return round(score, 3)

    # ------------------------------------------------------------------
    # Status Classification
    # ------------------------------------------------------------------

    @staticmethod
    def _classify_status(
        score: float,
    ) -> str:
        """
        Convert deviation score into a simple health status.
        """

        if score < 0.50:
            return "normal"

        if score < 1.00:
            return "warning"

        return "critical"

    # ------------------------------------------------------------------
    # Evaluate Telemetry
    # ------------------------------------------------------------------

    def evaluate(
        self,
        telemetry: EngineTelemetry,
    ) -> TelemetryBehaviorEvaluation:
        """
        Evaluate one telemetry record against the expected engine state.
        """

        self._validate_telemetry(telemetry)

        expected_state = (
            self.expected_behavior.calculate_expected_state(
                rpm=telemetry.rpm,
                throttle_position=telemetry.throttle_position,
                altitude=telemetry.altitude,
                ambient_temperature=telemetry.ambient_temperature,
                humidity=telemetry.humidity,
            )
        )

        deviation = (
            self.expected_behavior.calculate_deviation(
                actual_cht=telemetry.cht,
                actual_egt=telemetry.egt,
                actual_oil_pressure=telemetry.oil_pressure,
                actual_fuel_flow=telemetry.fuel_flow,
                expected_state=expected_state,
            )
        )

        overall_score = (
            self._calculate_overall_deviation(
                deviation
            )
        )

        status = self._classify_status(
            overall_score
        )

        return TelemetryBehaviorEvaluation(
            expected_state=expected_state,
            deviation=deviation,
            overall_deviation_score=overall_score,
            status=status,
        )

    # ------------------------------------------------------------------
    # Batch Evaluation
    # ------------------------------------------------------------------

    def evaluate_many(
        self,
        telemetry_records: list[EngineTelemetry],
    ) -> list[TelemetryBehaviorEvaluation]:
        """
        Evaluate multiple telemetry records.
        """

        return [
            self.evaluate(telemetry)
            for telemetry in telemetry_records
        ]