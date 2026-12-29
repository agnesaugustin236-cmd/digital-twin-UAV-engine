from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class MaintenanceAdvisory:
    """
    Final predictive maintenance recommendation.
    """

    priority: str
    action: str
    predicted_fault: str
    fault_confidence: float
    health_index: float
    health_status: str
    degradation_level: str
    rul_steps: float
    rul_category: str
    reasons: List[str]
    recommendations: List[str]


class MaintenanceAdvisor:
    """
    Combines Digital Twin intelligence outputs into a
    predictive maintenance advisory.

    Inputs may include:

    - health assessment
    - anomaly detection
    - fault prediction
    - degradation assessment
    - RUL estimation
    - explainability output

    The result is a transparent maintenance recommendation
    suitable for the Digital Twin dashboard.
    """

    PRIORITIES = (
        "NORMAL",
        "MONITOR",
        "SCHEDULED",
        "URGENT",
        "CRITICAL",
    )

    ACTIONS = {
        "NORMAL": "CONTINUE MISSION",
        "MONITOR": "CONTINUE MONITORING",
        "SCHEDULED": "SCHEDULE MAINTENANCE",
        "URGENT": "INSPECTION REQUIRED",
        "CRITICAL": "MISSION STOP / IMMEDIATE INSPECTION",
    }

    def __init__(
        self,
        monitor_health_threshold: float = 90.0,
        scheduled_health_threshold: float = 75.0,
        urgent_health_threshold: float = 50.0,
        critical_health_threshold: float = 30.0,
        urgent_rul_steps: float = 50.0,
        critical_rul_steps: float = 10.0,
        fault_confidence_threshold: float = 0.70,
    ):
        """
        Configure advisory thresholds.
        """

        thresholds = [
            monitor_health_threshold,
            scheduled_health_threshold,
            urgent_health_threshold,
            critical_health_threshold,
        ]

        if not all(
            0 < value <= 100
            for value in thresholds
        ):
            raise ValueError(
                "Health thresholds must be between 0 and 100."
            )

        if not (
            monitor_health_threshold
            > scheduled_health_threshold
            > urgent_health_threshold
            > critical_health_threshold
        ):
            raise ValueError(
                "Health thresholds must decrease from "
                "monitoring to critical."
            )

        if critical_rul_steps <= 0:
            raise ValueError(
                "critical_rul_steps must be greater than zero."
            )

        if urgent_rul_steps <= critical_rul_steps:
            raise ValueError(
                "urgent_rul_steps must be greater than "
                "critical_rul_steps."
            )

        if not 0 < fault_confidence_threshold <= 1:
            raise ValueError(
                "fault_confidence_threshold must be between "
                "0 and 1."
            )

        self.monitor_health_threshold = (
            monitor_health_threshold
        )

        self.scheduled_health_threshold = (
            scheduled_health_threshold
        )

        self.urgent_health_threshold = (
            urgent_health_threshold
        )

        self.critical_health_threshold = (
            critical_health_threshold
        )

        self.urgent_rul_steps = urgent_rul_steps
        self.critical_rul_steps = critical_rul_steps

        self.fault_confidence_threshold = (
            fault_confidence_threshold
        )

    # ---------------------------------------------------------
    # Generic value extraction
    # ---------------------------------------------------------

    def _get_value(
        self,
        source: Any,
        key: str,
        default: Any = None,
    ) -> Any:
        """
        Extract a value from either a dictionary or object.
        """

        if source is None:
            return default

        if isinstance(source, dict):
            return source.get(
                key,
                default,
            )

        return getattr(
            source,
            key,
            default,
        )

    # ---------------------------------------------------------
    # Numeric conversion
    # ---------------------------------------------------------

    def _to_float(
        self,
        value: Any,
        default: float = 0.0,
    ) -> float:
        """
        Safely convert a value to float.
        """

        if value is None:
            return default

        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    # ---------------------------------------------------------
    # Health priority
    # ---------------------------------------------------------

    def determine_health_priority(
        self,
        health_index: float,
    ) -> str:
        """
        Determine maintenance priority from health index.
        """

        if not 0 <= health_index <= 100:
            raise ValueError(
                "health_index must be between 0 and 100."
            )

        if health_index <= self.critical_health_threshold:
            return "CRITICAL"

        if health_index <= self.urgent_health_threshold:
            return "URGENT"

        if health_index <= self.scheduled_health_threshold:
            return "SCHEDULED"

        if health_index < self.monitor_health_threshold:
            return "MONITOR"

        return "NORMAL"

    # ---------------------------------------------------------
    # RUL priority
    # ---------------------------------------------------------

    def determine_rul_priority(
        self,
        rul_steps: float,
    ) -> Optional[str]:
        """
        Determine priority contribution from RUL.
        """

        if rul_steps < 0:
            raise ValueError(
                "rul_steps must not be negative."
            )

        if rul_steps == float("inf"):
            return None

        if rul_steps <= self.critical_rul_steps:
            return "CRITICAL"

        if rul_steps <= self.urgent_rul_steps:
            return "URGENT"

        return None

    # ---------------------------------------------------------
    # Degradation priority
    # ---------------------------------------------------------

    def determine_degradation_priority(
        self,
        degradation_level: str,
    ) -> Optional[str]:
        """
        Determine priority contribution from degradation level.
        """

        if degradation_level is None:
            return None

        level = str(
            degradation_level
        ).upper()

        mapping = {
            "CRITICAL": "CRITICAL",
            "HIGH": "URGENT",
            "MODERATE": "SCHEDULED",
            "LOW": "MONITOR",
            "NONE": None,
        }

        if level not in mapping:
            raise ValueError(
                f"Unsupported degradation level: {degradation_level}"
            )

        return mapping[level]

    # ---------------------------------------------------------
    # Priority ranking
    # ---------------------------------------------------------

    def _priority_rank(
        self,
        priority: str,
    ) -> int:
        """
        Return numerical priority rank.
        """

        ranks = {
            "NORMAL": 0,
            "MONITOR": 1,
            "SCHEDULED": 2,
            "URGENT": 3,
            "CRITICAL": 4,
        }

        return ranks[
            priority
        ]

    def _highest_priority(
        self,
        priorities: List[str],
    ) -> str:
        """
        Return the highest severity priority.
        """

        if not priorities:
            return "NORMAL"

        return max(
            priorities,
            key=self._priority_rank,
        )

    # ---------------------------------------------------------
    # Fault priority
    # ---------------------------------------------------------

    def determine_fault_priority(
        self,
        predicted_fault: str,
        fault_confidence: float,
    ) -> Optional[str]:
        """
        Determine priority contribution from fault prediction.
        """

        if not 0 <= fault_confidence <= 1:
            raise ValueError(
                "fault_confidence must be between 0 and 1."
            )

        if (
            predicted_fault is None
            or predicted_fault.lower() == "normal"
        ):
            return None

        if (
            fault_confidence
            < self.fault_confidence_threshold
        ):
            return "MONITOR"

        fault = predicted_fault.lower()

        if fault in {
            "overheating",
            "lubrication_issue",
            "combustion_instability",
        }:
            return "URGENT"

        if fault in {
            "misfire",
            "injector_abnormality",
            "abnormal_vibration",
            "sensor_failure",
        }:
            return "SCHEDULED"

        return "MONITOR"

    # ---------------------------------------------------------
    # Health status
    # ---------------------------------------------------------

    def normalize_health_status(
        self,
        health_status: Optional[str],
        health_index: float,
    ) -> str:
        """
        Use supplied health status when available; otherwise
        derive one from the health index.
        """

        if health_status:
            return str(
                health_status
            ).upper()

        if health_index <= 30:
            return "CRITICAL"

        if health_index <= 50:
            return "WARNING"

        if health_index < 90:
            return "DEGRADED"

        return "HEALTHY"

    # ---------------------------------------------------------
    # Reasons
    # ---------------------------------------------------------

    def build_reasons(
        self,
        health_index: float,
        health_status: str,
        predicted_fault: str,
        fault_confidence: float,
        degradation_level: Optional[str],
        rul_steps: float,
        explanation: Any = None,
    ) -> List[str]:
        """
        Build human-readable reasons supporting the advisory.
        """

        reasons: List[str] = []

        if health_index < self.monitor_health_threshold:
            reasons.append(
                f"Engine health index is {health_index:.2f}."
            )

        if health_status not in {
            "HEALTHY",
            "NORMAL",
        }:
            reasons.append(
                f"Health status is {health_status}."
            )

        if (
            predicted_fault
            and predicted_fault.lower() != "normal"
            and fault_confidence
            >= self.fault_confidence_threshold
        ):
            fault_name = (
                predicted_fault
                .replace("_", " ")
                .title()
            )

            reasons.append(
                f"{fault_name} predicted with "
                f"{fault_confidence * 100:.1f}% confidence."
            )

        if degradation_level:
            level = str(
                degradation_level
            ).upper()

            if level != "NONE":
                reasons.append(
                    f"Engine degradation level is {level}."
                )

        if rul_steps != float("inf"):
            reasons.append(
                f"Estimated RUL is {rul_steps:.2f} steps."
            )

        factors = self._get_value(
            explanation,
            "contributing_factors",
            [],
        )

        for factor in factors[:3]:
            parameter = self._get_value(
                factor,
                "parameter",
                "parameter",
            )

            severity = self._get_value(
                factor,
                "severity",
                "ABNORMAL",
            )

            reasons.append(
                f"{str(parameter).replace('_', ' ').title()} "
                f"identified as {str(severity).lower()}."
            )

        return reasons

    # ---------------------------------------------------------
    # Recommendations
    # ---------------------------------------------------------

    def build_recommendations(
        self,
        priority: str,
        predicted_fault: str,
        explanation: Any = None,
    ) -> List[str]:
        """
        Build final maintenance recommendations.
        """

        recommendations: List[str] = []

        if priority == "NORMAL":
            recommendations.append(
                "Continue normal engine monitoring."
            )

        elif priority == "MONITOR":
            recommendations.append(
                "Continue close monitoring of engine telemetry."
            )

        elif priority == "SCHEDULED":
            recommendations.append(
                "Schedule a maintenance inspection."
            )

        elif priority == "URGENT":
            recommendations.append(
                "Perform detailed inspection before the next mission."
            )

        elif priority == "CRITICAL":
            recommendations.append(
                "Stop mission operation and perform immediate inspection."
            )

        if predicted_fault:
            fault = predicted_fault.lower()

            fault_actions = {
                "misfire": [
                    "Inspect ignition and combustion behaviour.",
                    "Check fuel delivery and injection timing.",
                ],
                "injector_abnormality": [
                    "Inspect fuel injector operation.",
                    "Check fuel flow and injection timing.",
                ],
                "lubrication_issue": [
                    "Inspect oil level and lubrication system.",
                    "Check oil pressure and oil temperature.",
                ],
                "sensor_failure": [
                    "Inspect affected sensors and wiring.",
                    "Compare sensor readings with independent measurements.",
                ],
                "combustion_instability": [
                    "Inspect combustion stability.",
                    "Check fuel delivery and injection timing.",
                ],
                "overheating": [
                    "Inspect engine cooling system.",
                    "Check combustion and lubrication conditions.",
                ],
                "abnormal_vibration": [
                    "Inspect rotating and mechanical components.",
                    "Check engine mounting and vibration sources.",
                ],
            }

            recommendations.extend(
                fault_actions.get(
                    fault,
                    [],
                )
            )

        explanation_recommendations = (
            self._get_value(
                explanation,
                "recommendations",
                [],
            )
        )

        for recommendation in explanation_recommendations:
            if recommendation not in recommendations:
                recommendations.append(
                    recommendation
                )

        return list(
            dict.fromkeys(
                recommendations
            )
        )

    # ---------------------------------------------------------
    # Complete advisory
    # ---------------------------------------------------------

    def assess(
        self,
        health_assessment: Any = None,
        anomaly_result: Any = None,
        fault_result: Any = None,
        degradation_assessment: Any = None,
        rul_estimate: Any = None,
        explanation: Any = None,
    ) -> MaintenanceAdvisory:
        """
        Combine all available Digital Twin intelligence into
        one maintenance advisory.
        """

        health_index = self._to_float(
            self._get_value(
                health_assessment,
                "health_index",
                100.0,
            ),
            100.0,
        )

        health_status = self.normalize_health_status(
            self._get_value(
                health_assessment,
                "health_status",
                None,
            ),
            health_index,
        )

        predicted_fault = str(
            self._get_value(
                fault_result,
                "predicted_fault",
                "normal",
            )
        )

        fault_confidence = self._to_float(
            self._get_value(
                fault_result,
                "confidence",
                0.0,
            ),
            0.0,
        )

        degradation_level = self._get_value(
            degradation_assessment,
            "degradation_level",
            None,
        )

        rul_steps = self._to_float(
            self._get_value(
                rul_estimate,
                "rul_steps",
                float("inf"),
            ),
            float("inf"),
        )

        rul_category = str(
            self._get_value(
                rul_estimate,
                "rul_category",
                "UNKNOWN",
            )
        )

        priorities = [
            self.determine_health_priority(
                health_index
            )
        ]

        rul_priority = (
            self.determine_rul_priority(
                rul_steps
            )
        )

        if rul_priority:
            priorities.append(
                rul_priority
            )

        degradation_priority = (
            self.determine_degradation_priority(
                degradation_level
            )
        )

        if degradation_priority:
            priorities.append(
                degradation_priority
            )

        fault_priority = (
            self.determine_fault_priority(
                predicted_fault,
                fault_confidence,
            )
        )

        if fault_priority:
            priorities.append(
                fault_priority
            )

        anomaly_detected = self._get_value(
            anomaly_result,
            "is_anomaly",
            self._get_value(
                anomaly_result,
                "anomaly",
                False,
            ),
        )

        if anomaly_detected:
            priorities.append(
                "MONITOR"
            )

        priority = self._highest_priority(
            priorities
        )

        reasons = self.build_reasons(
            health_index=health_index,
            health_status=health_status,
            predicted_fault=predicted_fault,
            fault_confidence=fault_confidence,
            degradation_level=degradation_level,
            rul_steps=rul_steps,
            explanation=explanation,
        )

        recommendations = (
            self.build_recommendations(
                priority=priority,
                predicted_fault=predicted_fault,
                explanation=explanation,
            )
        )

        return MaintenanceAdvisory(
            priority=priority,
            action=self.ACTIONS[
                priority
            ],
            predicted_fault=predicted_fault,
            fault_confidence=fault_confidence,
            health_index=health_index,
            health_status=health_status,
            degradation_level=(
                str(degradation_level)
                if degradation_level is not None
                else "NONE"
            ),
            rul_steps=rul_steps,
            rul_category=rul_category,
            reasons=reasons,
            recommendations=recommendations,
        )