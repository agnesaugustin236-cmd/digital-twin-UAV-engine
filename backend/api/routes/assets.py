"""
UAV / engine / mission registry and user assignments (/api/engine).

engine_code and mission_code are the identifiers that appear in
telemetry (engine_id / mission_id). Records are never deleted: UAVs and
engines are retired, missions cancelled, assignments revoked.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.auth import permissions as perms
from backend.auth.context import Principal, deny, get_access_store, require
from backend.api.routes.notify import notify_users
from database.access_store import now_iso
from database.history_store import to_utc, to_utc_iso

router = APIRouter(prefix="/api/engine", tags=["Assets & Assignments"])

CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
ASSET_STATUSES = ("ACTIVE", "MAINTENANCE", "INACTIVE", "RETIRED")
MISSION_STATUSES = ("PLANNED", "ACTIVE", "COMPLETED", "CANCELLED")
SCOPE_TABLES = {"uav": ("uavs", "uav_code"), "engine": ("engines", "engine_code"),
                "mission": ("missions", "mission_code")}


def _audit(tx, request, principal, action, target_type, target_id, details):
    get_access_store().audit(
        action, actor=principal.actor(), target_type=target_type, target_id=target_id,
        details=details, ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), conn=tx)


def _code(value: str, label: str) -> str:
    value = (value or "").strip()
    if not CODE_RE.match(value):
        raise HTTPException(status_code=400, detail=f"Invalid {label}.")
    return value


def _time(value: Optional[str], label: str) -> Optional[str]:
    if not value:
        return None
    try:
        return to_utc_iso(to_utc(value))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail=f"Invalid {label}: expected ISO-8601.")


def _scope_filter(principal: Principal, attr: str, column: str):
    scope = principal.scope()
    if scope is None:
        return "", []
    codes = sorted(getattr(scope, attr))
    if not codes:
        return "WHERE 1 = 0", []
    return f"WHERE {column} IN ({','.join('?' for _ in codes)})", codes


# ================================================================== registry

class UavIn(BaseModel):
    uav_code: str = Field(max_length=64)
    name: str = Field(min_length=1, max_length=120)
    model: Optional[str] = Field(default=None, max_length=120)
    status: str = "ACTIVE"


class UavPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    model: Optional[str] = Field(default=None, max_length=120)
    status: Optional[str] = None


class EngineIn(BaseModel):
    engine_code: str = Field(max_length=64)
    uav_code: Optional[str] = Field(default=None, max_length=64)
    model: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    status: str = "ACTIVE"


class EnginePatch(BaseModel):
    uav_code: Optional[str] = Field(default=None, max_length=64)
    model: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    status: Optional[str] = None


class MissionIn(BaseModel):
    mission_code: str = Field(max_length=64)
    name: str = Field(min_length=1, max_length=120)
    uav_code: Optional[str] = Field(default=None, max_length=64)
    status: str = "PLANNED"
    planned_start: Optional[str] = None
    planned_end: Optional[str] = None


class MissionPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    uav_code: Optional[str] = Field(default=None, max_length=64)
    status: Optional[str] = None
    planned_start: Optional[str] = None
    planned_end: Optional[str] = None


def _require_uav(store, code: Optional[str]) -> Optional[str]:
    if not code:
        return None
    if store.one("SELECT 1 FROM uavs WHERE uav_code = ?", (code,)) is None:
        raise HTTPException(status_code=400, detail=f"UAV {code} is not registered.")
    return code


def _create(request, principal, table, key, values, action):
    store = get_access_store()
    if store.one(f"SELECT 1 FROM {table} WHERE {key} = ?", (values[key],)):
        raise HTTPException(status_code=409, detail=f"{values[key]} already exists.")
    stamp = now_iso()
    row = {"id": str(uuid4()), **values, "created_by": principal.id, "created_at": stamp,
           "updated_by": principal.id, "updated_at": stamp}
    with store.transaction() as tx:
        store.insert(table, row, conn=tx)
        _audit(tx, request, principal, action, table[:-1], values[key], {"after": values})
    return store.one(f"SELECT * FROM {table} WHERE {key} = ?", (values[key],))


def _patch(request, principal, table, key, code, changes, action):
    store = get_access_store()
    current = store.one(f"SELECT * FROM {table} WHERE {key} = ?", (code,))
    if current is None:
        raise HTTPException(status_code=404, detail=f"{code} not found.")
    changes = {k: v for k, v in changes.items() if v is not None}
    if not changes:
        raise HTTPException(status_code=400, detail="Nothing to change.")
    before = {k: current[k] for k in changes}
    with store.transaction() as tx:
        store.update(table, key, code, {**changes, "updated_by": principal.id,
                                        "updated_at": now_iso()}, conn=tx)
        _audit(tx, request, principal, action, table[:-1], code, {"before": before, "after": changes})
    return store.one(f"SELECT * FROM {table} WHERE {key} = ?", (code,))


@router.get("/uavs")
def list_uavs(principal: Principal = Depends(require("assets.read"))):
    where, params = _scope_filter(principal, "uavs", "uav_code")
    return {"success": True, "uavs": get_access_store().all(
        f"SELECT * FROM uavs {where} ORDER BY uav_code", params)}


@router.post("/uavs")
def create_uav(body: UavIn, request: Request,
               principal: Principal = Depends(require("assets.registry.manage"))):
    if body.status not in ASSET_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status.")
    uav = _create(request, principal, "uavs", "uav_code", {
        "uav_code": _code(body.uav_code, "UAV code"), "name": body.name.strip(),
        "model": body.model, "status": body.status}, "asset.uav.create")
    return {"success": True, "uav": uav}


@router.patch("/uavs/{uav_code}")
def update_uav(uav_code: str, body: UavPatch, request: Request,
               principal: Principal = Depends(require("assets.registry.manage"))):
    if body.status and body.status not in ASSET_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status.")
    return {"success": True, "uav": _patch(request, principal, "uavs", "uav_code", uav_code,
                                           body.model_dump(), "asset.uav.update")}


@router.get("/engines")
def list_engines(principal: Principal = Depends(require("assets.read"))):
    where, params = _scope_filter(principal, "engines", "engine_code")
    return {"success": True, "engines": get_access_store().all(
        f"SELECT * FROM engines {where} ORDER BY engine_code", params)}


@router.post("/engines")
def create_engine(body: EngineIn, request: Request,
                  principal: Principal = Depends(require("assets.registry.manage"))):
    store = get_access_store()
    if body.status not in ASSET_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status.")
    engine = _create(request, principal, "engines", "engine_code", {
        "engine_code": _code(body.engine_code, "engine code"),
        "uav_code": _require_uav(store, body.uav_code), "model": body.model,
        "serial_number": body.serial_number, "status": body.status}, "asset.engine.create")
    return {"success": True, "engine": engine}


@router.patch("/engines/{engine_code}")
def update_engine(engine_code: str, body: EnginePatch, request: Request,
                  principal: Principal = Depends(require("assets.registry.manage"))):
    if body.status and body.status not in ASSET_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status.")
    changes = body.model_dump()
    if changes.get("uav_code"):
        _require_uav(get_access_store(), changes["uav_code"])
    return {"success": True, "engine": _patch(request, principal, "engines", "engine_code",
                                              engine_code, changes, "asset.engine.update")}


@router.get("/missions")
def list_missions(principal: Principal = Depends(require("assets.read"))):
    where, params = _scope_filter(principal, "missions", "mission_code")
    return {"success": True, "missions": get_access_store().all(
        f"SELECT * FROM missions {where} ORDER BY mission_code", params)}


@router.post("/missions")
def create_mission(body: MissionIn, request: Request,
                   principal: Principal = Depends(require("missions.manage"))):
    store = get_access_store()
    if body.status not in MISSION_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status.")
    mission = _create(request, principal, "missions", "mission_code", {
        "mission_code": _code(body.mission_code, "mission code"), "name": body.name.strip(),
        "uav_code": _require_uav(store, body.uav_code), "status": body.status,
        "planned_start": _time(body.planned_start, "planned_start"),
        "planned_end": _time(body.planned_end, "planned_end")}, "asset.mission.create")
    return {"success": True, "mission": mission}


@router.patch("/missions/{mission_code}")
def update_mission(mission_code: str, body: MissionPatch, request: Request,
                   principal: Principal = Depends(require("missions.manage"))):
    if body.status and body.status not in MISSION_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status.")
    changes = body.model_dump()
    if changes.get("uav_code"):
        _require_uav(get_access_store(), changes["uav_code"])
    changes["planned_start"] = _time(changes.get("planned_start"), "planned_start")
    changes["planned_end"] = _time(changes.get("planned_end"), "planned_end")
    return {"success": True, "mission": _patch(request, principal, "missions", "mission_code",
                                               mission_code, changes, "asset.mission.update")}


@router.get("/assets/observed")
def observed_identifiers(principal: Principal = Depends(require("assets.registry.manage",
                                                                 "missions.manage"))):
    """Engine / mission IDs present in processed telemetry, with registration status."""
    from backend.history_recorder import get_recorder
    history = get_recorder().store
    with history._lock:
        rows = history._conn.execute(
            "SELECT engine_id, mission_id, COUNT(*) AS cycles, MIN(processed_at) AS first_seen, "
            "MAX(processed_at) AS last_seen FROM cycles GROUP BY engine_id, mission_id"
        ).fetchall()
    store = get_access_store()
    engines = {r["engine_code"] for r in store.all("SELECT engine_code FROM engines")}
    missions = {r["mission_code"] for r in store.all("SELECT mission_code FROM missions")}
    return {"success": True, "observed": [{
        **dict(row), "engine_registered": row["engine_id"] in engines,
        "mission_registered": row["mission_id"] in missions} for row in rows]}


# ================================================================== assignments

class AssignmentIn(BaseModel):
    user_id: str
    scope_type: str
    scope_code: str = Field(max_length=64)
    note: Optional[str] = Field(default=None, max_length=300)


@router.get("/assignments")
def list_assignments(user_id: Optional[str] = None, include_revoked: bool = False,
                     principal: Principal = Depends(require("assignments.manage",
                                                            "assignments.technician",
                                                            "users.read"))):
    clauses, params = [], []
    if user_id:
        clauses.append("a.user_id = ?")
        params.append(user_id)
    if not include_revoked:
        clauses.append("a.revoked_at IS NULL")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = get_access_store().all(
        "SELECT a.*, u.username, u.full_name, u.role, g.username AS granted_by_username, "
        "r.username AS revoked_by_username FROM assignments a JOIN users u ON u.id = a.user_id "
        "LEFT JOIN users g ON g.id = a.granted_by LEFT JOIN users r ON r.id = a.revoked_by "
        f"{where} ORDER BY a.granted_at DESC", params)
    return {"success": True, "assignments": rows}


@router.post("/assignments")
def create_assignment(body: AssignmentIn, request: Request,
                      principal: Principal = Depends(require("assignments.manage",
                                                             "assignments.technician"))):
    store = get_access_store()
    if body.scope_type not in SCOPE_TABLES:
        raise HTTPException(status_code=400, detail="scope_type must be uav, engine or mission.")
    user = store.one("SELECT * FROM users WHERE id = ?", (body.user_id,))
    if user is None or not user["is_active"]:
        raise HTTPException(status_code=404, detail="Active user not found.")
    if user["role"] not in perms.SCOPED_ROLES:
        raise HTTPException(status_code=400,
                            detail="Assignments apply to Technicians and UAV Operators only.")
    if not principal.can("assignments.manage"):
        if user["role"] != perms.TECHNICIAN or body.scope_type != "engine":
            raise deny(request, principal, "Maintenance Managers may only assign technicians to engines.")
    table, column = SCOPE_TABLES[body.scope_type]
    code = body.scope_code.strip()
    if store.one(f"SELECT 1 FROM {table} WHERE {column} = ?", (code,)) is None:
        raise HTTPException(status_code=400, detail=f"{body.scope_type} {code} is not registered.")
    if store.one("SELECT 1 FROM assignments WHERE user_id = ? AND scope_type = ? AND scope_code = ? "
                 "AND revoked_at IS NULL", (user["id"], body.scope_type, code)):
        raise HTTPException(status_code=409, detail="Assignment already active.")
    assignment_id = str(uuid4())
    with store.transaction() as tx:
        store.insert("assignments", {
            "id": assignment_id, "user_id": user["id"], "scope_type": body.scope_type,
            "scope_code": code, "note": body.note, "granted_by": principal.id,
            "granted_at": now_iso(), "revoked_by": None, "revoked_at": None}, conn=tx)
        _audit(tx, request, principal, "assignment.grant", "assignment", assignment_id, {
            "user": user["username"], "scope_type": body.scope_type, "scope_code": code})
        notify_users(tx, [user["id"]], "assignment", f"Assigned to {body.scope_type} {code}",
                     body.note, "assignment", assignment_id)
    return {"success": True, "assignment": store.one("SELECT * FROM assignments WHERE id = ?",
                                                     (assignment_id,))}


@router.post("/assignments/{assignment_id}/revoke")
def revoke_assignment(assignment_id: str, request: Request,
                      principal: Principal = Depends(require("assignments.manage",
                                                             "assignments.technician"))):
    store = get_access_store()
    row = store.one("SELECT a.*, u.role, u.username FROM assignments a JOIN users u ON u.id = a.user_id "
                    "WHERE a.id = ?", (assignment_id,))
    if row is None:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if row["revoked_at"]:
        raise HTTPException(status_code=400, detail="Assignment already revoked.")
    if not principal.can("assignments.manage") and (
            row["role"] != perms.TECHNICIAN or row["scope_type"] != "engine"):
        raise deny(request, principal, "Maintenance Managers may only revoke technician engine assignments.")
    with store.transaction() as tx:
        store.update("assignments", "id", assignment_id,
                     {"revoked_at": now_iso(), "revoked_by": principal.id}, conn=tx)
        _audit(tx, request, principal, "assignment.revoke", "assignment", assignment_id, {
            "user": row["username"], "scope_type": row["scope_type"], "scope_code": row["scope_code"]})
    return {"success": True}
