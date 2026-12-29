"""
User & role management, ingestion API keys, server settings and the
audit log (all under /api/engine).

Privilege-escalation rules (enforced here, not in the UI):
    * An actor can only create / edit / disable / reset / re-role users
      whose current AND new role are in MANAGEABLE_ROLES[actor role].
      ADMIN therefore can never create or grant ADMIN, SUPER_ADMIN or
      AUDITOR.
    * Nobody can change their own role or disable themselves.
    * The last active SUPER_ADMIN cannot be demoted or disabled.
    * Role change, disable and password reset end the user's sessions.
"""

from __future__ import annotations

import csv
import io
import json
import re
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.auth import permissions as perms
from backend.auth.context import Principal, audit, deny, get_access_store, require
from backend.auth.security import generate_temporary_password, hash_password, new_api_key, token_digest
from backend.auth.settings_registry import SETTINGS, get_setting, validate
from backend.api.routes.notify import notify_users
from database.access_store import now_iso
from database.history_store import to_utc, to_utc_iso

router = APIRouter(prefix="/api/engine", tags=["Users, Settings & Audit"])

USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,39}$")
PUBLIC_USER_FIELDS = (
    "id", "username", "full_name", "email", "role", "is_active",
    "must_change_password", "locked_until", "last_login_at",
    "password_changed_at", "created_at", "created_by", "updated_at", "updated_by",
)


def _public(user: Dict[str, Any]) -> Dict[str, Any]:
    item = {k: user.get(k) for k in PUBLIC_USER_FIELDS}
    item["is_active"] = bool(item["is_active"])
    item["must_change_password"] = bool(item["must_change_password"])
    item["role_label"] = perms.ROLE_LABELS.get(item["role"], item["role"])
    return item


def _get_user(user_id: str) -> Dict[str, Any]:
    user = get_access_store().one("SELECT * FROM users WHERE id = ?", (user_id,))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return user


def _check_manage(request: Request, principal: Principal, target_role: str, what: str) -> None:
    if not perms.can_manage(principal.role, target_role):
        raise deny(request, principal, f"{principal.role} cannot {what} {target_role} accounts.")


def _active_super_admins(exclude: Optional[str] = None) -> int:
    return int(get_access_store().scalar(
        "SELECT COUNT(*) FROM users WHERE role = ? AND is_active = 1 AND id != ?",
        (perms.SUPER_ADMIN, exclude or ""),
    ))


def _revoke_sessions(tx, user_id: str, reason: str) -> int:
    cursor = tx.execute(
        "UPDATE sessions SET revoked_at = ?, revoked_reason = ? WHERE user_id = ? AND revoked_at IS NULL",
        (now_iso(), reason, user_id),
    )
    return cursor.rowcount


def _audit_tx(tx, request: Request, principal: Principal, action: str, target_id: str,
              details: Dict[str, Any], target_type: str = "user") -> None:
    get_access_store().audit(
        action, actor=principal.actor(), target_type=target_type, target_id=target_id,
        details=details, ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), conn=tx,
    )


# ================================================================== users

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    full_name: str = Field(min_length=1, max_length=120)
    email: Optional[str] = Field(default=None, max_length=200)
    role: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    email: Optional[str] = Field(default=None, max_length=200)


class RoleChange(BaseModel):
    role: str
    reason: Optional[str] = Field(default=None, max_length=500)


class Reason(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


@router.get("/users")
def list_users(role: Optional[str] = None, active: Optional[bool] = None,
               principal: Principal = Depends(require("users.read"))):
    store = get_access_store()
    clauses, params = [], []
    if role:
        clauses.append("role = ?")
        params.append(role)
    if active is not None:
        clauses.append("is_active = ?")
        params.append(1 if active else 0)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    users = store.all(f"SELECT * FROM users {where} ORDER BY role, username", params)
    sessions = {r["user_id"]: r["n"] for r in store.all(
        "SELECT user_id, COUNT(*) AS n FROM sessions WHERE revoked_at IS NULL AND expires_at > ? GROUP BY user_id",
        (now_iso(),),
    )}
    out = []
    for user in users:
        item = _public(user)
        item["active_sessions"] = sessions.get(user["id"], 0)
        item["manageable"] = perms.can_manage(principal.role, user["role"]) and user["id"] != principal.id
        out.append(item)
    return {
        "success": True, "count": len(out), "users": out,
        "assignable_roles": sorted(perms.MANAGEABLE_ROLES.get(principal.role, ())),
        "can_manage": principal.can("users.manage"),
    }


@router.post("/users")
def create_user(body: UserCreate, request: Request,
                principal: Principal = Depends(require("users.manage"))):
    store = get_access_store()
    username = body.username.strip().lower()
    if body.role not in perms.ROLES:
        raise HTTPException(status_code=400, detail="Unknown role.")
    _check_manage(request, principal, body.role, "create")
    if not USERNAME_RE.match(username):
        raise HTTPException(status_code=400, detail="Username: 3-40 characters a-z, 0-9, '.', '_' or '-'.")
    if store.one("SELECT id FROM users WHERE username = ?", (username,)):
        raise HTTPException(status_code=409, detail="Username already exists.")

    temporary = generate_temporary_password()
    stamp = now_iso()
    user_id = str(uuid4())
    with store.transaction() as tx:
        store.insert("users", {
            "id": user_id, "username": username, "full_name": body.full_name.strip(),
            "email": (body.email or "").strip() or None, "role": body.role,
            "password_hash": hash_password(temporary), "is_active": 1,
            "must_change_password": 1, "failed_login_count": 0, "locked_until": None,
            "last_login_at": None, "password_changed_at": None,
            "created_at": stamp, "created_by": principal.id,
            "updated_at": stamp, "updated_by": principal.id,
        }, conn=tx)
        store.insert("role_history", {
            "user_id": user_id, "old_role": None, "new_role": body.role,
            "changed_by": principal.id, "changed_at": stamp, "reason": "account created",
        }, conn=tx)
        _audit_tx(tx, request, principal, "user.create", user_id,
                  {"username": username, "role": body.role})
    user = _public(store.one("SELECT * FROM users WHERE id = ?", (user_id,)))
    return {"success": True, "user": user, "temporary_password": temporary,
            "note": "Shown once. The user must change it at first sign-in."}


@router.get("/users/{user_id}")
def get_user(user_id: str, principal: Principal = Depends(require("users.read"))):
    store = get_access_store()
    user = _get_user(user_id)
    history = store.all(
        "SELECT r.*, u.username AS changed_by_username FROM role_history r "
        "LEFT JOIN users u ON u.id = r.changed_by WHERE r.user_id = ? ORDER BY r.id DESC", (user_id,))
    assignments = store.all(
        "SELECT * FROM assignments WHERE user_id = ? ORDER BY granted_at DESC", (user_id,))
    sessions = store.all(
        "SELECT id, created_at, last_seen_at, expires_at, revoked_at, revoked_reason, ip, user_agent "
        "FROM sessions WHERE user_id = ? ORDER BY created_at DESC LIMIT 20", (user_id,))
    return {"success": True, "user": _public(user), "role_history": history,
            "assignments": assignments, "sessions": sessions,
            "manageable": perms.can_manage(principal.role, user["role"]) and user_id != principal.id}


@router.patch("/users/{user_id}")
def update_user(user_id: str, body: UserUpdate, request: Request,
                principal: Principal = Depends(require("users.manage"))):
    store = get_access_store()
    user = _get_user(user_id)
    _check_manage(request, principal, user["role"], "edit")
    changes = {}
    if body.full_name is not None:
        changes["full_name"] = body.full_name.strip()
    if body.email is not None:
        changes["email"] = body.email.strip() or None
    if not changes:
        raise HTTPException(status_code=400, detail="Nothing to change.")
    before = {k: user[k] for k in changes}
    with store.transaction() as tx:
        store.update("users", "id", user_id, {**changes, "updated_at": now_iso(),
                                               "updated_by": principal.id}, conn=tx)
        _audit_tx(tx, request, principal, "user.update", user_id, {"before": before, "after": changes})
    return {"success": True, "user": _public(_get_user(user_id))}


@router.post("/users/{user_id}/role")
def change_role(user_id: str, body: RoleChange, request: Request,
                principal: Principal = Depends(require("users.manage"))):
    store = get_access_store()
    user = _get_user(user_id)
    if body.role not in perms.ROLES:
        raise HTTPException(status_code=400, detail="Unknown role.")
    if user_id == principal.id:
        raise deny(request, principal, "You cannot change your own role.")
    _check_manage(request, principal, user["role"], "change the role of")
    _check_manage(request, principal, body.role, "grant")
    if body.role == user["role"]:
        raise HTTPException(status_code=400, detail="User already has this role.")
    if user["role"] == perms.SUPER_ADMIN and user["is_active"] and _active_super_admins(user_id) == 0:
        raise HTTPException(status_code=409, detail="The last active Super Admin cannot be demoted.")
    stamp = now_iso()
    with store.transaction() as tx:
        store.update("users", "id", user_id, {"role": body.role, "updated_at": stamp,
                                               "updated_by": principal.id}, conn=tx)
        store.insert("role_history", {
            "user_id": user_id, "old_role": user["role"], "new_role": body.role,
            "changed_by": principal.id, "changed_at": stamp, "reason": body.reason,
        }, conn=tx)
        revoked = _revoke_sessions(tx, user_id, "role_changed")
        _audit_tx(tx, request, principal, "user.role.change", user_id, {
            "old_role": user["role"], "new_role": body.role, "reason": body.reason,
            "sessions_revoked": revoked,
        })
        notify_users(tx, [user_id], "role_changed", "Your role was changed",
                     f"{perms.ROLE_LABELS[user['role']]} -> {perms.ROLE_LABELS[body.role]}",
                     "user", user_id)
    return {"success": True, "user": _public(_get_user(user_id))}


@router.post("/users/{user_id}/disable")
def disable_user(user_id: str, body: Reason, request: Request,
                 principal: Principal = Depends(require("users.manage"))):
    store = get_access_store()
    user = _get_user(user_id)
    if user_id == principal.id:
        raise deny(request, principal, "You cannot disable your own account.")
    _check_manage(request, principal, user["role"], "disable")
    if not user["is_active"]:
        raise HTTPException(status_code=400, detail="User is already disabled.")
    if user["role"] == perms.SUPER_ADMIN and _active_super_admins(user_id) == 0:
        raise HTTPException(status_code=409, detail="The last active Super Admin cannot be disabled.")
    with store.transaction() as tx:
        store.update("users", "id", user_id, {"is_active": 0, "updated_at": now_iso(),
                                               "updated_by": principal.id}, conn=tx)
        revoked = _revoke_sessions(tx, user_id, "user_disabled")
        _audit_tx(tx, request, principal, "user.disable", user_id,
                  {"reason": body.reason, "sessions_revoked": revoked})
    return {"success": True, "user": _public(_get_user(user_id))}


@router.post("/users/{user_id}/enable")
def enable_user(user_id: str, body: Reason, request: Request,
                principal: Principal = Depends(require("users.manage"))):
    store = get_access_store()
    user = _get_user(user_id)
    _check_manage(request, principal, user["role"], "enable")
    if user["is_active"]:
        raise HTTPException(status_code=400, detail="User is already active.")
    with store.transaction() as tx:
        store.update("users", "id", user_id, {
            "is_active": 1, "failed_login_count": 0, "locked_until": None,
            "updated_at": now_iso(), "updated_by": principal.id}, conn=tx)
        _audit_tx(tx, request, principal, "user.enable", user_id, {"reason": body.reason})
    return {"success": True, "user": _public(_get_user(user_id))}


@router.post("/users/{user_id}/reset-password")
def reset_password(user_id: str, request: Request,
                   principal: Principal = Depends(require("users.manage"))):
    store = get_access_store()
    user = _get_user(user_id)
    if user_id == principal.id:
        raise HTTPException(status_code=400, detail="Use Change password for your own account.")
    _check_manage(request, principal, user["role"], "reset the password of")
    temporary = generate_temporary_password()
    stamp = now_iso()
    with store.transaction() as tx:
        store.update("users", "id", user_id, {
            "password_hash": hash_password(temporary), "must_change_password": 1,
            "failed_login_count": 0, "locked_until": None,
            "updated_at": stamp, "updated_by": principal.id}, conn=tx)
        revoked = _revoke_sessions(tx, user_id, "password_reset")
        _audit_tx(tx, request, principal, "user.password.reset", user_id,
                  {"sessions_revoked": revoked})
    return {"success": True, "temporary_password": temporary,
            "note": "Shown once. The user must change it at next sign-in."}


@router.post("/users/{user_id}/revoke-sessions")
def revoke_sessions(user_id: str, request: Request,
                    principal: Principal = Depends(require("users.manage"))):
    store = get_access_store()
    user = _get_user(user_id)
    if user_id != principal.id:
        _check_manage(request, principal, user["role"], "end sessions of")
    with store.transaction() as tx:
        revoked = _revoke_sessions(tx, user_id, "revoked_by_admin")
        _audit_tx(tx, request, principal, "user.sessions.revoke", user_id,
                  {"sessions_revoked": revoked})
    return {"success": True, "sessions_revoked": revoked}


# ================================================================== API keys

class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@router.get("/api-keys")
def list_api_keys(principal: Principal = Depends(require("apikeys.manage"))):
    keys = get_access_store().all(
        "SELECT k.id, k.name, k.prefix, k.created_at, k.last_used_at, k.revoked_at, "
        "c.username AS created_by, r.username AS revoked_by FROM api_keys k "
        "LEFT JOIN users c ON c.id = k.created_by LEFT JOIN users r ON r.id = k.revoked_by "
        "ORDER BY k.created_at DESC")
    return {"success": True, "api_keys": keys}


@router.post("/api-keys")
def create_api_key(body: ApiKeyCreate, request: Request,
                   principal: Principal = Depends(require("apikeys.manage"))):
    store = get_access_store()
    key, prefix = new_api_key()
    key_id = str(uuid4())
    with store.transaction() as tx:
        store.insert("api_keys", {
            "id": key_id, "name": body.name.strip(), "prefix": prefix,
            "key_hash": token_digest(key), "created_by": principal.id,
            "created_at": now_iso(), "last_used_at": None,
            "revoked_by": None, "revoked_at": None}, conn=tx)
        _audit_tx(tx, request, principal, "apikey.create", key_id,
                  {"name": body.name, "prefix": prefix}, target_type="api_key")
    return {"success": True, "id": key_id, "api_key": key, "prefix": prefix,
            "permissions": sorted(perms.permissions_for(perms.SERVICE)),
            "note": "Shown once. Send it in the X-API-Key header."}


@router.post("/api-keys/{key_id}/revoke")
def revoke_api_key(key_id: str, request: Request,
                   principal: Principal = Depends(require("apikeys.manage"))):
    store = get_access_store()
    row = store.one("SELECT * FROM api_keys WHERE id = ?", (key_id,))
    if row is None:
        raise HTTPException(status_code=404, detail="API key not found.")
    if row["revoked_at"]:
        raise HTTPException(status_code=400, detail="API key already revoked.")
    with store.transaction() as tx:
        store.update("api_keys", "id", key_id, {"revoked_at": now_iso(),
                                                 "revoked_by": principal.id}, conn=tx)
        _audit_tx(tx, request, principal, "apikey.revoke", key_id,
                  {"prefix": row["prefix"]}, target_type="api_key")
    return {"success": True}


# ================================================================== settings

class SettingUpdate(BaseModel):
    value: Any


@router.get("/settings")
def list_settings(principal: Principal = Depends(require("settings.read"))):
    store = get_access_store()
    stored = {r["key"]: r for r in store.all(
        "SELECT s.*, u.username AS updated_by_username FROM system_settings s "
        "LEFT JOIN users u ON u.id = s.updated_by")}
    items = []
    for key, spec in SETTINGS.items():
        row = stored.get(key)
        writable = principal.can(f"settings.{spec['category']}.write")
        items.append({
            "key": key, **{k: v for k, v in spec.items()},
            "value": get_setting(store, key), "is_default": row is None,
            "updated_by": row["updated_by_username"] if row else None,
            "updated_at": row["updated_at"] if row else None,
            "writable": writable,
        })
    history = store.all(
        "SELECT h.*, u.username AS changed_by_username FROM settings_history h "
        "LEFT JOIN users u ON u.id = h.changed_by ORDER BY h.id DESC LIMIT 50")
    return {"success": True, "settings": items, "history": history}


@router.put("/settings/{key}")
def update_setting(key: str, body: SettingUpdate, request: Request,
                   principal: Principal = Depends(require("settings.system.write",
                                                          "settings.operational.write"))):
    store = get_access_store()
    spec = SETTINGS.get(key)
    if spec is None:
        raise HTTPException(status_code=404, detail="Unknown setting.")
    if not principal.can(f"settings.{spec['category']}.write"):
        raise deny(request, principal, f"Role {principal.role} cannot change {spec['category']} settings.")
    try:
        value = validate(key, body.value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    old = get_setting(store, key)
    stamp = now_iso()
    with store.transaction() as tx:
        tx.execute(
            "INSERT INTO system_settings (key, value_json, updated_by, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, "
            "updated_by = excluded.updated_by, updated_at = excluded.updated_at",
            (key, json.dumps(value), principal.id, stamp))
        store.insert("settings_history", {
            "key": key, "old_value_json": json.dumps(old), "new_value_json": json.dumps(value),
            "changed_by": principal.id, "changed_at": stamp}, conn=tx)
        _audit_tx(tx, request, principal, "settings.update", key,
                  {"old": old, "new": value}, target_type="setting")
    return {"success": True, "key": key, "value": value}


# ================================================================== audit log

def _audit_query(actor, action, outcome, target_type, target_id, start, end):
    clauses, params = [], []
    if actor:
        clauses.append("actor_username = ?")
        params.append(actor.strip().lower())
    if action:
        clauses.append("action LIKE ?")
        params.append(action.strip() + "%")
    if outcome:
        clauses.append("outcome = ?")
        params.append(outcome)
    if target_type:
        clauses.append("target_type = ?")
        params.append(target_type)
    if target_id:
        clauses.append("target_id = ?")
        params.append(target_id)
    if start:
        clauses.append("at >= ?")
        params.append(to_utc_iso(to_utc(start)))
    if end:
        clauses.append("at <= ?")
        params.append(to_utc_iso(to_utc(end)))
    return (f"WHERE {' AND '.join(clauses)}" if clauses else ""), params


@router.get("/audit-log")
def get_audit_log(actor: Optional[str] = None, action: Optional[str] = None,
                  outcome: Optional[str] = None, target_type: Optional[str] = None,
                  target_id: Optional[str] = None, start: Optional[str] = None,
                  end: Optional[str] = None, before_id: Optional[int] = None,
                  limit: int = Query(default=100, ge=1, le=1000),
                  principal: Principal = Depends(require("audit.read"))):
    try:
        where, params = _audit_query(actor, action, outcome, target_type, target_id, start, end)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid start/end timestamp.")
    if before_id:
        where = (where + " AND " if where else "WHERE ") + "id < ?"
        params.append(before_id)
    store = get_access_store()
    rows = store.all(f"SELECT * FROM audit_log {where} ORDER BY id DESC LIMIT ?", params + [limit])
    for row in rows:
        row["details"] = json.loads(row.pop("details_json")) if row.get("details_json") else None
    total = store.scalar(f"SELECT COUNT(*) FROM audit_log {where}", params)
    return {"success": True, "count": len(rows), "total": total, "entries": rows}


@router.get("/audit-log/verify")
def verify_audit_log(request: Request, principal: Principal = Depends(require("audit.read"))):
    result = get_access_store().verify_audit_chain()
    audit(request, principal, "audit.verify", target_type="audit_log", details=result)
    return {"success": True, **result}


@router.get("/audit-log/export.csv")
def export_audit_log(request: Request, actor: Optional[str] = None, action: Optional[str] = None,
                     outcome: Optional[str] = None, start: Optional[str] = None,
                     end: Optional[str] = None,
                     principal: Principal = Depends(require("audit.read"))):
    where, params = _audit_query(actor, action, outcome, None, None, start, end)
    rows = get_access_store().all(f"SELECT * FROM audit_log {where} ORDER BY id", params)
    buffer = io.StringIO()
    columns = ["id", "at", "actor_username", "actor_role", "action", "target_type",
               "target_id", "outcome", "details_json", "ip", "prev_hash", "entry_hash"]
    writer = csv.writer(buffer)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row.get(c) for c in columns])
    audit(request, principal, "audit.export", target_type="audit_log",
          details={"rows": len(rows)})
    return Response(content=buffer.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="audit_log.csv"'})
