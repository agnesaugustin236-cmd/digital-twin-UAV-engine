"""
History, events, reports and configuration endpoints.

All data returned here was recorded by backend.history_recorder from
telemetry actually processed by the Digital Twin pipeline. Nothing is
generated. Times are ISO-8601 UTC; event times use processed_at.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel

from backend.history_recorder import get_recorder, to_plain
from database.event_tracker import SEVERITY_ORDER, present_event
from database.history_store import SENSOR_FIELDS, to_utc, to_utc_iso, utc_now


router = APIRouter(
    prefix="/api/engine",
    tags=["History, Events & Reports"],
)


HEALTH_ORDER = ("HEALTHY", "DEGRADED", "WARNING", "CRITICAL")
DEGRADATION_ORDER = ("NONE", "LOW", "MODERATE", "HIGH", "CRITICAL")
EVENT_CATEGORIES = (
    "fault", "actual_fault", "anomaly", "health", "degradation",
    "alert", "maintenance", "cyber",
)


# ============================================================
# HELPERS
# ============================================================

def _store():
    return get_recorder().store


def _parse_time(value: Optional[str], name: str):
    if value is None or value == "":
        return None
    try:
        return to_utc(value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {name}: expected ISO-8601 timestamp.",
        ) from exc


def _transitions(
    column: str,
    order: tuple,
    start,
    end,
    engine_id: Optional[str],
    limit: int,
) -> List[Dict[str, Any]]:
    """Value changes between consecutive processed cycles."""

    rows = _store().iter_cycles_asc(
        start=start,
        end=end,
        engine_id=engine_id,
        columns=(
            "processed_at", "engine_id", "mission_id",
            column, "health_index",
        ),
    )

    previous: Dict[tuple, Any] = {}
    changes: List[Dict[str, Any]] = []

    for row in rows:
        key = (row["engine_id"], row["mission_id"])
        value = row[column]

        if value is None:
            continue

        before = previous.get(key)

        if before is not None and before != value:
            try:
                direction = (
                    "deterioration"
                    if order.index(value) > order.index(before)
                    else "recovery"
                )
            except ValueError:
                direction = "change"

            changes.append({
                "time": row["processed_at"],
                "engine_id": row["engine_id"],
                "mission_id": row["mission_id"],
                "from": before,
                "to": value,
                "direction": direction,
                "health_index": row["health_index"],
            })

        previous[key] = value

    changes.reverse()
    return changes[:limit]


def _fault_evaluation(start, end, engine_id) -> Dict[str, Any]:

    rows = _store().iter_cycles_asc(
        start=start,
        end=end,
        engine_id=engine_id,
        columns=(
            "processed_at", "mission_id", "actual_fault",
            "predicted_fault", "fault_confidence", "is_anomaly",
        ),
    )

    labelled = [
        row for row in rows
        if row["actual_fault"] is not None and row["predicted_fault"] is not None
    ]

    confusion: Dict[str, Dict[str, int]] = {}
    for row in labelled:
        actual = row["actual_fault"]
        predicted = row["predicted_fault"]
        confusion.setdefault(actual, {})
        confusion[actual][predicted] = confusion[actual].get(predicted, 0) + 1

    classes = sorted(
        set(confusion) | {p for r in confusion.values() for p in r}
    )

    per_class = []
    for name in classes:
        tp = confusion.get(name, {}).get(name, 0)
        support = sum(confusion.get(name, {}).values())
        predicted_total = sum(r.get(name, 0) for r in confusion.values())
        per_class.append({
            "class": name,
            "support": support,
            "true_positive": tp,
            "precision": round(tp / predicted_total, 4) if predicted_total else None,
            "recall": round(tp / support, 4) if support else None,
        })

    correct = sum(1 for r in labelled if r["actual_fault"] == r["predicted_fault"])

    recent = [
        {
            "time": r["processed_at"],
            "actual": r["actual_fault"],
            "predicted": r["predicted_fault"],
            "confidence": r["fault_confidence"],
            "is_anomaly": bool(r["is_anomaly"]) if r["is_anomaly"] is not None else None,
            "match": r["actual_fault"] == r["predicted_fault"],
        }
        for r in labelled[-200:]
    ]
    recent.reverse()

    training_replay = sum(1 for r in labelled if r["mission_id"] == "TRAINING")

    return {
        "labelled_records": len(labelled),
        "unlabelled_records": len(rows) - len(labelled),
        "accuracy": round(correct / len(labelled), 4) if labelled else None,
        "classes": classes,
        "confusion_matrix": confusion,
        "per_class": per_class,
        "recent": recent,
        "training_data_replay_records": training_replay,
        "note": (
            "Ground truth is the record's fault_label (or operating_condition "
            "'normal'). Records with mission_id TRAINING are replays of the "
            "runtime training dataset the models were trained on, so accuracy "
            "on them is optimistic."
            if training_replay
            else "Ground truth is the record's fault_label "
                 "(or operating_condition 'normal')."
        ),
    }


def _period_window(period: str, day: date, tz_offset_minutes: int):
    """
    Local calendar period -> UTC [start, end]. tz_offset_minutes uses the
    JavaScript convention (UTC - local, e.g. IST = -330).
    """

    if period == "daily":
        start_local = datetime(day.year, day.month, day.day)
        end_local = start_local + timedelta(days=1)
    elif period == "weekly":
        monday = day - timedelta(days=day.weekday())
        start_local = datetime(monday.year, monday.month, monday.day)
        end_local = start_local + timedelta(days=7)
    elif period == "monthly":
        start_local = datetime(day.year, day.month, 1)
        end_local = (
            datetime(day.year + 1, 1, 1)
            if day.month == 12
            else datetime(day.year, day.month + 1, 1)
        )
    else:
        raise HTTPException(status_code=400, detail="period must be daily, weekly or monthly.")

    offset = timedelta(minutes=tz_offset_minutes)
    start = (start_local + offset).replace(tzinfo=timezone.utc)
    end = (end_local + offset).replace(tzinfo=timezone.utc) - timedelta(microseconds=1)

    return start, end


def _plain(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(value)
    return value


# ============================================================
# CYCLE HISTORY
# ============================================================

@router.get("/history/cycles")
def get_history_cycles(
    start: Optional[str] = None,
    end: Optional[str] = None,
    engine_id: Optional[str] = None,
    limit: int = Query(default=500, ge=1, le=5000),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
    include_analysis: bool = False,
):
    start_dt = _parse_time(start, "start")
    end_dt = _parse_time(end, "end")

    cycles = _store().get_cycles(
        start=start_dt, end=end_dt, engine_id=engine_id,
        limit=limit, order=order, include_analysis=include_analysis,
    )

    return {
        "success": True,
        "time_basis": "processed_at (backend UTC processing time)",
        "count": len(cycles),
        "totals": _store().count_cycles(start=start_dt, end=end_dt, engine_id=engine_id),
        "cycles": cycles,
    }


@router.get("/telemetry/history")
def get_telemetry_history(
    start: Optional[str] = None,
    end: Optional[str] = None,
    engine_id: Optional[str] = None,
    limit: int = Query(default=500, ge=1, le=5000),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
):
    start_dt = _parse_time(start, "start")
    end_dt = _parse_time(end, "end")

    cycles = _store().get_cycles(
        start=start_dt, end=end_dt, engine_id=engine_id,
        limit=limit, order=order,
    )

    records = []
    for cycle in cycles:
        record = {
            "processed_at": cycle["processed_at"],
            "source_timestamp": cycle["source_timestamp"],
            "engine_id": cycle["engine_id"],
            "mission_id": cycle["mission_id"],
            "health_status": cycle["health_status"],
            "is_anomaly": cycle["is_anomaly"],
        }
        for name in SENSOR_FIELDS:
            record[name] = cycle[name]
        records.append(record)

    return {
        "success": True,
        "time_basis": "processed_at (backend UTC processing time)",
        "count": len(records),
        "total": _store().count_cycles(start=start_dt, end=end_dt, engine_id=engine_id)["total"],
        "records": records,
    }


@router.get("/telemetry/stats")
def get_telemetry_stats(
    start: Optional[str] = None,
    end: Optional[str] = None,
    engine_id: Optional[str] = None,
):
    stats = _store().telemetry_stats(
        start=_parse_time(start, "start"),
        end=_parse_time(end, "end"),
        engine_id=engine_id,
    )

    return {"success": True, **stats}


@router.get("/health/transitions")
def get_health_transitions(
    start: Optional[str] = None,
    end: Optional[str] = None,
    engine_id: Optional[str] = None,
    limit: int = Query(default=200, ge=1, le=2000),
):
    return {
        "success": True,
        "transitions": _transitions(
            "health_status", HEALTH_ORDER,
            _parse_time(start, "start"), _parse_time(end, "end"),
            engine_id, limit,
        ),
    }


@router.get("/degradation/transitions")
def get_degradation_transitions(
    start: Optional[str] = None,
    end: Optional[str] = None,
    engine_id: Optional[str] = None,
    limit: int = Query(default=200, ge=1, le=2000),
):
    return {
        "success": True,
        "transitions": _transitions(
            "degradation_level", DEGRADATION_ORDER,
            _parse_time(start, "start"), _parse_time(end, "end"),
            engine_id, limit,
        ),
    }


@router.get("/fault/evaluation")
def get_fault_evaluation(
    start: Optional[str] = None,
    end: Optional[str] = None,
    engine_id: Optional[str] = None,
):
    return {
        "success": True,
        **_fault_evaluation(
            _parse_time(start, "start"), _parse_time(end, "end"), engine_id
        ),
    }


# ============================================================
# EVENTS
# ============================================================

class EventActionRequest(BaseModel):
    action: str
    note: Optional[str] = None


@router.get("/events/summary")
def get_event_summary():
    summary = _store().event_summary()

    return {
        "success": True,
        "categories": {
            name: summary.get(name, {"active": 0, "unacknowledged": 0, "total": 0})
            for name in EVENT_CATEGORIES
        },
        "cycles": _store().count_cycles(),
        "server_time": to_utc_iso(utc_now()),
    }


@router.get("/events")
def get_events(
    category: Optional[str] = None,
    status: str = Query(default="all", pattern="^(all|active|closed)$"),
    start: Optional[str] = None,
    end: Optional[str] = None,
    engine_id: Optional[str] = None,
    limit: int = Query(default=200, ge=1, le=2000),
):
    active = {"all": None, "active": True, "closed": False}[status]

    events = _store().get_events(
        category=category,
        active=active,
        start=_parse_time(start, "start"),
        end=_parse_time(end, "end"),
        engine_id=engine_id,
        limit=limit,
    )

    return {
        "success": True,
        "time_basis": "processed_at (backend UTC processing time)",
        "count": len(events),
        "events": [present_event(event) for event in events],
    }


@router.get("/events/{event_id}")
def get_event(event_id: str):
    event = _store().get_event(event_id)

    if event is None:
        raise HTTPException(status_code=404, detail="Event not found.")

    return {"success": True, "event": present_event(event)}


@router.post("/events/{event_id}/action")
def apply_event_action(event_id: str, request: EventActionRequest):
    try:
        event = get_recorder().tracker.apply_action(
            event_id, request.action, utc_now(), note=request.note
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if event is None:
        raise HTTPException(status_code=404, detail="Event not found.")

    return {"success": True, "event": event}


# ============================================================
# REPORTS
# ============================================================

@router.get("/reports/summary")
def get_report_summary(
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    date_value: Optional[str] = Query(default=None, alias="date"),
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    engine_id: Optional[str] = None,
):
    if date_value:
        try:
            day = date.fromisoformat(date_value)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD.") from exc
    else:
        day = (utc_now() - timedelta(minutes=tz_offset_minutes)).date()

    start, end = _period_window(period, day, tz_offset_minutes)
    store = _store()

    coverage = store.count_cycles(start=start, end=end, engine_id=engine_id)

    rows = store.iter_cycles_asc(
        start=start, end=end, engine_id=engine_id,
        columns=(
            "processed_at", "health_index", "health_status",
            "degradation_level", "rul_steps", "rul_category",
            "maintenance_priority",
        ),
    )

    health_values = [r["health_index"] for r in rows if r["health_index"] is not None]
    status_counts: Dict[str, int] = {}
    priority_counts: Dict[str, int] = {}
    for r in rows:
        if r["health_status"]:
            status_counts[r["health_status"]] = status_counts.get(r["health_status"], 0) + 1
        if r["maintenance_priority"]:
            priority_counts[r["maintenance_priority"]] = (
                priority_counts.get(r["maintenance_priority"], 0) + 1
            )

    rul_values = [r["rul_steps"] for r in rows if r["rul_steps"] is not None]
    last = rows[-1] if rows else None

    events = [present_event(e) for e in store.get_events(
        start=start, end=end, engine_id=engine_id, limit=2000,
    )]

    by_category: Dict[str, Dict[str, Any]] = {}
    for event in events:
        bucket = by_category.setdefault(event["category"], {
            "total": 0, "active": 0, "by_type": {}, "by_severity": {},
            "total_duration_seconds": 0.0,
        })
        bucket["total"] += 1
        bucket["active"] += 1 if event["is_active"] else 0
        bucket["by_type"][event["type"] or "unknown"] = (
            bucket["by_type"].get(event["type"] or "unknown", 0) + 1
        )
        severity = event["peak_severity"] or "UNRATED"
        bucket["by_severity"][severity] = bucket["by_severity"].get(severity, 0) + 1
        bucket["total_duration_seconds"] += event["duration_seconds"] or 0.0

    maintenance_events = [e for e in events if e["category"] == "maintenance"]

    return {
        "success": True,
        "period": period,
        "date": day.isoformat(),
        "tz_offset_minutes": tz_offset_minutes,
        "window_start": to_utc_iso(start),
        "window_end": to_utc_iso(end),
        "coverage": coverage,
        "has_data": coverage["total"] > 0,
        "health": {
            "samples": len(health_values),
            "min": min(health_values) if health_values else None,
            "max": max(health_values) if health_values else None,
            "avg": sum(health_values) / len(health_values) if health_values else None,
            "last": last["health_index"] if last else None,
            "last_status": last["health_status"] if last else None,
            "status_distribution": status_counts,
        },
        "degradation": {
            "last_level": last["degradation_level"] if last else None,
        },
        "rul": {
            "last_steps": last["rul_steps"] if last else None,
            "last_category": last["rul_category"] if last else None,
            "min_steps": min(rul_values) if rul_values else None,
            "unit": "pipeline steps",
        },
        "telemetry": store.telemetry_stats(start=start, end=end, engine_id=engine_id),
        "events": by_category,
        "fault_evaluation": _fault_evaluation(start, end, engine_id),
        "maintenance": {
            "priority_distribution": priority_counts,
            "recommendations": len(maintenance_events),
            "completed": sum(1 for e in maintenance_events if e["completed_at"]),
            "pending": sum(
                1 for e in maintenance_events
                if e["is_active"] and not e["completed_at"]
            ),
        },
        "event_list": events[:300],
    }


@router.get("/reports/export.csv")
def export_csv(
    dataset: str = Query(default="telemetry", pattern="^(telemetry|cycles|events)$"),
    start: Optional[str] = None,
    end: Optional[str] = None,
    engine_id: Optional[str] = None,
    category: Optional[str] = None,
):
    start_dt = _parse_time(start, "start")
    end_dt = _parse_time(end, "end")
    store = _store()
    buffer = io.StringIO()

    if dataset == "events":
        events = [present_event(e) for e in store.get_events(
            category=category, start=start_dt, end=end_dt,
            engine_id=engine_id, limit=100000,
        )]
        fields = [
            "event_id", "category", "type", "engine_id", "mission_id",
            "severity", "peak_severity", "status", "is_active",
            "start_time", "last_observed_time", "end_time",
            "duration_seconds", "observation_count", "acknowledged_at",
            "completed_at", "resolution_status", "note", "details",
        ]
        writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for event in events:
            writer.writerow({**event, "details": json.dumps(event.get("details"))})
    else:
        rows = store.iter_cycles_asc(start=start_dt, end=end_dt, engine_id=engine_id)
        if dataset == "telemetry":
            fields = [
                "processed_at", "source_timestamp", "engine_id",
                "mission_id", *SENSOR_FIELDS,
            ]
        else:
            fields = [
                key for key in (rows[0].keys() if rows else [])
                if key not in ("telemetry_json", "analysis_json")
            ] or ["processed_at"]
        writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    filename = f"male_uav_{dataset}_{utc_now().strftime('%Y%m%dT%H%M%SZ')}.csv"

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ============================================================
# CONFIGURATION (read-only)
# ============================================================

@router.get("/config")
def get_configuration():
    from backend.api.routes import engine as engine_routes
    from digital_twin.engine.engine_spec import EngineSpecification

    recorder = get_recorder()
    spec = EngineSpecification()

    def model_info(component):
        getter = getattr(component, "get_model_info", None)
        try:
            return to_plain(_plain(getter())) if callable(getter) else None
        except Exception:  # pragma: no cover
            return None

    degradation = engine_routes.degradation_tracker
    rul = engine_routes.rul_estimator

    return {
        "success": True,
        "engine_specification": _plain(spec),
        "parameter_ranges": spec.get_parameter_ranges(),
        "health_status_bands": {
            "HEALTHY": ">= 90", "DEGRADED": "75 - 89.99",
            "WARNING": "50 - 74.99", "CRITICAL": "< 50",
        },
        "degradation_tracker": to_plain({
            key: value for key, value in vars(degradation).items()
            if not key.startswith("_") and isinstance(value, (int, float, str))
        }),
        "rul_estimator": to_plain({
            key: value for key, value in vars(rul).items()
            if not key.startswith("_") and isinstance(value, (int, float, str))
        }),
        "models": {
            "anomaly_detector": model_info(engine_routes.anomaly_detector),
            "fault_predictor": model_info(engine_routes.fault_predictor),
            "runtime_training_records": len(engine_routes.training_records),
            "runtime_training_classes": sorted(set(engine_routes.training_labels)),
        },
        "integrity_monitor": recorder.integrity_monitor.get_configuration(),
        "history": {
            "database": recorder.store.path,
            "cycles": recorder.store.count_cycles(),
            "time_basis": "processed_at (backend UTC processing time); "
                          "record timestamp kept as source_timestamp",
        },
        "severity_scale": list(SEVERITY_ORDER),
    }
