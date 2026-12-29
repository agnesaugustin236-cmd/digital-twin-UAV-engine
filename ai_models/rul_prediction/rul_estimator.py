from dataclasses import dataclass
from typing import Sequence


@dataclass
class RULEstimate:
    """
    Result produced by the Remaining Useful Life estimator.

    rul_steps:
        Estimated number of operating steps remaining before
        the engine reaches the configured failure threshold.

    current_health:
        Latest engine health index.

    failure_threshold:
        Health index considered to represent end-of-useful-life.

    degradation_rate:
        Average health-index change per operating step.

    trend_slope:
        Linear health trend slope.

    projected_failure_step:
        Estimated number of steps from the beginning of the
        supplied history until the failure threshold is reached.

    confidence:
        Confidence/quality indicator based on history length
        and degradation consistency.

    rul_category:
        Human-readable RUL category.
    """

    rul_steps: float
    current_health: float
    failure_threshold: float

    degradation_rate: float
    trend_slope: float

    projected_failure_step: float

    confidence: float
    rul_category: str


class RULEstimator:
    """
    Remaining Useful Life estimator for the Digital Twin.

    This is a transparent degradation-based baseline model.

    It uses:

        Health history
             ↓
        Degradation rate
             ↓
        Failure threshold
             ↓
        Estimated RUL

    This module is intentionally modular so that a future
    machine-learning RUL model can replace or augment this
    baseline when real engine degradation datasets become
    available.
    """

    RUL_CATEGORIES = (
        "CRITICAL",
        "LOW",
        "MODERATE",
        "HIGH",
        "VERY_HIGH",
        "UNKNOWN",
    )

    def __init__(
        self,
        failure_threshold: float = 30.0,
        critical_steps: float = 10.0,
        low_steps: float = 50.0,
        moderate_steps: float = 150.0,
        high_steps: float = 300.0,
    ):
        """
        Configure the RUL estimator.

        Parameters
        ----------
        failure_threshold:
            Health index representing the estimated end of
            useful life.

        critical_steps:
            RUL below this value is CRITICAL.

        low_steps:
            RUL below this value is LOW.

        moderate_steps:
            RUL below this value is MODERATE.

        high_steps:
            RUL below this value is HIGH.
        """

        if not 0 < failure_threshold < 100:
            raise ValueError(
                "failure_threshold must be between 0 and 100."
            )

        if critical_steps <= 0:
            raise ValueError(
                "critical_steps must be greater than zero."
            )

        if low_steps <= critical_steps:
            raise ValueError(
                "low_steps must be greater than critical_steps."
            )

        if moderate_steps <= low_steps:
            raise ValueError(
                "moderate_steps must be greater than low_steps."
            )

        if high_steps <= moderate_steps:
            raise ValueError(
                "high_steps must be greater than moderate_steps."
            )

        self.failure_threshold = failure_threshold
        self.critical_steps = critical_steps
        self.low_steps = low_steps
        self.moderate_steps = moderate_steps
        self.high_steps = high_steps

    # ---------------------------------------------------------
    # Validation
    # ---------------------------------------------------------

    def _validate_history(
        self,
        health_history: Sequence[float],
    ) -> list[float]:
        """
        Validate and normalize health history.
        """

        if not health_history:
            raise ValueError(
                "At least one health value is required."
            )

        values: list[float] = []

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
        Calculate average health-index change per operating step.

        Negative:
            health is degrading.

        Zero:
            health is stable.

        Positive:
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
    # Trend slope
    # ---------------------------------------------------------

    def calculate_trend_slope(
        self,
        health_history: Sequence[float],
    ) -> float:
        """
        Calculate linear regression slope of health history.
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
    # RUL calculation
    # ---------------------------------------------------------

    def estimate_rul(
        self,
        current_health: float,
        degradation_rate: float,
    ) -> float:
        """
        Estimate remaining useful life using the current
        degradation rate.

        Formula:

            RUL =
                (current_health - failure_threshold)
                / abs(degradation_rate)

        A positive degradation rate means the engine is
        improving rather than degrading, so the RUL cannot
        be reliably estimated from this model.
        """

        if not 0 <= current_health <= 100:
            raise ValueError(
                "current_health must be between 0 and 100."
            )

        if current_health <= self.failure_threshold:
            return 0.0

        if degradation_rate >= 0:
            return float("inf")

        rul = (
            current_health
            - self.failure_threshold
        ) / abs(
            degradation_rate
        )

        return round(
            max(
                0.0,
                rul,
            ),
            2,
        )

    # ---------------------------------------------------------
    # Trend-based RUL
    # ---------------------------------------------------------

    def estimate_rul_from_trend(
        self,
        current_health: float,
        trend_slope: float,
    ) -> float:
        """
        Estimate RUL using the linear health trend.
        """

        return self.estimate_rul(
            current_health=current_health,
            degradation_rate=trend_slope,
        )

    # ---------------------------------------------------------
    # Projected failure step
    # ---------------------------------------------------------

    def estimate_failure_step(
        self,
        history_length: int,
        current_health: float,
        degradation_rate: float,
    ) -> float:
        """
        Estimate the absolute step index at which the engine
        is projected to reach the failure threshold.
        """

        if history_length <= 0:
            raise ValueError(
                "history_length must be greater than zero."
            )

        rul = self.estimate_rul(
            current_health=current_health,
            degradation_rate=degradation_rate,
        )

        if rul == float("inf"):
            return float("inf")

        return round(
            (history_length - 1)
            + rul,
            2,
        )

    # ---------------------------------------------------------
    # RUL category
    # ---------------------------------------------------------

    def determine_rul_category(
        self,
        rul_steps: float,
    ) -> str:
        """
        Convert RUL into a human-readable category.
        """

        if rul_steps == float("inf"):
            return "VERY_HIGH"

        if rul_steps < 0:
            return "CRITICAL"

        if rul_steps <= self.critical_steps:
            return "CRITICAL"

        if rul_steps <= self.low_steps:
            return "LOW"

        if rul_steps <= self.moderate_steps:
            return "MODERATE"

        if rul_steps <= self.high_steps:
            return "HIGH"

        return "VERY_HIGH"

    # ---------------------------------------------------------
    # Confidence
    # ---------------------------------------------------------

    def calculate_confidence(
        self,
        health_history: Sequence[float],
    ) -> float:
        """
        Calculate a simple RUL confidence/quality indicator.

        Confidence increases with:

        - more historical observations
        - consistent degradation direction

        This is NOT a statistical probability of survival.
        It is a model-quality indicator for the baseline
        degradation-based estimator.
        """

        values = self._validate_history(
            health_history
        )

        if len(values) < 2:
            return 0.0

        history_score = min(
            1.0,
            len(values) / 20.0,
        )

        differences = [
            values[index + 1]
            - values[index]
            for index in range(
                len(values) - 1
            )
        ]

        negative_changes = sum(
            1
            for difference in differences
            if difference < 0
        )

        consistency = (
            negative_changes
            / len(differences)
        )

        confidence = (
            0.5 * history_score
            + 0.5 * consistency
        )

        return round(
            min(
                1.0,
                max(
                    0.0,
                    confidence,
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
    ) -> RULEstimate:
        """
        Perform a complete RUL assessment.
        """

        values = self._validate_history(
            health_history
        )

        current_health = values[-1]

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

        rul_steps = self.estimate_rul(
            current_health=current_health,
            degradation_rate=degradation_rate,
        )

        projected_failure_step = (
            self.estimate_failure_step(
                history_length=len(values),
                current_health=current_health,
                degradation_rate=degradation_rate,
            )
        )

        rul_category = (
            self.determine_rul_category(
                rul_steps
            )
        )

        confidence = (
            self.calculate_confidence(
                values
            )
        )

        return RULEstimate(
            rul_steps=rul_steps,
            current_health=current_health,
            failure_threshold=self.failure_threshold,
            degradation_rate=degradation_rate,
            trend_slope=trend_slope,
            projected_failure_step=projected_failure_step,
            confidence=confidence,
            rul_category=rul_category,
        )