"""
History recorder: turns each processed Digital Twin cycle into
persistent history rows and lifecycle events.

Called once per pipeline run from backend/api/routes/engine.py
(/analyze, /telemetry/process, /simulate/fault, /simulate/cyber).

Time basis: every cycle is stamped with processed_at, the backend's UTC
clock when the record was processed. The record's own timestamp is kept
as source_timestamp. Event times always use processed_at, so durations
reflect when the backend actually observed each condition.

Nothing here invents values: every field is copied or derived by a
documented rule from the pipeline output of that cycle.
"""

from __future__ import annotations

import json
import logging
import math
from threading import RLock
from typing import Any, Dict, List, Optional

from ai_models.cyber_detection.cyber_detector import TelemetryIntegrityMonitor
from database.event_tracker import EventTracker, max_severity
from database.history_store import (
    SENSOR_FIELDS,
    HistoryStore,
    _json_default,
    to_utc_iso,
    utc_now,
)


logger = logging.getLogger(__name__)


# ============================================================
# DERIVATION RULES (documented, deterministic)
# ============================================================

NORMAL_LABELS = {"", "normal", "healthy", "none", "no_fault", "no fault"}

# HealthMonitor.health_status -> event severity
HEALTH_STATUS_SEVERITY = {
    "DEGRADED": "MODERATE",
    "WARNING": "HIGH",
    "CRITICAL": "CRITICAL",
}

# DegradationTracker.degradation_level -> event severity
DEGRADATION_SEVERITY = {
    "LOW": "LOW",
    "MODERATE": "MODERATE",
    "HIGH": "HIGH",
    "CRITICAL": "CRITICAL",
}

# MaintenanceAdvisor.priority -> event severity
MAINTENANCE_SEVERITY = {
    "MONITOR": "LOW",
    "SCHEDULED": "MODERATE",
    "URGENT": "HIGH",
    "CRITICAL": "CRITICAL",
}

# Parameter -> engine subsystem (static lookup, labelled as derived).
PARAMETER_COMPONENT = {
    "rpm": "Powertrain / propeller drive",
    "cht": "Cylinders / cooling",
    "egt": "Exhaust / combustion",
    "oil_pressure": "Lubrication system",
    "oil_temperature": "Lubrication system",
    "fuel_flow": "Fuel / injection system",
    "injection_timing": "Fuel / injection system",
    "vibration": "Mechanical / rotating assembly",
    "battery_voltage": "Electrical system",
    "alternator_voltage": "Electrical system",
    "alternator_current": "Electrical system",
}

# HealthMonitor alert text -> parameter (substring match, case-insensitive)
ALERT_PARAMETER = (
    ("rpm", "rpm"),
    ("cylinder head", "cht"),
    ("exhaust gas", "egt"),
    ("oil pressure", "oil_pressure"),
    ("oil temperature", "oil_temperature"),
    ("vibration", "vibration"),
    ("battery", "battery_voltage"),
    ("alternator", "alternator_voltage"),
    ("injection", "injection_timing"),
)


def score_severity(score: Optional[float]) -> Optional[str]:
    """Same bands as HealthMonitor: 90 / 75 / 50."""

    if score is None:
        return None
    if score >= 90:
        return "LOW"
    if score >= 75:
        return "MODERATE"
    if score >= 50:
        return "HIGH"
    return "CRITICAL"


def is_normal_label(value: Any) -> bool:
    return value is None or str(value).strip().casefold() in NORMAL_LABELS


# ============================================================
# HELPERS
# ============================================================

def _clean(value: Any) -> Any:
    """JSON-safe plain structure; non-finite floats become None."""

    if isinstance(value, float):
        return value if math.isfinite(value) else None

    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items()}

    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]

    return value


def to_plain(value: Any) -> Any:
    if value is None:
        return None

    return _clean(json.loads(json.dumps(value, default=_json_default)))


def _num(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    return number if math.isfinite(number) else None


# ============================================================
# RECORDER
# ============================================================

class HistoryRecorder:

    def __init__(self, store: Optional[HistoryStore] = None):
        self.store = store or HistoryStore()
        self.tracker = EventTracker(self.store)
        self.integrity_monitor = TelemetryIntegrityMonitor()
        self._lock = RLock()

    # --------------------------------------------------------

    def record(
        self,
        telemetry: Any,
        result: Any,
        source: str = "analyze",
        simulated_attack: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:

        with self._lock:
            processed_at = utc_now()

            analysis = {
                "health": to_plain(getattr(result, "health", None)),
                "anomaly": to_plain(getattr(result, "anomaly", None)),
                "fault_prediction": to_plain(getattr(result, "fault_prediction", None)),
                "degradation": to_plain(getattr(result, "degradation", None)),
                "rul": to_plain(getattr(result, "rul", None)),
                "explanation": to_plain(getattr(result, "explanation", None)),
                "maintenance": to_plain(getattr(result, "maintenance", None)),
                "pipeline_errors": to_plain(getattr(result, "errors", None)),
            }

            telemetry_data = to_plain(telemetry) or {}

            cyber_findings = self.integrity_monitor.check(
                telemetry,
                processed_at,
                simulated_attack=simulated_attack,
            )
            analysis["cyber"] = cyber_findings

            row = self._cycle_row(
                telemetry, telemetry_data, analysis, processed_at, source
            )
            cycle_id = self.store.add_cycle(row)

            self._update_events(
                telemetry, analysis, processed_at, source, cyber_findings
            )

            return {
                "processed_at": to_utc_iso(processed_at),
                "cycle_id": cycle_id,
                "cyber_findings": cyber_findings,
            }

    # --------------------------------------------------------

    @staticmethod
    def _actual_fault(telemetry: Any) -> Optional[str]:
        """
        Ground-truth label when the record carries one:
        fault_label, else 'normal' if operating_condition == 'normal'.
        """

        label = getattr(telemetry, "fault_label", None)

        if label and not is_normal_label(label):
            return str(label)

        condition = getattr(telemetry, "operating_condition", None)

        if condition is not None and str(condition).strip().casefold() == "normal":
            return "normal"

        return None

    def _cycle_row(
        self,
        telemetry: Any,
        telemetry_data: Dict[str, Any],
        analysis: Dict[str, Any],
        processed_at,
        source: str,
    ) -> Dict[str, Any]:

        health = analysis["health"] or {}
        anomaly = analysis["anomaly"] or {}
        fault = analysis["fault_prediction"] or {}
        degradation = analysis["degradation"] or {}
        rul = analysis["rul"] or {}
        maintenance = analysis["maintenance"] or {}

        row = {
            "processed_at": processed_at,
            "source_timestamp": getattr(telemetry, "timestamp", None),
            "source": source,
            "engine_id": getattr(telemetry, "engine_id", None),
            "mission_id": getattr(telemetry, "mission_id", None),
            "altitude": _num(getattr(telemetry, "altitude", None)),
            "throttle_position": _num(getattr(telemetry, "throttle_position", None)),
            "ambient_temperature": _num(getattr(telemetry, "ambient_temperature", None)),
            "operating_condition": getattr(telemetry, "operating_condition", None),
            "actual_fault": self._actual_fault(telemetry),
            "health_index": _num(health.get("health_index")),
            "health_status": health.get("health_status"),
            "is_anomaly": anomaly.get("is_anomaly"),
            "anomaly_score": _num(anomaly.get("anomaly_score")),
            "predicted_fault": fault.get("predicted_fault"),
            "fault_confidence": _num(fault.get("confidence")),
            "degradation_level": degradation.get("degradation_level"),
            "trend_direction": degradation.get("trend_direction"),
            "rul_steps": _num(rul.get("rul_steps")),
            "rul_category": rul.get("rul_category"),
            "rul_confidence": _num(rul.get("confidence")),
            "maintenance_priority": maintenance.get("priority"),
            "maintenance_action": maintenance.get("action"),
            "telemetry_json": telemetry_data,
            "analysis_json": analysis,
        }

        for name in SENSOR_FIELDS:
            row[name] = _num(getattr(telemetry, name, None))

        return row

    # --------------------------------------------------------

    @staticmethod
    def _factor_summary(explanation: Dict[str, Any]):
        factors = explanation.get("contributing_factors") or []
        severity = None
        parameters: List[str] = []

        for factor in factors:
            if not isinstance(factor, dict):
                continue
            severity = max_severity(severity, factor.get("severity"))
            parameter = factor.get("parameter")
            if parameter and parameter not in parameters:
                parameters.append(parameter)

        return severity, parameters, factors

    @staticmethod
    def _alert_parameter(text: str) -> Optional[str]:
        lowered = text.casefold()
        for needle, parameter in ALERT_PARAMETER:
            if needle in lowered:
                return parameter
        return None

    def _update_events(
        self,
        telemetry: Any,
        analysis: Dict[str, Any],
        time,
        source: str,
        cyber_findings: List[Dict[str, Any]],
    ) -> None:

        engine_id = str(getattr(telemetry, "engine_id", "Unknown"))
        mission_id = str(getattr(telemetry, "mission_id", "Unknown"))

        health = analysis["health"] or {}
        anomaly = analysis["anomaly"] or {}
        fault = analysis["fault_prediction"] or {}
        degradation = analysis["degradation"] or {}
        rul = analysis["rul"] or {}
        explanation = analysis["explanation"] or {}
        maintenance = analysis["maintenance"] or {}

        factor_severity, factor_parameters, factors = self._factor_summary(
            explanation
        )
        parameter_scores = health.get("parameter_scores") or {}
        predicted = fault.get("predicted_fault")

        def sync(category, items, exclusive=False):
            self.tracker.sync(
                category, engine_id, mission_id, time, items,
                exclusive=exclusive, source=source,
            )

        # ---- predicted fault --------------------------------
        items = []
        if predicted and not is_normal_label(predicted):
            items.append({
                "key": str(predicted),
                "type": str(predicted),
                "severity": factor_severity,
                "details": {
                    "confidence": _num(fault.get("confidence")),
                    "probabilities": fault.get("probabilities")
                    or fault.get("fault_probabilities"),
                    "reason": fault.get("reason"),
                    "contributing_parameters": factor_parameters,
                },
            })
        sync("fault", items, exclusive=True)

        # ---- actual (labelled) fault ------------------------
        actual = self._actual_fault(telemetry)
        items = []
        if actual and actual != "normal":
            items.append({
                "key": actual,
                "type": actual,
                "severity": None,
                "details": {"label_source": "fault_label"},
            })
        if actual is not None:  # only labelled records open/close these
            sync("actual_fault", items, exclusive=True)

        # ---- anomaly ----------------------------------------
        items = []
        if anomaly.get("is_anomaly"):
            classification = (
                predicted
                if predicted and not is_normal_label(predicted)
                and str(predicted) != "unknown"
                else "unclassified"
            )
            items.append({
                "key": "anomaly",
                "type": classification,
                "severity": factor_severity,
                "details": {
                    "anomaly_score": _num(anomaly.get("anomaly_score")),
                    "contributing_parameters": factor_parameters,
                    "contributing_factors": factors,
                },
            })
        sync("anomaly", items)

        # ---- health status ----------------------------------
        status = health.get("health_status")
        items = []
        if status and status != "HEALTHY":
            items.append({
                "key": "health",
                "type": status,
                "severity": HEALTH_STATUS_SEVERITY.get(status),
                "details": {"health_index": _num(health.get("health_index"))},
            })
        if status:
            sync("health", items)

        # ---- degradation level ------------------------------
        level = degradation.get("degradation_level")
        items = []
        if level and level != "NONE":
            items.append({
                "key": "degradation",
                "type": level,
                "severity": DEGRADATION_SEVERITY.get(level),
                "details": {
                    "trend_direction": degradation.get("trend_direction"),
                    "degradation_rate": _num(degradation.get("degradation_rate")),
                    "projected_health": _num(degradation.get("projected_health")),
                },
            })
        if level:
            sync("degradation", items)

        # ---- health-monitor alerts --------------------------
        items = []
        for text in health.get("alerts") or []:
            parameter = self._alert_parameter(str(text))
            score = (
                _num(parameter_scores.get(parameter))
                if parameter
                else _num(health.get("health_index"))
            )
            items.append({
                "key": str(text),
                "type": parameter or "fault_label",
                "severity": score_severity(score),
                "details": {
                    "message": str(text),
                    "parameter": parameter,
                    "parameter_score": score,
                    "value": _num(getattr(telemetry, parameter, None))
                    if parameter else None,
                    "component": PARAMETER_COMPONENT.get(parameter),
                },
            })
        if health:
            sync("alert", items)

        # ---- maintenance recommendation ---------------------
        priority = maintenance.get("priority")
        items = []
        if priority and priority != "NORMAL":
            parameters = list(factor_parameters)
            if not parameters:
                parameters = [
                    name for name, score in parameter_scores.items()
                    if _num(score) is not None and _num(score) < 90
                ]
            components = []
            for name in parameters:
                component = PARAMETER_COMPONENT.get(name)
                if component and component not in components:
                    components.append(component)
            items.append({
                "key": f"{priority}:{maintenance.get('action')}",
                "type": priority,
                "severity": MAINTENANCE_SEVERITY.get(priority),
                "details": {
                    "action": maintenance.get("action"),
                    "reasons": maintenance.get("reasons") or [],
                    "recommendations": maintenance.get("recommendations") or [],
                    "predicted_fault": maintenance.get("predicted_fault"),
                    "affected_parameters": parameters,
                    "affected_components": components,
                    "component_basis": "derived from parameter mapping",
                    "rul_steps": _num(rul.get("rul_steps")),
                    "health_index": _num(maintenance.get("health_index")),
                },
            })
        if maintenance:
            sync("maintenance", items, exclusive=True)

        # ---- cyber / integrity ------------------------------
        items = [
            {
                "key": f"{finding['check']}:{finding['sensor']}",
                "type": finding["check"],
                "severity": finding["severity"],
                "resolution_status": "OPEN",
                "details": {
                    "sensor": finding["sensor"],
                    "value": finding.get("value"),
                    "description": finding["description"],
                    "affected_component": PARAMETER_COMPONENT.get(
                        finding["sensor"], "Telemetry link / data integrity"
                    ),
                    "detection_source": (
                        "backend cyber-attack simulation"
                        if finding["check"] == "simulated_attack"
                        else "rule-based integrity monitor"
                    ),
                },
            }
            for finding in cyber_findings
        ]
        sync("cyber", items)


_recorder: Optional[HistoryRecorder] = None


def get_recorder() -> HistoryRecorder:
    """Process-wide recorder (lazily created)."""

    global _recorder

    if _recorder is None:
        _recorder = HistoryRecorder()

    return _recorder


def record_cycle(
    telemetry: Any,
    result: Any,
    source: str = "analyze",
    simulated_attack: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Record one cycle. Never raises: history must not break the
    existing analysis endpoints.
    """

    try:
        return get_recorder().record(
            telemetry, result, source=source, simulated_attack=simulated_attack
        )
    except Exception:  # pragma: no cover - defensive
        logger.exception("History recording failed")
        return None
