"""
Generic time-based event lifecycle tracker.

Generalises the rules of database.fault_event_tracker.FaultEventTracker
to every monitoring category (fault, anomaly, health, degradation,
alert, maintenance, cyber, ...):

    * Repeated observations of the same active condition update ONE
      event (last_observed_time, observation_count, severity).
    * An observation in which the condition is absent closes the event;
      its end_time is the processing time of that observation.
    * Without such an observation the event stays ONGOING with
      end_time = None. A recovery time is never invented.
    * Observations older than the event's last observation are ignored.
    * Operator actions (acknowledge / investigate / resolve / complete)
      record the real time of the action and never alter start_time
      or end_time.
"""

from __future__ import annotations

from datetime import datetime
from threading import RLock
from typing import Any, Dict, Iterable, List, Optional, Tuple
from uuid import uuid4

from database.history_store import HistoryStore, to_utc, to_utc_iso


SEVERITY_ORDER = ("INFO", "LOW", "MODERATE", "HIGH", "CRITICAL")

TIME_FIELDS = (
    "start_time",
    "last_observed_time",
    "end_time",
    "acknowledged_at",
    "completed_at",
    "resolution_updated_at",
)

RESOLUTION_ACTIONS = {
    "investigate": "INVESTIGATING",
    "resolve": "RESOLVED",
    "false_positive": "FALSE_POSITIVE",
    "reopen": "OPEN",
}

MAX_TRANSITIONS = 200


def severity_rank(value: Optional[str]) -> int:
    try:
        return SEVERITY_ORDER.index(str(value).upper())
    except ValueError:
        return -1


def max_severity(a: Optional[str], b: Optional[str]) -> Optional[str]:
    if a is None:
        return b
    if b is None:
        return a
    return a if severity_rank(a) >= severity_rank(b) else b


def present_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """JSON-friendly copy with ISO timestamps and computed duration."""

    item = dict(event)

    start = to_utc(item.get("start_time"))
    end = to_utc(item.get("end_time"))
    last = to_utc(item.get("last_observed_time"))

    reference = end or last

    item["duration_seconds"] = (
        round((reference - start).total_seconds(), 3)
        if start is not None and reference is not None
        else None
    )

    item["duration_basis"] = (
        "end_time" if end is not None else "last_observed_time"
    )

    for key in TIME_FIELDS:
        item[key] = to_utc_iso(item.get(key))

    return item


class EventTracker:
    """Maintains event lifecycles and persists them in HistoryStore."""

    def __init__(self, store: HistoryStore):

        self.store = store
        self._lock = RLock()
        self._active: Dict[Tuple[str, str, str, str], Dict[str, Any]] = {}

        for event in store.get_active_events():
            self._active[self._key_of(event)] = self._hydrate(event)

    # --------------------------------------------------------
    # Internals
    # --------------------------------------------------------

    @staticmethod
    def _key_of(event: Dict[str, Any]) -> Tuple[str, str, str, str]:
        return (
            str(event.get("engine_id")),
            str(event.get("mission_id")),
            str(event.get("category")),
            str(event.get("event_key")),
        )

    @staticmethod
    def _hydrate(event: Dict[str, Any]) -> Dict[str, Any]:
        item = dict(event)
        for key in TIME_FIELDS:
            item[key] = to_utc(item.get(key))
        item.setdefault("details", {})
        return item

    def _close(
        self,
        event: Dict[str, Any],
        time: datetime,
        reason: str,
    ) -> None:

        event["is_active"] = False
        event["end_time"] = time
        event["close_reason"] = reason
        event["status"] = reason

        self.store.save_event(event)
        self._active.pop(self._key_of(event), None)

    # --------------------------------------------------------
    # Observation
    # --------------------------------------------------------

    def sync(
        self,
        category: str,
        engine_id: str,
        mission_id: str,
        time: datetime,
        items: Iterable[Dict[str, Any]],
        exclusive: bool = False,
        source: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Reconcile the conditions currently observed in one category.

        items:
            The conditions present in this observation. Each item:
            {"key", "type", "severity", "details"}. An empty list means
            the category is normal in this observation.

        exclusive:
            Only one condition of the category can be active at a time
            (e.g. predicted fault). A different condition closes the
            previous one with status REPLACED instead of CLEARED.

        Returns the events that were created or updated.
        """

        time = to_utc(time)
        items = list(items)
        engine_id = str(engine_id)
        mission_id = str(mission_id)
        changed: List[Dict[str, Any]] = []

        with self._lock:

            current_keys = {str(item["key"]) for item in items}

            active_here = {
                key[3]: event
                for key, event in list(self._active.items())
                if key[0] == engine_id
                and key[1] == mission_id
                and key[2] == category
            }

            # Close conditions that are no longer present.
            for event_key, event in active_here.items():

                if event_key in current_keys:
                    continue

                if event["last_observed_time"] and time < event["last_observed_time"]:
                    continue  # out-of-order observation

                reason = "REPLACED" if exclusive and items else "CLEARED"
                self._close(event, time, reason)

            # Create or update present conditions.
            for item in items:

                event_key = str(item["key"])
                severity = item.get("severity")
                details = dict(item.get("details") or {})
                key = (engine_id, mission_id, category, event_key)
                event = self._active.get(key)

                if event is not None:

                    if event["last_observed_time"] and time < event["last_observed_time"]:
                        continue  # out-of-order observation

                    transitions = list(event["details"].get("transitions", []))

                    previous_severity = event.get("severity")
                    previous_type = event.get("type")

                    if severity != previous_severity or item.get("type") != previous_type:
                        transitions.append({
                            "time": to_utc_iso(time),
                            "from_severity": previous_severity,
                            "to_severity": severity,
                            "from_type": previous_type,
                            "to_type": item.get("type"),
                        })

                    types_seen = list(event["details"].get("types_seen", []))
                    if item.get("type") and item.get("type") not in types_seen:
                        types_seen.append(item.get("type"))

                    merged = {**event["details"], **details}
                    merged["transitions"] = transitions[-MAX_TRANSITIONS:]
                    merged["types_seen"] = types_seen

                    event.update({
                        "type": item.get("type"),
                        "severity": severity,
                        "peak_severity": max_severity(
                            event.get("peak_severity"), severity
                        ),
                        "last_observed_time": time,
                        "observation_count": int(event["observation_count"]) + 1,
                        "details": merged,
                    })

                else:

                    details.setdefault("transitions", [])
                    details["types_seen"] = (
                        [item.get("type")] if item.get("type") else []
                    )

                    event = {
                        "event_id": str(uuid4()),
                        "category": category,
                        "event_key": event_key,
                        "type": item.get("type"),
                        "engine_id": engine_id,
                        "mission_id": mission_id,
                        "severity": severity,
                        "peak_severity": severity,
                        "start_time": time,
                        "last_observed_time": time,
                        "end_time": None,
                        "observation_count": 1,
                        "is_active": True,
                        "status": "ONGOING",
                        "close_reason": None,
                        "acknowledged_at": None,
                        "completed_at": None,
                        "resolution_status": item.get("resolution_status"),
                        "resolution_updated_at": None,
                        "note": None,
                        "source": source,
                        "details": details,
                    }

                    self._active[key] = event

                self.store.save_event(event)
                changed.append(event)

        return changed

    # --------------------------------------------------------
    # Operator actions
    # --------------------------------------------------------

    def apply_action(
        self,
        event_id: str,
        action: str,
        time: datetime,
        note: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        acknowledge | investigate | resolve | false_positive | reopen |
        complete. Returns the updated event or None if not found.
        """

        action = str(action).strip().lower()
        time = to_utc(time)

        with self._lock:

            event = next(
                (e for e in self._active.values() if e["event_id"] == event_id),
                None,
            )

            if event is None:
                stored = self.store.get_event(event_id)
                if stored is None:
                    return None
                event = self._hydrate(stored)

            if action == "acknowledge":
                if event.get("acknowledged_at") is None:
                    event["acknowledged_at"] = time
                if event.get("is_active"):
                    event["status"] = "ACKNOWLEDGED"

            elif action in RESOLUTION_ACTIONS:
                event["resolution_status"] = RESOLUTION_ACTIONS[action]
                event["resolution_updated_at"] = time

            elif action == "complete":
                event["completed_at"] = time
                if event.get("is_active"):
                    # Operator completed the work. No telemetry recovery
                    # has been observed, so end_time stays as it is.
                    event["is_active"] = False
                    event["status"] = "COMPLETED"
                    event["close_reason"] = "OPERATOR_COMPLETED"
                    self._active.pop(self._key_of(event), None)

            else:
                raise ValueError(f"Unsupported action: {action}")

            if note:
                event["note"] = str(note)[:1000]

            self.store.save_event(event)

            return present_event(event)
