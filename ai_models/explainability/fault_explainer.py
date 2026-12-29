from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class ExplanationFactor:
    """
    Represents one parameter contributing to a fault explanation.
    """

    parameter: str
    value: float
    expected_min: Optional[float]
    expected_max: Optional[float]
    deviation: float
    severity: str
    explanation: str


@dataclass
class FaultExplanation:
    """
    Complete explainability result for a predicted engine fault.
    """

    predicted_fault: str
    confidence: float
    summary: str
    contributing_factors: List[ExplanationFactor]
    recommendations: List[str]


class FaultExplainer:
    """
    Explainable AI layer for the MALE UAV Digital Twin.

    This module converts numerical engine telemetry and a
    predicted fault into human-readable explanations.

    The purpose is to help operators and maintenance engineers
    understand why a fault prediction was generated.

    This is a transparent rule-based explanation layer.
    It can later be connected to SHAP or another model-specific
    explainability technique without changing the dashboard
    interface.
    """

    PARAMETER_RANGES = {
        "rpm": (2500.0, 5200.0),
        "cht": (80.0, 180.0),
        "egt": (400.0, 780.0),
        "oil_pressure": (30.0, 70.0),
        "oil_temperature": (60.0, 115.0),
        "fuel_flow": (5.0, 25.0),
        "vibration": (0.0, 0.8),
        "battery_voltage": (23.0, 29.0),
        "alternator_voltage": (26.0, 30.0),
        "alternator_current": (5.0, 20.0),
        "injection_timing": (15.0, 25.0),
    }

    PARAMETER_LABELS = {
        "rpm": "Engine RPM",
        "cht": "Cylinder Head Temperature",
        "egt": "Exhaust Gas Temperature",
        "oil_pressure": "Oil Pressure",
        "oil_temperature": "Oil Temperature",
        "fuel_flow": "Fuel Flow",
        "vibration": "Vibration",
        "battery_voltage": "Battery Voltage",
        "alternator_voltage": "Alternator Voltage",
        "alternator_current": "Alternator Current",
        "injection_timing": "Injection Timing",
    }

    FAULT_PARAMETER_MAP = {
        "misfire": [
            "rpm",
            "egt",
            "vibration",
            "injection_timing",
        ],
        "injector_abnormality": [
            "fuel_flow",
            "egt",
            "injection_timing",
            "rpm",
        ],
        "lubrication_issue": [
            "oil_pressure",
            "oil_temperature",
            "cht",
        ],
        "sensor_failure": [
            "battery_voltage",
            "alternator_voltage",
            "alternator_current",
        ],
        "combustion_instability": [
            "egt",
            "cht",
            "fuel_flow",
            "vibration",
            "injection_timing",
        ],
        "overheating": [
            "cht",
            "egt",
            "oil_temperature",
            "oil_pressure",
        ],
        "abnormal_vibration": [
            "vibration",
            "rpm",
            "cht",
        ],
        "normal": [],
    }

    def __init__(
        self,
        max_factors: int = 5,
    ):
        """
        Create the explainability engine.
        """

        if max_factors <= 0:
            raise ValueError(
                "max_factors must be greater than zero."
            )

        self.max_factors = max_factors

    # ---------------------------------------------------------
    # Telemetry extraction
    # ---------------------------------------------------------

    def _extract_value(
        self,
        telemetry,
        parameter: str,
    ) -> float:
        """
        Extract a numerical telemetry parameter.
        """

        if isinstance(telemetry, dict):
            value = telemetry.get(parameter)
        else:
            value = getattr(
                telemetry,
                parameter,
                None,
            )

        if value is None:
            return 0.0

        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Telemetry parameter '{parameter}' "
                "must be numeric."
            ) from exc

    # ---------------------------------------------------------
    # Deviation calculation
    # ---------------------------------------------------------

    def calculate_deviation(
        self,
        value: float,
        expected_min: float,
        expected_max: float,
    ) -> float:
        """
        Calculate normalized deviation from the healthy range.

        0.0:
            value is inside the healthy range.

        Positive:
            value is outside the healthy range.
        """

        if expected_min > expected_max:
            raise ValueError(
                "expected_min cannot be greater than expected_max."
            )

        if expected_min <= value <= expected_max:
            return 0.0

        healthy_range = (
            expected_max - expected_min
        )

        if healthy_range == 0:
            return 0.0

        if value < expected_min:
            return round(
                (
                    expected_min - value
                )
                / healthy_range,
                4,
            )

        return round(
            (
                value - expected_max
            )
            / healthy_range,
            4,
        )

    # ---------------------------------------------------------
    # Severity
    # ---------------------------------------------------------

    def determine_severity(
        self,
        deviation: float,
    ) -> str:
        """
        Convert normalized deviation into severity.
        """

        if deviation <= 0:
            return "NORMAL"

        if deviation < 0.25:
            return "LOW"

        if deviation < 0.50:
            return "MODERATE"

        if deviation < 1.0:
            return "HIGH"

        return "CRITICAL"

    # ---------------------------------------------------------
    # Individual factor
    # ---------------------------------------------------------

    def create_factor(
        self,
        telemetry,
        parameter: str,
    ) -> ExplanationFactor:
        """
        Create an explanation factor for one parameter.
        """

        if parameter not in self.PARAMETER_RANGES:
            raise ValueError(
                f"Unsupported parameter: {parameter}"
            )

        value = self._extract_value(
            telemetry,
            parameter,
        )

        expected_min, expected_max = (
            self.PARAMETER_RANGES[
                parameter
            ]
        )

        deviation = self.calculate_deviation(
            value=value,
            expected_min=expected_min,
            expected_max=expected_max,
        )

        severity = self.determine_severity(
            deviation
        )

        label = self.PARAMETER_LABELS[
            parameter
        ]

        if deviation == 0:
            explanation = (
                f"{label} is within the expected "
                "operating range."
            )

        elif value < expected_min:
            explanation = (
                f"{label} is below the expected "
                "operating range."
            )

        else:
            explanation = (
                f"{label} is above the expected "
                "operating range."
            )

        return ExplanationFactor(
            parameter=parameter,
            value=value,
            expected_min=expected_min,
            expected_max=expected_max,
            deviation=deviation,
            severity=severity,
            explanation=explanation,
        )

    # ---------------------------------------------------------
    # Factor ranking
    # ---------------------------------------------------------

    def rank_factors(
        self,
        factors: List[ExplanationFactor],
    ) -> List[ExplanationFactor]:
        """
        Rank explanation factors by deviation.
        """

        return sorted(
            factors,
            key=lambda factor: factor.deviation,
            reverse=True,
        )

    # ---------------------------------------------------------
    # Fault-specific factors
    # ---------------------------------------------------------

    def get_contributing_factors(
        self,
        telemetry,
        predicted_fault: str,
    ) -> List[ExplanationFactor]:
        """
        Identify the most relevant telemetry parameters
        associated with the predicted fault.
        """

        if predicted_fault not in self.FAULT_PARAMETER_MAP:
            raise ValueError(
                f"Unsupported fault class: {predicted_fault}"
            )

        parameters = self.FAULT_PARAMETER_MAP[
            predicted_fault
        ]

        factors = [
            self.create_factor(
                telemetry,
                parameter,
            )
            for parameter in parameters
        ]

        abnormal_factors = [
            factor
            for factor in factors
            if factor.deviation > 0
        ]

        ranked = self.rank_factors(
            abnormal_factors
        )

        return ranked[
            : self.max_factors
        ]

    # ---------------------------------------------------------
    # Summary generation
    # ---------------------------------------------------------

    def generate_summary(
        self,
        predicted_fault: str,
        confidence: float,
        factors: List[ExplanationFactor],
    ) -> str:
        """
        Generate a human-readable explanation summary.
        """

        if not 0 <= confidence <= 1:
            raise ValueError(
                "confidence must be between 0 and 1."
            )

        if predicted_fault == "normal":
            return (
                "Engine operating parameters are "
                "within the expected range."
            )

        fault_name = (
            predicted_fault
            .replace("_", " ")
            .title()
        )

        confidence_percent = round(
            confidence * 100,
            1,
        )

        if not factors:
            return (
                f"{fault_name} was predicted with "
                f"{confidence_percent}% confidence, "
                "but no abnormal supporting parameter "
                "was identified."
            )

        factor_names = ", ".join(
            self.PARAMETER_LABELS[
                factor.parameter
            ]
            for factor in factors[:3]
        )

        return (
            f"{fault_name} was predicted with "
            f"{confidence_percent}% confidence. "
            f"Primary contributing parameters: "
            f"{factor_names}."
        )

    # ---------------------------------------------------------
    # Recommendations
    # ---------------------------------------------------------

    def generate_recommendations(
        self,
        predicted_fault: str,
        factors: List[ExplanationFactor],
    ) -> List[str]:
        """
        Generate maintenance recommendations.
        """

        recommendations: List[str] = []

        if predicted_fault == "misfire":
            recommendations.extend(
                [
                    "Inspect ignition and combustion behaviour.",
                    "Check injection timing and fuel delivery.",
                ]
            )

        elif predicted_fault == "injector_abnormality":
            recommendations.extend(
                [
                    "Inspect fuel injector operation.",
                    "Check fuel flow and injection timing.",
                ]
            )

        elif predicted_fault == "lubrication_issue":
            recommendations.extend(
                [
                    "Inspect engine oil level and lubrication system.",
                    "Check oil pressure and oil temperature.",
                ]
            )

        elif predicted_fault == "sensor_failure":
            recommendations.extend(
                [
                    "Inspect affected sensors and wiring.",
                    "Compare sensor readings with independent measurements.",
                ]
            )

        elif predicted_fault == "combustion_instability":
            recommendations.extend(
                [
                    "Inspect combustion stability.",
                    "Check fuel delivery and injection timing.",
                ]
            )

        elif predicted_fault == "overheating":
            recommendations.extend(
                [
                    "Inspect engine cooling system.",
                    "Check combustion and lubrication conditions.",
                ]
            )

        elif predicted_fault == "abnormal_vibration":
            recommendations.extend(
                [
                    "Inspect rotating and mechanical components.",
                    "Check vibration sources and engine mounting.",
                ]
            )

        if factors:
            critical_or_high = [
                factor
                for factor in factors
                if factor.severity
                in {
                    "HIGH",
                    "CRITICAL",
                }
            ]

            if critical_or_high:
                recommendations.append(
                    "Perform detailed inspection before the next mission."
                )

        if not recommendations:
            recommendations.append(
                "Continue monitoring engine parameters."
            )

        return recommendations

    # ---------------------------------------------------------
    # Complete explanation
    # ---------------------------------------------------------

    def explain(
        self,
        telemetry,
        predicted_fault: str,
        confidence: float,
    ) -> FaultExplanation:
        """
        Generate a complete explainability result.
        """

        if not 0 <= confidence <= 1:
            raise ValueError(
                "confidence must be between 0 and 1."
            )

        factors = (
            self.get_contributing_factors(
                telemetry,
                predicted_fault,
            )
        )

        summary = self.generate_summary(
            predicted_fault=predicted_fault,
            confidence=confidence,
            factors=factors,
        )

        recommendations = (
            self.generate_recommendations(
                predicted_fault=predicted_fault,
                factors=factors,
            )
        )

        return FaultExplanation(
            predicted_fault=predicted_fault,
            confidence=confidence,
            summary=summary,
            contributing_factors=factors,
            recommendations=recommendations,
        )