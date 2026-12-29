from dataclasses import dataclass
from typing import List


from database.schemas.telemetry_schema import EngineTelemetry


@dataclass
class HealthAssessment:
    """
    Result produced by the Health Monitoring System.

    health_index:
        Overall engine health from 0 to 100.

    health_status:
        Human-readable health category.

    parameter_scores:
        Individual health scores for monitored parameters.

    alerts:
        Conditions requiring operator or maintenance attention.

    recommendations:
        Maintenance-oriented recommendations based on
        detected parameter conditions.
    """

    engine_id: str
    mission_id: str

    health_index: float
    health_status: str

    parameter_scores: dict[str, float]

    alerts: List[str]
    recommendations: List[str]


class HealthMonitor:
    """
    Health Monitoring System for the Digital Twin.

    Responsibilities:
    - Analyze engine telemetry
    - Calculate individual parameter health scores
    - Calculate overall engine health
    - Generate health status
    - Generate alerts
    - Generate maintenance recommendations

    This module is a transparent rule-based baseline.
    The future AI/ML layer will add adaptive anomaly detection,
    predictive diagnostics and degradation prediction.
    """

    def __init__(self):
        self.monitored_parameters = (
            "rpm",
            "cht",
            "egt",
            "oil_pressure",
            "oil_temperature",
            "fuel_flow",
            "vibration",
            "battery_voltage",
            "alternator_voltage",
            "alternator_current",
            "injection_timing",
        )

    # ---------------------------------------------------------
    # Utility
    # ---------------------------------------------------------

    def _clamp_score(
        self,
        score: float,
    ) -> float:
        """
        Keep health score between 0 and 100.
        """

        return round(
            max(
                0.0,
                min(
                    100.0,
                    score,
                ),
            ),
            2,
        )

    def _score_range(
        self,
        value: float,
        healthy_min: float,
        healthy_max: float,
        critical_min: float,
        critical_max: float,
    ) -> float:
        """
        Convert a parameter value into a 0-100 health score.

        Values inside the healthy range receive 100.

        Values beyond the critical range receive 0.

        Values between healthy and critical limits are
        progressively penalized.
        """

        if healthy_min <= value <= healthy_max:
            return 100.0

        if value < healthy_min:
            if value <= critical_min:
                return 0.0

            distance = healthy_min - critical_min
            deviation = healthy_min - value

            return self._clamp_score(
                100.0
                - (
                    deviation / distance
                )
                * 100.0
            )

        if value >= critical_max:
            return 0.0

        distance = critical_max - healthy_max
        deviation = value - healthy_max

        return self._clamp_score(
            100.0
            - (
                deviation / distance
            )
            * 100.0
        )

    # ---------------------------------------------------------
    # Individual parameter scores
    # ---------------------------------------------------------

    def _score_rpm(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=2500,
            healthy_max=5200,
            critical_min=1500,
            critical_max=6000,
        )

    def _score_cht(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=80,
            healthy_max=180,
            critical_min=50,
            critical_max=220,
        )

    def _score_egt(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=400,
            healthy_max=780,
            critical_min=250,
            critical_max=900,
        )

    def _score_oil_pressure(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=30,
            healthy_max=70,
            critical_min=10,
            critical_max=90,
        )

    def _score_oil_temperature(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=60,
            healthy_max=115,
            critical_min=40,
            critical_max=140,
        )

    def _score_fuel_flow(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=5,
            healthy_max=25,
            critical_min=0,
            critical_max=35,
        )

    def _score_vibration(
        self,
        value: float,
    ) -> float:
        if value <= 0.8:
            return 100.0

        if value >= 2.0:
            return 0.0

        return self._clamp_score(
            100.0
            - (
                (value - 0.8)
                / (2.0 - 0.8)
            )
            * 100.0
        )

    def _score_battery_voltage(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=23,
            healthy_max=29,
            critical_min=20,
            critical_max=32,
        )

    def _score_alternator_voltage(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=26,
            healthy_max=30,
            critical_min=22,
            critical_max=34,
        )

    def _score_alternator_current(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=5,
            healthy_max=20,
            critical_min=0,
            critical_max=30,
        )

    def _score_injection_timing(
        self,
        value: float,
    ) -> float:
        return self._score_range(
            value=value,
            healthy_min=15,
            healthy_max=25,
            critical_min=8,
            critical_max=35,
        )

    # ---------------------------------------------------------
    # Parameter analysis
    # ---------------------------------------------------------

    def _calculate_parameter_scores(
        self,
        telemetry: EngineTelemetry,
    ) -> dict[str, float]:
        """
        Calculate individual health scores.
        """

        scores = {
            "rpm": self._score_rpm(
                telemetry.rpm
            ),

            "cht": self._score_cht(
                telemetry.cht
            ),

            "egt": self._score_egt(
                telemetry.egt
            ),

            "oil_pressure": self._score_oil_pressure(
                telemetry.oil_pressure
            ),

            "oil_temperature": self._score_oil_temperature(
                telemetry.oil_temperature
            ),

            "fuel_flow": self._score_fuel_flow(
                telemetry.fuel_flow
            ),

            "vibration": self._score_vibration(
                telemetry.vibration
            ),

            "injection_timing": self._score_injection_timing(
                telemetry.injection_timing
            ),
        }

        if telemetry.battery_voltage is not None:
            scores["battery_voltage"] = (
                self._score_battery_voltage(
                    telemetry.battery_voltage
                )
            )

        if telemetry.alternator_voltage is not None:
            scores["alternator_voltage"] = (
                self._score_alternator_voltage(
                    telemetry.alternator_voltage
                )
            )

        if telemetry.alternator_current is not None:
            scores["alternator_current"] = (
                self._score_alternator_current(
                    telemetry.alternator_current
                )
            )

        return scores

    # ---------------------------------------------------------
    # Alerts
    # ---------------------------------------------------------

    def _generate_alerts(
        self,
        telemetry: EngineTelemetry,
        parameter_scores: dict[str, float],
    ) -> List[str]:
        """
        Generate alerts based on telemetry conditions.
        """

        alerts: List[str] = []

        if telemetry.rpm < 2000:
            alerts.append(
                "Low RPM condition detected."
            )

        if telemetry.rpm > 5500:
            alerts.append(
                "High RPM condition detected."
            )

        if telemetry.cht > 190:
            alerts.append(
                "High Cylinder Head Temperature detected."
            )

        if telemetry.egt > 800:
            alerts.append(
                "High Exhaust Gas Temperature detected."
            )

        if telemetry.oil_pressure < 25:
            alerts.append(
                "Low oil pressure detected."
            )

        if telemetry.oil_temperature > 120:
            alerts.append(
                "High oil temperature detected."
            )

        if telemetry.vibration > 1.2:
            alerts.append(
                "Abnormal vibration level detected."
            )

        if (
            telemetry.battery_voltage is not None
            and telemetry.battery_voltage < 22
        ):
            alerts.append(
                "Low battery voltage detected."
            )

        if (
            telemetry.alternator_voltage is not None
            and telemetry.alternator_voltage < 26
        ):
            alerts.append(
                "Low alternator voltage detected."
            )

        if parameter_scores.get(
            "injection_timing",
            100,
        ) < 70:
            alerts.append(
                "Injection timing deviation detected."
            )

        if telemetry.fault_label:
            alerts.append(
                f"Fault condition reported: "
                f"{telemetry.fault_label}."
            )

        return alerts

    # ---------------------------------------------------------
    # Recommendations
    # ---------------------------------------------------------

    def _generate_recommendations(
        self,
        telemetry: EngineTelemetry,
        parameter_scores: dict[str, float],
    ) -> List[str]:
        """
        Generate maintenance recommendations.
        """

        recommendations: List[str] = []

        if telemetry.oil_pressure < 25:
            recommendations.append(
                "Inspect lubrication system and oil pressure."
            )

        if telemetry.oil_temperature > 120:
            recommendations.append(
                "Inspect engine cooling and lubrication conditions."
            )

        if telemetry.cht > 190:
            recommendations.append(
                "Inspect engine cooling and combustion conditions."
            )

        if telemetry.egt > 800:
            recommendations.append(
                "Inspect combustion and exhaust temperature behaviour."
            )

        if telemetry.vibration > 1.2:
            recommendations.append(
                "Inspect mechanical vibration sources and rotating components."
            )

        if (
            telemetry.battery_voltage is not None
            and telemetry.battery_voltage < 22
        ):
            recommendations.append(
                "Inspect battery and electrical power system."
            )

        if (
            telemetry.alternator_voltage is not None
            and telemetry.alternator_voltage < 26
        ):
            recommendations.append(
                "Inspect alternator and charging system."
            )

        if parameter_scores.get(
            "injection_timing",
            100,
        ) < 70:
            recommendations.append(
                "Inspect fuel injection timing and control system."
            )

        if telemetry.fault_label:
            recommendations.append(
                "Perform detailed diagnostic analysis for the reported fault."
            )

        if not recommendations:
            recommendations.append(
                "No immediate maintenance action required."
            )

        return recommendations

    # ---------------------------------------------------------
    # Overall health
    # ---------------------------------------------------------

    def _calculate_overall_health(
        self,
        parameter_scores: dict[str, float],
    ) -> float:
        """
        Calculate overall engine health.

        A simple arithmetic mean is used as the transparent
        baseline. The future ML layer can replace or augment
        this with learned health estimation.
        """

        if not parameter_scores:
            return 0.0

        return self._clamp_score(
            sum(
                parameter_scores.values()
            )
            / len(parameter_scores)
        )

    def _determine_status(
        self,
        health_index: float,
    ) -> str:
        """
        Convert health index into an engine health status.

        Status thresholds:

            90-100       -> HEALTHY
            75-89.99     -> DEGRADED
            50-74.99     -> WARNING
            Below 50     -> CRITICAL
        """

        if health_index >= 90:
            return "HEALTHY"

        if health_index >= 75:
            return "DEGRADED"

        if health_index >= 50:
            return "WARNING"

        return "CRITICAL"

    # ---------------------------------------------------------
    # Public analysis method
    # ---------------------------------------------------------

    def assess(
        self,
        telemetry: EngineTelemetry,
    ) -> HealthAssessment:
        """
        Analyze one engine telemetry record.
        """

        if not isinstance(
            telemetry,
            EngineTelemetry,
        ):
            raise TypeError(
                "telemetry must be an EngineTelemetry instance."
            )

        parameter_scores = (
            self._calculate_parameter_scores(
                telemetry
            )
        )

        health_index = (
            self._calculate_overall_health(
                parameter_scores
            )
        )

        health_status = self._determine_status(
            health_index
        )

        alerts = self._generate_alerts(
            telemetry,
            parameter_scores,
        )

        recommendations = (
            self._generate_recommendations(
                telemetry,
                parameter_scores,
            )
        )

        return HealthAssessment(
            engine_id=telemetry.engine_id,
            mission_id=telemetry.mission_id,
            health_index=health_index,
            health_status=health_status,
            parameter_scores=parameter_scores,
            alerts=alerts,
            recommendations=recommendations,
        )