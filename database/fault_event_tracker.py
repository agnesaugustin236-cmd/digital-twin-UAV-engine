
from __future__ import annotations

from datetime import datetime
from threading import RLock
from typing import Any, Dict, List, Optional
from uuid import uuid4


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value is not None else None


def _normalised_label(value: Any) -> Optional[str]:
    if value is None:
        return None

    label = str(value).strip()

    if not label:
        return None

    if label.casefold() in {
        "normal",
        "healthy",
        "no_fault",
        "no fault",
        "none",
    }:
        return None

    return label


class FaultEventTracker:
    """
    Tracks fault occurrences from telemetry received by the backend.

    Repeated observations of the same fault update one event.
    A normal telemetry observation closes the active event.
    All timestamps come from incoming telemetry.
    """

    def __init__(self, max_events: int = 500):
        self._events: List[Dict[str, Any]] = []
        self._active_by_engine_mission: Dict[tuple, str] = {}
        self._max_events = max_events
        self._lock = RLock()

    @staticmethod
    def _fault_from_record(record: Any) -> Optional[str]:
        fault_label = _normalised_label(
            getattr(record, "fault_label", None)
        )

        if fault_label:
            return fault_label

        return _normalised_label(
            getattr(record, "operating_condition", None)
        )

    def observe(self, record: Any) -> None:
        timestamp = getattr(record, "timestamp", None)

        if not isinstance(timestamp, datetime):
            return

        engine_id = str(getattr(record, "engine_id", "Unknown"))
        mission_id = str(getattr(record, "mission_id", "Unknown"))

        fault = self._fault_from_record(record)
        key = (engine_id, mission_id)

        with self._lock:
            active_id = self._active_by_engine_mission.get(key)
            active = self._find_event(active_id) if active_id else None

            # Normal telemetry closes an active fault.
            if fault is None:
                if active is not None and active["is_active"]:
                    last_seen = active["last_observed_time"]

                    if last_seen is None or timestamp >= last_seen:
                        active["end_time"] = timestamp
                        active["recovered_at"] = timestamp
                        active["is_active"] = False
                        active["status"] = "CLEARED"

                        self._active_by_engine_mission.pop(key, None)

                return

            # Ignore out-of-order telemetry.
            if active is not None and active["is_active"]:
                last_seen = active["last_observed_time"]

                if last_seen is not None and timestamp < last_seen:
                    return

                # Same fault: update the existing event.
                if active["fault"] == fault:
                    active["last_observed_time"] = timestamp
                    return

                # A different fault replaced the active fault.
                active["is_active"] = False
                active["end_time"] = timestamp
                active["status"] = "REPLACED"

                self._active_by_engine_mission.pop(key, None)

            # Start a new occurrence.
            event = {
                "event_id": str(uuid4()),
                "engine_id": engine_id,
                "mission_id": mission_id,
                "fault": fault,
                "start_time": timestamp,
                "last_observed_time": timestamp,
                "end_time": None,
                "recovered_at": None,
                "is_active": True,
                "status": "ONGOING",
            }

            self._events.insert(0, event)
            self._active_by_engine_mission[key] = event["event_id"]

            self._events = self._events[:self._max_events]

    def _find_event(
        self,
        event_id: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        if not event_id:
            return None

        return next(
            (
                event
                for event in self._events
                if event["event_id"] == event_id
            ),
            None,
        )

    def get_events(
        self,
        engine_id: Optional[str] = None,
        mission_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            result = []

            for event in self._events:
                if engine_id and event["engine_id"] != engine_id:
                    continue

                if mission_id and event["mission_id"] != mission_id:
                    continue

                result.append({
                    **event,
                    "start_time": _iso(event["start_time"]),
                    "last_observed_time": _iso(
                        event["last_observed_time"]
                    ),
                    "end_time": _iso(event["end_time"]),
                    "recovered_at": _iso(event["recovered_at"]),
                })

            return result
