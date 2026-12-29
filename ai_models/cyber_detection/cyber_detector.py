"""
Telemetry integrity monitor (rule-based cyber-security checks).

This is NOT a trained model. It applies transparent integrity rules to
each telemetry record received by the backend:

    implausible_value    value physically implausible for this engine
                         (far beyond the EngineSpecification critical
                         limits, not merely a fault condition)
    stuck_sensor         a sensor reported exactly the same value for
                         N consecutive records
    timestamp_regression record timestamp earlier than the previous one
                         for the same engine and mission
    duplicate_timestamp  record timestamp equal to the previous one
    future_timestamp     record timestamp later than the backend
                         processing time by more than the tolerance
    simulated_attack     the record was produced by the backend's own
                         cyber-attack simulation (ground truth label)

A finding means "telemetry integrity suspicious", not a confirmed attack.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone
from threading import RLock
from typing import Any, Deque, Dict, List, Optional, Tuple

from digital_twin.engine.engine_spec import EngineSpecification


MONITORED_SENSORS = (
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


class TelemetryIntegrityMonitor:

    def __init__(
        self,
        specification: Optional[EngineSpecification] = None,
        stuck_window: int = 5,
        future_tolerance_seconds: float = 300.0,
    ):
        spec = specification or EngineSpecification()

        self.stuck_window = int(stuck_window)
        self.future_tolerance = timedelta(seconds=future_tolerance_seconds)

        # Physically implausible limits: well beyond critical limits.
        self.implausible_limits: Dict[str, Tuple[float, float]] = {
            "rpm": (0.0, spec.maximum_rpm * 1.25),
            "cht": (-60.0, spec.cht_critical * 2.0),
            "egt": (-60.0, spec.egt_critical * 1.6),
            "oil_pressure": (0.0, spec.oil_pressure_normal_max * 2.5),
            "oil_temperature": (-60.0, spec.oil_temperature_critical * 1.8),
            "fuel_flow": (0.0, spec.fuel_flow_normal_max * 3.0),
            "vibration": (0.0, spec.vibration_critical * 10.0),
            "battery_voltage": (0.0, spec.battery_voltage_normal_max * 1.6),
            "alternator_voltage": (0.0, spec.alternator_voltage_normal_max * 1.6),
            "alternator_current": (0.0, spec.alternator_current_normal_max * 4.0),
            "injection_timing": (-45.0, 60.0),
        }

        self._lock = RLock()
        self._last_timestamp: Dict[Tuple[str, str], datetime] = {}
        self._recent: Dict[Tuple[str, str], Dict[str, Deque[float]]] = {}

    def get_configuration(self) -> Dict[str, Any]:
        return {
            "type": "rule-based telemetry integrity monitor",
            "stuck_window_records": self.stuck_window,
            "future_tolerance_seconds": self.future_tolerance.total_seconds(),
            "implausible_limits": {
                key: {"min": low, "max": high}
                for key, low, high in (
                    (k, v[0], v[1]) for k, v in self.implausible_limits.items()
                )
            },
        }

    def check(
        self,
        telemetry: Any,
        processed_at: datetime,
        simulated_attack: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:

        engine_id = str(getattr(telemetry, "engine_id", "Unknown"))
        mission_id = str(getattr(telemetry, "mission_id", "Unknown"))
        key = (engine_id, mission_id)
        findings: List[Dict[str, Any]] = []

        # ---------------- values ----------------
        for sensor in MONITORED_SENSORS:

            value = getattr(telemetry, sensor, None)

            if value is None:
                continue

            low, high = self.implausible_limits[sensor]

            if value < low or value > high:
                findings.append({
                    "check": "implausible_value",
                    "sensor": sensor,
                    "severity": "HIGH",
                    "value": value,
                    "description": (
                        f"{sensor} = {value} is outside the physically "
                        f"plausible range [{low}, {high}]."
                    ),
                })

        with self._lock:

            # ---------------- stuck sensors ----------------
            recent = self._recent.setdefault(key, {})

            for sensor in MONITORED_SENSORS:

                value = getattr(telemetry, sensor, None)

                if value is None:
                    continue

                window = recent.setdefault(
                    sensor, deque(maxlen=self.stuck_window)
                )
                window.append(float(value))

                if (
                    len(window) == self.stuck_window
                    and len(set(window)) == 1
                ):
                    findings.append({
                        "check": "stuck_sensor",
                        "sensor": sensor,
                        "severity": "MODERATE",
                        "value": value,
                        "description": (
                            f"{sensor} reported the identical value {value} "
                            f"for {self.stuck_window} consecutive records."
                        ),
                    })

            # ---------------- timestamps ----------------
            timestamp = getattr(telemetry, "timestamp", None)

            if isinstance(timestamp, datetime):

                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)

                previous = self._last_timestamp.get(key)

                if previous is not None and timestamp < previous:
                    findings.append({
                        "check": "timestamp_regression",
                        "sensor": "timestamp",
                        "severity": "LOW",
                        "value": timestamp.isoformat(),
                        "description": (
                            "Record timestamp is earlier than the previous "
                            f"record ({previous.isoformat()}): possible replay "
                            "or out-of-order delivery."
                        ),
                    })

                elif previous is not None and timestamp == previous:
                    findings.append({
                        "check": "duplicate_timestamp",
                        "sensor": "timestamp",
                        "severity": "LOW",
                        "value": timestamp.isoformat(),
                        "description": (
                            "Record timestamp equals the previous record's "
                            "timestamp: possible duplicate or replay."
                        ),
                    })

                if timestamp > processed_at + self.future_tolerance:
                    findings.append({
                        "check": "future_timestamp",
                        "sensor": "timestamp",
                        "severity": "MODERATE",
                        "value": timestamp.isoformat(),
                        "description": (
                            "Record timestamp is later than the backend "
                            "processing time by more than "
                            f"{self.future_tolerance.total_seconds():.0f} s."
                        ),
                    })

                if previous is None or timestamp > previous:
                    self._last_timestamp[key] = timestamp

        # ---------------- simulation ground truth ----------------
        if simulated_attack:
            findings.append({
                "check": "simulated_attack",
                "sensor": ",".join(simulated_attack.get("target_sensors") or [])
                or simulated_attack.get("target_sensor")
                or "multiple",
                "severity": "HIGH",
                "value": simulated_attack.get("attack_type"),
                "description": (
                    "Telemetry produced by the backend cyber-attack "
                    f"simulation ({simulated_attack.get('attack_type')})."
                ),
            })

        return findings
