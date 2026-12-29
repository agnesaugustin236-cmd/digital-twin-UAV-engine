"""
Runtime history store for the MALE UAV Digital Twin.

Persists, in a local SQLite file (Python standard library only):

    cycles  - one row per telemetry record processed by the Digital
              Twin pipeline, with the backend processing time
              (processed_at, UTC) and the record's own timestamp.
    events  - lifecycle events (fault, anomaly, health, alert, ...)
              maintained by database.event_tracker.EventTracker.

It never touches the runtime training dataset (400 records) or any
trained model. All timestamps are stored as ISO-8601 UTC strings in
one fixed format so that string ordering equals time ordering.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any, Dict, Iterable, List, Optional


SENSOR_FIELDS = (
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

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "runtime_history.db"


# ============================================================
# TIME HELPERS
# ============================================================

def to_utc(value: Any) -> Optional[datetime]:
    """Convert a datetime or ISO string to an aware UTC datetime."""

    if value is None or value == "":
        return None

    if isinstance(value, str):
        text = value.strip()

        if text.endswith("Z"):
            text = text[:-1] + "+00:00"

        value = datetime.fromisoformat(text)

    if not isinstance(value, datetime):
        raise TypeError("Expected a datetime or ISO-8601 string.")

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def to_utc_iso(value: Any) -> Optional[str]:
    """Return the canonical stored timestamp format."""

    dt = to_utc(value)

    if dt is None:
        return None

    return dt.isoformat(timespec="microseconds")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _json_default(value: Any):
    if isinstance(value, datetime):
        return to_utc_iso(value)

    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")

    if hasattr(value, "__dict__"):
        return {
            key: item
            for key, item in value.__dict__.items()
            if not key.startswith("_")
        }

    return str(value)


def _dumps(value: Any) -> str:
    return json.dumps(value, default=_json_default)


def _loads(value: Optional[str]) -> Any:
    if value is None or value == "":
        return None

    return json.loads(value)


# ============================================================
# STORE
# ============================================================

class HistoryStore:
    """SQLite-backed runtime history (cycles + lifecycle events)."""

    def __init__(self, path: Optional[str] = None):

        if path is None:
            path = os.environ.get(
                "MALE_UAV_HISTORY_DB",
                str(DEFAULT_DB_PATH),
            )

        self.path = str(path)
        self._lock = RLock()
        self._conn = sqlite3.connect(
            self.path,
            check_same_thread=False,
        )
        self._conn.row_factory = sqlite3.Row
        self._create_schema()

    # --------------------------------------------------------
    # Schema
    # --------------------------------------------------------

    def _create_schema(self) -> None:

        sensor_columns = ",\n".join(
            f"    {name} REAL" for name in SENSOR_FIELDS
        )

        with self._lock, self._conn:

            self._conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS cycles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    processed_at TEXT NOT NULL,
                    source_timestamp TEXT,
                    source TEXT,
                    engine_id TEXT,
                    mission_id TEXT,
                {sensor_columns},
                    altitude REAL,
                    throttle_position REAL,
                    ambient_temperature REAL,
                    operating_condition TEXT,
                    actual_fault TEXT,
                    health_index REAL,
                    health_status TEXT,
                    is_anomaly INTEGER,
                    anomaly_score REAL,
                    predicted_fault TEXT,
                    fault_confidence REAL,
                    degradation_level TEXT,
                    trend_direction TEXT,
                    rul_steps REAL,
                    rul_category TEXT,
                    rul_confidence REAL,
                    maintenance_priority TEXT,
                    maintenance_action TEXT,
                    telemetry_json TEXT,
                    analysis_json TEXT
                )
                """
            )

            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_cycles_time "
                "ON cycles (processed_at)"
            )

            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    event_key TEXT NOT NULL,
                    type TEXT,
                    engine_id TEXT,
                    mission_id TEXT,
                    severity TEXT,
                    peak_severity TEXT,
                    start_time TEXT NOT NULL,
                    last_observed_time TEXT NOT NULL,
                    end_time TEXT,
                    observation_count INTEGER NOT NULL,
                    is_active INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    close_reason TEXT,
                    acknowledged_at TEXT,
                    completed_at TEXT,
                    resolution_status TEXT,
                    resolution_updated_at TEXT,
                    note TEXT,
                    source TEXT,
                    details_json TEXT
                )
                """
            )

            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_cat "
                "ON events (category, is_active, start_time)"
            )

    # --------------------------------------------------------
    # Cycles
    # --------------------------------------------------------

    def add_cycle(self, row: Dict[str, Any]) -> int:
        """Insert one processed cycle. Returns the row id."""

        data = dict(row)

        data["processed_at"] = to_utc_iso(data["processed_at"])
        data["source_timestamp"] = to_utc_iso(
            data.get("source_timestamp")
        )

        for key in ("telemetry_json", "analysis_json"):
            if key in data and not isinstance(data[key], str):
                data[key] = _dumps(data[key])

        if "is_anomaly" in data and data["is_anomaly"] is not None:
            data["is_anomaly"] = 1 if data["is_anomaly"] else 0

        columns = ", ".join(data.keys())
        placeholders = ", ".join("?" for _ in data)

        with self._lock, self._conn:
            cursor = self._conn.execute(
                f"INSERT INTO cycles ({columns}) VALUES ({placeholders})",
                list(data.values()),
            )

            return int(cursor.lastrowid)

    @staticmethod
    def _time_filter(
        column: str,
        start: Any,
        end: Any,
        engine_id: Optional[str],
        clauses: List[str],
        params: List[Any],
    ) -> None:

        if start is not None:
            clauses.append(f"{column} >= ?")
            params.append(to_utc_iso(start))

        if end is not None:
            clauses.append(f"{column} <= ?")
            params.append(to_utc_iso(end))

        if engine_id:
            clauses.append("engine_id = ?")
            params.append(engine_id)

    def _cycle_row(self, row: sqlite3.Row, include_analysis: bool) -> Dict[str, Any]:

        item = dict(row)

        item["telemetry"] = _loads(item.pop("telemetry_json", None))

        analysis = _loads(item.pop("analysis_json", None))

        if include_analysis:
            item["analysis"] = analysis

        if item.get("is_anomaly") is not None:
            item["is_anomaly"] = bool(item["is_anomaly"])

        return item

    def get_cycles(
        self,
        start: Any = None,
        end: Any = None,
        engine_id: Optional[str] = None,
        limit: int = 500,
        order: str = "desc",
        include_analysis: bool = False,
    ) -> List[Dict[str, Any]]:

        clauses: List[str] = []
        params: List[Any] = []

        self._time_filter("processed_at", start, end, engine_id, clauses, params)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        direction = "ASC" if str(order).lower() == "asc" else "DESC"

        sql = (
            f"SELECT * FROM cycles {where} "
            f"ORDER BY processed_at {direction}, id {direction} "
            f"LIMIT ?"
        )

        with self._lock:
            rows = self._conn.execute(sql, [*params, int(limit)]).fetchall()

        return [self._cycle_row(row, include_analysis) for row in rows]

    def iter_cycles_asc(
        self,
        start: Any = None,
        end: Any = None,
        engine_id: Optional[str] = None,
        columns: Iterable[str] = ("*",),
    ) -> List[Dict[str, Any]]:
        """All matching cycles, oldest first (selected columns only)."""

        clauses: List[str] = []
        params: List[Any] = []

        self._time_filter("processed_at", start, end, engine_id, clauses, params)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        sql = (
            f"SELECT {', '.join(columns)} FROM cycles {where} "
            f"ORDER BY processed_at ASC, id ASC"
        )

        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()

        return [dict(row) for row in rows]

    def count_cycles(
        self,
        start: Any = None,
        end: Any = None,
        engine_id: Optional[str] = None,
    ) -> Dict[str, Any]:

        clauses: List[str] = []
        params: List[Any] = []

        self._time_filter("processed_at", start, end, engine_id, clauses, params)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        sql = (
            "SELECT COUNT(*) AS total, "
            "SUM(CASE WHEN is_anomaly = 1 THEN 1 ELSE 0 END) AS anomalies, "
            "MIN(processed_at) AS first_processed_at, "
            "MAX(processed_at) AS last_processed_at "
            f"FROM cycles {where}"
        )

        with self._lock:
            row = self._conn.execute(sql, params).fetchone()

        result = dict(row)
        result["total"] = int(result["total"] or 0)
        result["anomalies"] = int(result["anomalies"] or 0)

        return result

    def telemetry_stats(
        self,
        start: Any = None,
        end: Any = None,
        engine_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Min / max / average / sample count for each sensor."""

        clauses: List[str] = []
        params: List[Any] = []

        self._time_filter("processed_at", start, end, engine_id, clauses, params)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        parts = []

        for name in SENSOR_FIELDS:
            parts.append(
                f"MIN({name}) AS {name}__min, "
                f"MAX({name}) AS {name}__max, "
                f"AVG({name}) AS {name}__avg, "
                f"COUNT({name}) AS {name}__count"
            )

        sql = (
            f"SELECT COUNT(*) AS samples, "
            f"MIN(processed_at) AS first_processed_at, "
            f"MAX(processed_at) AS last_processed_at, "
            f"{', '.join(parts)} FROM cycles {where}"
        )

        with self._lock:
            row = dict(self._conn.execute(sql, params).fetchone())

        sensors = {}

        for name in SENSOR_FIELDS:
            sensors[name] = {
                "min": row[f"{name}__min"],
                "max": row[f"{name}__max"],
                "avg": row[f"{name}__avg"],
                "count": int(row[f"{name}__count"] or 0),
            }

        return {
            "samples": int(row["samples"] or 0),
            "first_processed_at": row["first_processed_at"],
            "last_processed_at": row["last_processed_at"],
            "sensors": sensors,
        }

    # --------------------------------------------------------
    # Events
    # --------------------------------------------------------

    _EVENT_COLUMNS = (
        "event_id",
        "category",
        "event_key",
        "type",
        "engine_id",
        "mission_id",
        "severity",
        "peak_severity",
        "start_time",
        "last_observed_time",
        "end_time",
        "observation_count",
        "is_active",
        "status",
        "close_reason",
        "acknowledged_at",
        "completed_at",
        "resolution_status",
        "resolution_updated_at",
        "note",
        "source",
        "details_json",
    )

    def save_event(self, event: Dict[str, Any]) -> None:
        """Insert or replace one event (the tracker owns the logic)."""

        data = {key: event.get(key) for key in self._EVENT_COLUMNS}

        data["details_json"] = _dumps(event.get("details") or {})
        data["is_active"] = 1 if event.get("is_active") else 0

        for key in (
            "start_time",
            "last_observed_time",
            "end_time",
            "acknowledged_at",
            "completed_at",
            "resolution_updated_at",
        ):
            data[key] = to_utc_iso(data.get(key))

        columns = ", ".join(data.keys())
        placeholders = ", ".join("?" for _ in data)

        with self._lock, self._conn:
            self._conn.execute(
                f"INSERT OR REPLACE INTO events ({columns}) "
                f"VALUES ({placeholders})",
                list(data.values()),
            )

    @staticmethod
    def _event_row(row: sqlite3.Row) -> Dict[str, Any]:

        item = dict(row)
        item["details"] = _loads(item.pop("details_json", None)) or {}
        item["is_active"] = bool(item["is_active"])

        return item

    def get_event(self, event_id: str) -> Optional[Dict[str, Any]]:

        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM events WHERE event_id = ?",
                [event_id],
            ).fetchone()

        return self._event_row(row) if row else None

    def get_events(
        self,
        category: Optional[str] = None,
        active: Optional[bool] = None,
        start: Any = None,
        end: Any = None,
        engine_id: Optional[str] = None,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        """
        Events overlapping [start, end] (by start / last observed
        time), newest first.
        """

        clauses: List[str] = []
        params: List[Any] = []

        if category:
            categories = [c.strip() for c in category.split(",") if c.strip()]
            clauses.append(
                f"category IN ({', '.join('?' for _ in categories)})"
            )
            params.extend(categories)

        if active is not None:
            clauses.append("is_active = ?")
            params.append(1 if active else 0)

        if start is not None:
            clauses.append("last_observed_time >= ?")
            params.append(to_utc_iso(start))

        if end is not None:
            clauses.append("start_time <= ?")
            params.append(to_utc_iso(end))

        if engine_id:
            clauses.append("engine_id = ?")
            params.append(engine_id)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM events {where} "
                f"ORDER BY start_time DESC LIMIT ?",
                [*params, int(limit)],
            ).fetchall()

        return [self._event_row(row) for row in rows]

    def get_active_events(self) -> List[Dict[str, Any]]:

        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM events WHERE is_active = 1"
            ).fetchall()

        return [self._event_row(row) for row in rows]

    def event_summary(self) -> Dict[str, Any]:

        with self._lock:
            rows = self._conn.execute(
                "SELECT category, "
                "SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) AS active, "
                "SUM(CASE WHEN is_active = 1 AND acknowledged_at IS NULL "
                "THEN 1 ELSE 0 END) AS unacknowledged, "
                "COUNT(*) AS total "
                "FROM events GROUP BY category"
            ).fetchall()

        return {
            row["category"]: {
                "active": int(row["active"] or 0),
                "unacknowledged": int(row["unacknowledged"] or 0),
                "total": int(row["total"] or 0),
            }
            for row in rows
        }

    def close(self) -> None:
        with self._lock:
            self._conn.close()
