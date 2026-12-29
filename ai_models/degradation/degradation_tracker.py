from dataclasses import dataclass
from typing import List, Sequence


@dataclass
class DegradationAssessment:
    """
    Result produced by the degradation tracking system.

    health_start:
        Health index at the beginning of the supplied history.

    health_current:
        Most recent health index.

    health_change:
        Change between the first and latest health index.

    degradation_rate:
        Average health-index change per time step.

    trend_slope:
        Linear-regression slope of health over time.

    trend_direction:
        Increasing, stable, or decreasing health trend.

    degradation_level:
        NONE, LOW, MODERATE, HIGH, or CRITICAL.

    projected_health:
        Projected health after the requested number of future steps.
    """

    health_start: float
    health_current: float
    health_change: float

    degradation_rate: float
    trend_slope: float

    trend_direction: str
    degradation_level: str

    projected_health: float


class DegradationTracker:
    """
    Tracks engine-health degradation over time.

    This module receives a sequence of health-index values
    produced by the Health Monitoring System and determines:

    - health trend
    - degradation rate
    - trend slope
    - degradation severity
    - projected future health

    This is the baseline degradation model.

    The future RUL module will use this degradation trend
    to estimate Remaining Useful Life.
    """

    def __init__(
        self,
        stable_threshold: float = 0.05,
        moderate_rate: float = -1.0,
        high_rate: float = -3.0,
        critical_rate: float = -5.0,
    ):
        """
        Configure degradation thresholds.

        Parameters
        ----------
        stable_threshold:
            Absolute slope below this value is considered stable.

        moderate_rate:
            Rate at or below which degradation becomes moderate.

        high_rate:
            Rate at or below which degradation becomes high.

        critical_rate:
            Rate at or below which degradation becomes critical.
        """

        if stable_threshold < 0:
            raise ValueError(
                "stable_threshold must not be negative."
            )

        if moderate_rate >= 0:
            raise ValueError(
                "moderate_rate must be negative."
            )

        if high_rate >= moderate_rate:
            raise ValueError(
                "high_rate must be lower than moderate_rate."
            )

        if critical_rate >= high_rate:
            raise ValueError(
                "critical_rate must be lower than high_rate."
            )

        self.stable_threshold = stable_threshold
        self.moderate_rate = moderate_rate
        self.high_rate = high_rate
        self.critical_rate = critical_rate

    # ---------------------------------------------------------
    # Validation
    # ---------------------------------------------------------

    def _validate_history(
        self,
        health_history: Sequence[float],
    ) -> List[float]:
        """
        Validate and normalize health history.
        """

        if not health_history:
            raise ValueError(
                "At least one health value is required."
            )

        values = []

        for value in health_history:
            try:
                numeric_value = float(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    "Health values must be numeric."
                ) from exc

            if not 0 <= numeric_value <= 100:
                raise ValueError(
                    "Health values must be between 0 and 100."
                )

            values.append(
                numeric_value
            )

        return values

    # ---------------------------------------------------------
    # Degradation rate
    # ---------------------------------------------------------

    def calculate_degradation_rate(
        self,
        health_history: Sequence[float],
    ) -> float:
        """
        Calculate average health-index change per time step.

        Negative value:
            engine health is degrading.

        Zero:
            health is stable.

        Positive value:
            health is improving.
        """

        values = self._validate_history(
            health_history
        )

        if len(values) < 2:
            return 0.0

        total_change = (
            values[-1]
            - values[0]
        )

        intervals = len(values) - 1

        return round(
            total_change / intervals,
            4,
        )

    # ---------------------------------------------------------
    # Linear trend
    # ---------------------------------------------------------

    def calculate_trend_slope(
        self,
        health_history: Sequence[float],
    ) -> float:
        """
        Calculate the linear trend slope using ordinary
        least-squares regression.

        The x-axis represents sequential telemetry intervals.
        """

        values = self._validate_history(
            health_history
        )

        if len(values) < 2:
            return 0.0

        x_values = list(
            range(len(values))
        )

        x_mean = sum(
            x_values
        ) / len(x_values)

        y_mean = sum(
            values
        ) / len(values)

        numerator = sum(
            (
                x - x_mean
            )
            * (
                y - y_mean
            )
            for x, y in zip(
                x_values,
                values,
            )
        )

        denominator = sum(
            (
                x - x_mean
            ) ** 2
            for x in x_values
        )

        if denominator == 0:
            return 0.0

        return round(
            numerator / denominator,
            4,
        )

    # ---------------------------------------------------------
    # Trend direction
    # ---------------------------------------------------------

    def determine_trend_direction(
        self,
        trend_slope: float,
    ) -> str:
        """
        Determine the direction of health trend.
        """

        if trend_slope > self.stable_threshold:
            return "IMPROVING"

        if trend_slope < -self.stable_threshold:
            return "DEGRADING"

        return "STABLE"

    # ---------------------------------------------------------
    # Degradation severity
    # ---------------------------------------------------------

    def determine_degradation_level(
        self,
        degradation_rate: float,
    ) -> str:
        """
        Determine degradation severity from health-change rate.
        """

        if degradation_rate <= self.critical_rate:
            return "CRITICAL"

        if degradation_rate <= self.high_rate:
            return "HIGH"

        if degradation_rate <= self.moderate_rate:
            return "MODERATE"

        if degradation_rate < -self.stable_threshold:
            return "LOW"

        return "NONE"

    # ---------------------------------------------------------
    # Health projection
    # ---------------------------------------------------------

    def project_health(
        self,
        current_health: float,
        trend_slope: float,
        future_steps: int,
    ) -> float:
        """
        Project future health using the current linear trend.
        """

        if not 0 <= current_health <= 100:
            raise ValueError(
                "current_health must be between 0 and 100."
            )

        if future_steps < 0:
            raise ValueError(
                "future_steps must not be negative."
            )

        projected = (
            current_health
            + (
                trend_slope
                * future_steps
            )
        )

        return round(
            max(
                0.0,
                min(
                    100.0,
                    projected,
                ),
            ),
            2,
        )

    # ---------------------------------------------------------
    # Complete assessment
    # ---------------------------------------------------------

    def assess(
        self,
        health_history: Sequence[float],
        future_steps: int = 0,
    ) -> DegradationAssessment:
        """
        Perform a complete degradation assessment.
        """

        values = self._validate_history(
            health_history
        )

        health_start = values[0]

        health_current = values[-1]

        health_change = round(
            health_current
            - health_start,
            4,
        )

        degradation_rate = (
            self.calculate_degradation_rate(
                values
            )
        )

        trend_slope = (
            self.calculate_trend_slope(
                values
            )
        )

        trend_direction = (
            self.determine_trend_direction(
                trend_slope
            )
        )

        degradation_level = (
            self.determine_degradation_level(
                degradation_rate
            )
        )

        projected_health = (
            self.project_health(
                current_health=health_current,
                trend_slope=trend_slope,
                future_steps=future_steps,
            )
        )

        return DegradationAssessment(
            health_start=health_start,
            health_current=health_current,
            health_change=health_change,
            degradation_rate=degradation_rate,
            trend_slope=trend_slope,
            trend_direction=trend_direction,
            degradation_level=degradation_level,
            projected_health=projected_health,
        )