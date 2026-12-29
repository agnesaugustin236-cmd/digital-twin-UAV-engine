"""
Authentication endpoints (/api/auth).

The session token is set as an HttpOnly, SameSite=Strict cookie and is
never readable by page scripts. State-changing requests must also send
the CSRF token returned by /login and /me in the X-CSRF-Token header.
"""

from __future__ import annotations

import os
from datetime import timedelta
from typing import Any, Dict
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.auth import permissions as perms
from backend.auth.context import (
    SESSION_COOKIE, Principal, audit, get_access_store, get_principal,
)
from backend.auth.security import (
    burn_password_check, csrf_token, hash_password, new_token,
    password_problems, token_digest, verify_password,
)
from backend.auth.settings_registry import get_setting
from database.access_store import now_iso
from database.history_store import to_utc, to_utc_iso, utc_now

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

GENERIC_FAILURE = "Sign-in failed. Check the username and password, or try again later."


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


def _cookie_secure(request: Request) -> bool:
    return request.url.scheme == "https" or os.environ.get("MALE_UAV_COOKIE_SECURE") == "1"


def me_payload(principal: Principal) -> Dict[str, Any]:
    store = get_access_store()
    scope = principal.scope()
    engines = []
    if principal.can("assets.read"):
        if scope is None:
            engines = store.all("SELECT engine_code, uav_code, model, status FROM engines ORDER BY engine_code")
        elif scope.engines:
            marks = ",".join("?" for _ in scope.engines)
            engines = store.all(
                f"SELECT engine_code, uav_code, model, status FROM engines "
                f"WHERE engine_code IN ({marks}) ORDER BY engine_code",
                tuple(scope.engines),
            )
            known = {e["engine_code"] for e in engines}
            engines += [{"engine_code": code, "uav_code": None, "model": None, "status": "UNREGISTERED"}
                        for code in sorted(scope.engines - known)]
    unread = store.scalar(
        "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read_at IS NULL", (principal.id,)
    ) if principal.kind == "session" else 0
    return {
        "user": {k: principal.user.get(k) for k in (
            "id", "username", "full_name", "email", "role", "must_change_password", "last_login_at",
        )},
        "role": principal.role,
        "role_label": perms.ROLE_LABELS.get(principal.role, principal.role),
        "permissions": sorted(principal.permissions),
        "pages": perms.pages_for(principal.role),
        "scoped": principal.scoped,
        "scope": scope.as_dict() if scope is not None else None,
        "engines": engines,
        "unread_notifications": unread,
        "csrf_token": csrf_token(store.secret(), principal.session_digest)
        if principal.session_digest else None,
    }


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response):
    store = get_access_store()
    username = body.username.strip().lower()
    user = store.one("SELECT * FROM users WHERE username = ?", (username,))
    attempted = {"id": None, "username": username, "role": None}

    if user is None:
        burn_password_check(body.password)
        audit(request, None, "auth.login", outcome="failed", actor=attempted,
              target_type="user", details={"reason": "unknown_user"})
        raise HTTPException(status_code=401, detail=GENERIC_FAILURE)

    actor = {"id": user["id"], "username": user["username"], "role": user["role"]}
    now = utc_now()

    if user["locked_until"] and to_utc(user["locked_until"]) > now:
        burn_password_check(body.password)
        audit(request, None, "auth.login", outcome="denied", actor=actor,
              target_type="user", target_id=user["id"], details={"reason": "locked"})
        raise HTTPException(status_code=401, detail=GENERIC_FAILURE)

    if not verify_password(body.password, user["password_hash"]):
        threshold = int(get_setting(store, "security.lockout_threshold"))
        count = int(user["failed_login_count"]) + 1
        changes: Dict[str, Any] = {"failed_login_count": count}
        reason = "bad_password"
        if count >= threshold:
            minutes = int(get_setting(store, "security.lockout_minutes"))
            changes = {"failed_login_count": 0,
                       "locked_until": to_utc_iso(now + timedelta(minutes=minutes))}
            reason = "bad_password_locked"
        store.update("users", "id", user["id"], changes)
        audit(request, None, "auth.login", outcome="failed", actor=actor,
              target_type="user", target_id=user["id"], details={"reason": reason})
        raise HTTPException(status_code=401, detail=GENERIC_FAILURE)

    if not user["is_active"]:
        audit(request, None, "auth.login", outcome="denied", actor=actor,
              target_type="user", target_id=user["id"], details={"reason": "disabled"})
        raise HTTPException(status_code=401, detail=GENERIC_FAILURE)

    token = new_token()
    hours = int(get_setting(store, "security.session_absolute_hours"))
    session_id = str(uuid4())
    stamp = now_iso()
    with store.transaction() as tx:
        store.insert("sessions", {
            "id": session_id, "user_id": user["id"], "token_hash": token_digest(token),
            "created_at": stamp, "last_seen_at": stamp,
            "expires_at": to_utc_iso(now + timedelta(hours=hours)),
            "revoked_at": None, "revoked_reason": None,
            "ip": request.client.host if request.client else None,
            "user_agent": (request.headers.get("user-agent") or "")[:300],
        }, conn=tx)
        store.update("users", "id", user["id"], {
            "failed_login_count": 0, "locked_until": None, "last_login_at": stamp,
        }, conn=tx)
        store.audit("auth.login", actor=actor, target_type="user", target_id=user["id"],
                    details={"session_id": session_id},
                    ip=request.client.host if request.client else None,
                    user_agent=request.headers.get("user-agent"), conn=tx)

    response.set_cookie(
        SESSION_COOKIE, token, max_age=hours * 3600, httponly=True,
        samesite="strict", secure=_cookie_secure(request), path="/",
    )
    fresh = store.one("SELECT * FROM users WHERE id = ?", (user["id"],))
    principal = Principal(
        user=fresh, kind="session", permissions=perms.permissions_for(fresh["role"]),
        session_id=session_id, session_digest=token_digest(token),
    )
    request.state.principal = principal
    return {"success": True, **me_payload(principal)}


@router.get("/me")
def me(principal: Principal = Depends(get_principal)):
    return {"success": True, **me_payload(principal)}


@router.get("/permissions")
def permission_matrix(principal: Principal = Depends(get_principal)):
    return {
        "success": True,
        "roles": [{"role": r, "label": perms.ROLE_LABELS[r]} for r in perms.ROLES],
        "permissions": perms.P,
        "matrix": perms.matrix(),
        "scoped_roles": sorted(perms.SCOPED_ROLES),
        "manageable_roles": {k: sorted(v) for k, v in perms.MANAGEABLE_ROLES.items()},
    }


@router.post("/logout")
def logout(request: Request, response: Response, principal: Principal = Depends(get_principal)):
    store = get_access_store()
    if principal.session_id:
        store.update("sessions", "id", principal.session_id,
                     {"revoked_at": now_iso(), "revoked_reason": "logout"})
    audit(request, principal, "auth.logout", target_type="session", target_id=principal.session_id)
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="strict",
                           secure=_cookie_secure(request), httponly=True)
    return {"success": True}


@router.post("/change-password")
def change_password(body: PasswordChangeRequest, request: Request,
                    principal: Principal = Depends(get_principal)):
    if principal.kind != "session":
        raise HTTPException(status_code=400, detail="Not available for API keys.")
    store = get_access_store()
    user = store.one("SELECT * FROM users WHERE id = ?", (principal.id,))
    if not verify_password(body.current_password, user["password_hash"]):
        audit(request, principal, "auth.password.change", outcome="failed",
              target_type="user", target_id=principal.id, details={"reason": "bad_current_password"})
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    problems = password_problems(
        body.new_password, user["username"],
        int(get_setting(store, "security.password_min_length")),
    )
    if body.new_password == body.current_password:
        problems.append("New password must differ from the current password.")
    if problems:
        raise HTTPException(status_code=400, detail=" ".join(problems))

    stamp = now_iso()
    with store.transaction() as tx:
        store.update("users", "id", principal.id, {
            "password_hash": hash_password(body.new_password),
            "must_change_password": 0, "password_changed_at": stamp,
            "updated_at": stamp, "updated_by": principal.id,
        }, conn=tx)
        tx.execute(
            "UPDATE sessions SET revoked_at = ?, revoked_reason = 'password_changed' "
            "WHERE user_id = ? AND revoked_at IS NULL AND id != ?",
            (stamp, principal.id, principal.session_id),
        )
        store.audit("auth.password.change", actor=principal.actor(), target_type="user",
                    target_id=principal.id, ip=request.client.host if request.client else None,
                    user_agent=request.headers.get("user-agent"), conn=tx)
    principal.user["must_change_password"] = 0
    return {"success": True, **me_payload(principal)}
