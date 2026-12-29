"""
Operator observations, escalations to Admin, and notifications
(/api/engine).

Observations are append-only. Escalation status changes append to
escalation_history. Notifications combine stored workflow notifications
with monitoring alerts derived live from active backend events in the
caller's scope (nothing is copied or invented).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.auth import permissions as perms
from backend.auth.context import Principal, deny, get_access_store, require
from backend.auth.settings_registry import SEVERITIES, get_setting
from backend.api.routes.notify import notify_roles, notify_users
from database.access_store import now_iso

router = APIRouter(prefix="/api/engine", tags=["Operations & Notifications"])

ESCALATION_FLOW = {
    "OPEN": {"ACKNOWLEDGED", "IN_REVIEW", "RESOLVED", "DISMISSED"},
    "ACKNOWLEDGED": {"IN_REVIEW", "RESOLVED", "DISMISSED"},
    "IN_REVIEW": {"RESOLVED", "DISMISSED"},
}


def _audit(tx, request, principal, action, target_type, target_id, details):
    get_access_store().audit(
        action, actor=principal.actor(), target_type=target_type, target_id=target_id,
        details=details, ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), conn=tx)


def _check_refs(request: Request, principal: Principal, uav: Optional[str],
                engine: Optional[str], mission: Optional[str], event_id: Optional[str]):
    if not (uav or engine or mission):
        raise HTTPException(status_code=400, detail="Give a UAV, engine or mission.")
    store = get_access_store()
    for code, table, column in ((uav, "uavs", "uav_code"), (engine, "engines", "engine_code"),
                                (mission, "missions", "mission_code")):
        if code and store.one(f"SELECT 1 FROM {table} WHERE {column} = ?", (code,)) is None:
            raise HTTPException(status_code=400, detail=f"{code} is not registered.")
    scope = principal.scope()
    if scope is not None:
        if (uav and uav not in scope.uavs) or (engine and engine not in scope.engines) or (
                mission and mission not in scope.missions):
            raise deny(request, principal, "You can only report on your assigned UAVs, engines and missions.")
    if event_id:
        from backend.history_recorder import get_recorder
        event = get_recorder().store.get_event(event_id)
        if event is None:
            raise HTTPException(status_code=400, detail="linked_event_id does not exist.")
        if scope is not None and event.get("engine_id") not in scope.engines:
            raise deny(request, principal, "Linked event is outside your assignments.")


def _severity(value: str) -> str:
    value = (value or "").upper()
    if value not in SEVERITIES:
        raise HTTPException(status_code=400, detail=f"severity must be one of {', '.join(SEVERITIES)}.")
    return value


# ================================================================== observations

class ObservationIn(BaseModel):
    uav_code: Optional[str] = Field(default=None, max_length=64)
    engine_code: Optional[str] = Field(default=None, max_length=64)
    mission_code: Optional[str] = Field(default=None, max_length=64)
    severity: str = "INFO"
    text: str = Field(min_length=1, max_length=4000)
    linked_event_id: Optional[str] = Field(default=None, max_length=64)


@router.post("/observations")
def create_observation(body: ObservationIn, request: Request,
                       principal: Principal = Depends(require("observations.create"))):
    _check_refs(request, principal, body.uav_code, body.engine_code, body.mission_code,
                body.linked_event_id)
    store = get_access_store()
    obs_id = str(uuid4())
    with store.transaction() as tx:
        store.insert("observations", {
            "id": obs_id, "created_by": principal.id, "created_at": now_iso(),
            "uav_code": body.uav_code, "engine_code": body.engine_code,
            "mission_code": body.mission_code, "severity": _severity(body.severity),
            "text": body.text, "linked_event_id": body.linked_event_id}, conn=tx)
        _audit(tx, request, principal, "observation.create", "observation", obs_id,
               {"severity": body.severity, "engine": body.engine_code, "mission": body.mission_code})
    return {"success": True, "observation": store.one("SELECT * FROM observations WHERE id = ?", (obs_id,))}


@router.get("/observations")
def list_observations(limit: int = Query(default=200, ge=1, le=1000),
                      principal: Principal = Depends(require("observations.create",
                                                             "observations.read.all"))):
    where, params = ("", []) if principal.can("observations.read.all") else (
        "WHERE o.created_by = ?", [principal.id])
    rows = get_access_store().all(
        "SELECT o.*, u.username AS created_by_username FROM observations o "
        f"JOIN users u ON u.id = o.created_by {where} ORDER BY o.created_at DESC LIMIT ?",
        params + [limit])
    return {"success": True, "observations": rows}


# ================================================================== escalations

class EscalationIn(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=1, max_length=4000)
    severity: str = "HIGH"
    observation_id: Optional[str] = Field(default=None, max_length=64)
    linked_event_id: Optional[str] = Field(default=None, max_length=64)
    uav_code: Optional[str] = Field(default=None, max_length=64)
    engine_code: Optional[str] = Field(default=None, max_length=64)
    mission_code: Optional[str] = Field(default=None, max_length=64)


class EscalationStatusIn(BaseModel):
    status: str
    comment: Optional[str] = Field(default=None, max_length=2000)


def _can_read_all_escalations(principal: Principal) -> bool:
    return principal.can("escalations.read.all") or principal.can("escalations.manage")


@router.post("/escalations")
def create_escalation(body: EscalationIn, request: Request,
                      principal: Principal = Depends(require("escalations.create"))):
    store = get_access_store()
    if body.observation_id:
        obs = store.one("SELECT * FROM observations WHERE id = ?", (body.observation_id,))
        if obs is None or (obs["created_by"] != principal.id and not principal.can("observations.read.all")):
            raise HTTPException(status_code=400, detail="observation_id not found.")
    _check_refs(request, principal, body.uav_code, body.engine_code, body.mission_code,
                body.linked_event_id)
    esc_id = str(uuid4())
    stamp = now_iso()
    severity = _severity(body.severity)
    with store.transaction() as tx:
        store.insert("escalations", {
            "id": esc_id, "created_by": principal.id, "created_at": stamp,
            "observation_id": body.observation_id, "linked_event_id": body.linked_event_id,
            "uav_code": body.uav_code, "engine_code": body.engine_code,
            "mission_code": body.mission_code, "title": body.title, "description": body.description,
            "severity": severity, "status": "OPEN", "updated_at": stamp}, conn=tx)
        tx.execute(
            "INSERT INTO escalation_history (escalation_id, at, actor_id, actor_username, actor_role, "
            "from_status, to_status, comment) VALUES (?, ?, ?, ?, ?, NULL, 'OPEN', ?)",
            (esc_id, stamp, principal.id, principal.username, principal.role, "escalated"))
        _audit(tx, request, principal, "escalation.create", "escalation", esc_id,
               {"severity": severity, "title": body.title})
        notify_roles(tx, [perms.ADMIN, perms.SUPER_ADMIN], "escalation",
                     f"Escalation ({severity}): {body.title}", body.description[:300],
                     "escalation", esc_id, exclude=principal.id)
    return {"success": True, "escalation": store.one("SELECT * FROM escalations WHERE id = ?", (esc_id,))}


@router.get("/escalations")
def list_escalations(status: Optional[str] = None,
                     principal: Principal = Depends(require("escalations.create", "escalations.manage",
                                                            "escalations.read.all"))):
    clauses, params = [], []
    if not _can_read_all_escalations(principal):
        clauses.append("e.created_by = ?")
        params.append(principal.id)
    if status:
        clauses.append("e.status = ?")
        params.append(status.upper())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = get_access_store().all(
        "SELECT e.*, u.username AS created_by_username FROM escalations e "
        f"JOIN users u ON u.id = e.created_by {where} ORDER BY e.created_at DESC", params)
    return {"success": True, "escalations": rows, "can_manage": principal.can("escalations.manage")}


@router.get("/escalations/{esc_id}")
def get_escalation(esc_id: str, request: Request,
                   principal: Principal = Depends(require("escalations.create", "escalations.manage",
                                                          "escalations.read.all"))):
    store = get_access_store()
    row = store.one("SELECT * FROM escalations WHERE id = ?", (esc_id,))
    if row is None:
        raise HTTPException(status_code=404, detail="Escalation not found.")
    if not _can_read_all_escalations(principal) and row["created_by"] != principal.id:
        raise deny(request, principal, "You do not have access to this escalation.")
    history = store.all("SELECT * FROM escalation_history WHERE escalation_id = ? ORDER BY id", (esc_id,))
    return {"success": True, "escalation": row, "history": history}


@router.post("/escalations/{esc_id}/status")
def update_escalation(esc_id: str, body: EscalationStatusIn, request: Request,
                      principal: Principal = Depends(require("escalations.manage"))):
    store = get_access_store()
    row = store.one("SELECT * FROM escalations WHERE id = ?", (esc_id,))
    if row is None:
        raise HTTPException(status_code=404, detail="Escalation not found.")
    target = body.status.upper()
    if target not in ESCALATION_FLOW.get(row["status"], set()):
        raise HTTPException(status_code=409, detail=f"Cannot move from {row['status']} to {target}.")
    stamp = now_iso()
    with store.transaction() as tx:
        store.update("escalations", "id", esc_id, {"status": target, "updated_at": stamp}, conn=tx)
        tx.execute(
            "INSERT INTO escalation_history (escalation_id, at, actor_id, actor_username, actor_role, "
            "from_status, to_status, comment) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (esc_id, stamp, principal.id, principal.username, principal.role, row["status"], target,
             body.comment))
        _audit(tx, request, principal, "escalation.status", "escalation", esc_id,
               {"from": row["status"], "to": target, "comment": body.comment})
        notify_users(tx, [row["created_by"]], "escalation_update",
                     f"Escalation '{row['title']}' is {target}", body.comment, "escalation", esc_id)
    return {"success": True}


# ================================================================== notifications

def _monitoring_alerts(principal: Principal) -> List[Dict[str, Any]]:
    if not principal.can("events.read"):
        return []
    from backend.history_recorder import get_recorder
    from database.event_tracker import present_event, severity_rank
    minimum = severity_rank(get_setting(get_access_store(), "operations.notify_min_severity"))
    scope = principal.scope()
    out = []
    for event in get_recorder().store.get_events(active=True, limit=500):
        if severity_rank(event.get("severity")) < minimum:
            continue
        if scope is not None and event.get("engine_id") not in scope.engines:
            continue
        if principal.role == perms.UAV_OPERATOR and event.get("category") not in perms.OPERATOR_EVENT_CATEGORIES:
            continue
        item = present_event(event)
        out.append({k: item.get(k) for k in (
            "event_id", "category", "type", "severity", "engine_id", "mission_id",
            "start_time", "last_observed_time", "status")})
    return out


@router.get("/notifications")
def list_notifications(unread_only: bool = False, limit: int = Query(default=100, ge=1, le=500),
                       principal: Principal = Depends(require("notifications.read"))):
    where = "WHERE user_id = ?" + (" AND read_at IS NULL" if unread_only else "")
    store = get_access_store()
    rows = store.all(f"SELECT * FROM notifications {where} ORDER BY created_at DESC LIMIT ?",
                     [principal.id, limit])
    unread = store.scalar("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read_at IS NULL",
                          (principal.id,))
    monitoring = _monitoring_alerts(principal)
    return {"success": True, "notifications": rows, "unread": unread,
            "monitoring_alerts": monitoring,
            "monitoring_basis": "active backend events at or above the configured minimum severity"}


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: str, principal: Principal = Depends(require("notifications.read"))):
    store = get_access_store()
    row = store.one("SELECT * FROM notifications WHERE id = ? AND user_id = ?",
                    (notification_id, principal.id))
    if row is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    if row["read_at"] is None:
        store.update("notifications", "id", notification_id, {"read_at": now_iso()})
    return {"success": True}


@router.post("/notifications/read-all")
def mark_all_read(principal: Principal = Depends(require("notifications.read"))):
    store = get_access_store()
    with store.transaction() as tx:
        count = tx.execute("UPDATE notifications SET read_at = ? WHERE user_id = ? AND read_at IS NULL",
                           (now_iso(), principal.id)).rowcount
    return {"success": True, "marked": count}
