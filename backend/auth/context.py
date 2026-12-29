"""
Authentication, authorization and audit helpers shared by every route.

    get_principal   FastAPI dependency: resolves the caller from the
                    session cookie (or an ingestion API key), enforces
                    expiry, CSRF and forced password change.
    require(...)    dependency factory: 403 unless the caller's role has
                    one of the permissions. Denials are audited.
    Scope           the UAVs / engines / missions a scoped role
                    (TECHNICIAN, UAV_OPERATOR) may access.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import timedelta
from threading import Lock
from typing import Any, Dict, FrozenSet, Optional, Set

from fastapi import Depends, HTTPException, Request

from backend.auth import permissions as perms
from backend.auth.security import csrf_matches, token_digest
from backend.auth.settings_registry import get_setting
from database.access_store import AccessStore, now_iso
from database.history_store import to_utc, utc_now

SESSION_COOKIE = "male_uav_session"
CSRF_HEADER = "x-csrf-token"
API_KEY_HEADER = "x-api-key"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
PASSWORD_CHANGE_PATHS = {"/api/auth/me", "/api/auth/change-password", "/api/auth/logout"}

_store: Optional[AccessStore] = None
_store_lock = Lock()


def get_access_store() -> AccessStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = AccessStore()
        return _store


def set_access_store(store: Optional[AccessStore]) -> None:
    """Test hook: use a different store (e.g. a temporary file)."""
    global _store
    with _store_lock:
        _store = store


# ------------------------------------------------------------------ principal

@dataclass
class Scope:
    uavs: Set[str] = field(default_factory=set)
    engines: Set[str] = field(default_factory=set)
    missions: Set[str] = field(default_factory=set)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "uavs": sorted(self.uavs),
            "engines": sorted(self.engines),
            "missions": sorted(self.missions),
        }


@dataclass
class Principal:
    user: Dict[str, Any]
    kind: str                         # "session" | "api_key"
    permissions: FrozenSet[str]
    session_id: Optional[str] = None
    session_digest: Optional[str] = None
    _scope: Optional[Scope] = None

    @property
    def id(self) -> str:
        return self.user["id"]

    @property
    def role(self) -> str:
        return self.user["role"]

    @property
    def username(self) -> str:
        return self.user["username"]

    @property
    def scoped(self) -> bool:
        return self.role in perms.SCOPED_ROLES

    def can(self, permission: str) -> bool:
        return permission in self.permissions

    def actor(self) -> Dict[str, Any]:
        return {"id": self.id, "username": self.username, "role": self.role}

    def scope(self) -> Optional[Scope]:
        """None means unrestricted (unscoped role)."""
        if not self.scoped:
            return None
        if self._scope is None:
            self._scope = compute_scope(get_access_store(), self.id, self.role)
        return self._scope


def compute_scope(store: AccessStore, user_id: str, role: str) -> Scope:
    scope = Scope()
    for row in store.all(
        "SELECT scope_type, scope_code FROM assignments "
        "WHERE user_id = ? AND revoked_at IS NULL", (user_id,),
    ):
        getattr(scope, {"uav": "uavs", "engine": "engines", "mission": "missions"}[row["scope_type"]]).add(row["scope_code"])

    if scope.missions:
        marks = ",".join("?" for _ in scope.missions)
        for row in store.all(
            f"SELECT uav_code FROM missions WHERE mission_code IN ({marks}) AND uav_code IS NOT NULL",
            tuple(scope.missions),
        ):
            scope.uavs.add(row["uav_code"])
    if scope.uavs:
        marks = ",".join("?" for _ in scope.uavs)
        params = tuple(scope.uavs)
        for row in store.all(f"SELECT engine_code FROM engines WHERE uav_code IN ({marks})", params):
            scope.engines.add(row["engine_code"])
        for row in store.all(f"SELECT mission_code FROM missions WHERE uav_code IN ({marks})", params):
            scope.missions.add(row["mission_code"])
    if role == perms.TECHNICIAN:
        for row in store.all(
            "SELECT engine_code FROM maintenance_tasks WHERE assigned_to = ? "
            "AND status NOT IN ('CANCELLED', 'APPROVED')", (user_id,),
        ):
            scope.engines.add(row["engine_code"])
    return scope


def client_ip(request: Request) -> Optional[str]:
    return request.client.host if request.client else None


def audit(request: Request, principal: Optional[Principal], action: str,
          outcome: str = "success", target_type: Optional[str] = None,
          target_id: Any = None, details: Optional[Dict[str, Any]] = None,
          conn=None, actor: Optional[Dict[str, Any]] = None) -> None:
    get_access_store().audit(
        action, outcome=outcome,
        actor=actor or (principal.actor() if principal else None),
        target_type=target_type, target_id=target_id, details=details,
        ip=client_ip(request), user_agent=request.headers.get("user-agent"),
        conn=conn,
    )


# Identical denials (same actor, method, path) are audited at most once a
# minute so a polling page cannot flood the log.
_denial_seen: Dict[tuple, float] = {}
_denial_lock = Lock()


def deny(request: Request, principal: Optional[Principal], reason: str,
         status_code: int = 403) -> HTTPException:
    key = (principal.id if principal else None, request.method, request.url.path, reason)
    now = time.monotonic()
    with _denial_lock:
        last = _denial_seen.get(key)
        record = last is None or now - last > 60
        if record:
            _denial_seen[key] = now
    if record:
        audit(request, principal, "access.denied", outcome="denied",
              target_type="route", target_id=f"{request.method} {request.url.path}",
              details={"reason": reason, "query": str(request.url.query)[:300]})
    return HTTPException(status_code=status_code, detail=reason)


# ------------------------------------------------------------------ resolution

def _session_principal(request: Request, store: AccessStore, token: str) -> Principal:
    digest = token_digest(token)
    row = store.one(
        "SELECT s.id AS session_id, s.last_seen_at, s.expires_at, s.revoked_at, u.* "
        "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
        (digest,),
    )
    if row is None or row["revoked_at"] is not None:
        raise HTTPException(status_code=401, detail="Authentication required.")

    now = utc_now()
    idle = timedelta(minutes=int(get_setting(store, "security.session_idle_minutes")))
    reason = None
    if now >= to_utc(row["expires_at"]):
        reason = "expired"
    elif now - to_utc(row["last_seen_at"]) > idle:
        reason = "idle_timeout"
    elif not row["is_active"]:
        reason = "user_disabled"
    if reason:
        store.update("sessions", "id", row["session_id"],
                     {"revoked_at": now_iso(), "revoked_reason": reason})
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")

    if (now - to_utc(row["last_seen_at"])).total_seconds() > 30:
        store.update("sessions", "id", row["session_id"], {"last_seen_at": now_iso()})

    user = {k: row[k] for k in (
        "id", "username", "full_name", "email", "role", "is_active",
        "must_change_password", "last_login_at", "created_at",
    )}
    return Principal(
        user=user, kind="session", permissions=perms.permissions_for(user["role"]),
        session_id=row["session_id"], session_digest=digest,
    )


def _api_key_principal(store: AccessStore, key: str) -> Principal:
    row = store.one(
        "SELECT * FROM api_keys WHERE key_hash = ? AND revoked_at IS NULL",
        (token_digest(key),),
    )
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid API key.")
    if row["last_used_at"] is None or (
        utc_now() - to_utc(row["last_used_at"])
    ).total_seconds() > 60:
        store.update("api_keys", "id", row["id"], {"last_used_at": now_iso()})
    user = {"id": f"apikey:{row['id']}", "username": f"apikey:{row['prefix']}",
            "full_name": row["name"], "role": perms.SERVICE, "is_active": 1,
            "must_change_password": 0}
    return Principal(user=user, kind="api_key", permissions=perms.permissions_for(perms.SERVICE))


def get_principal(request: Request) -> Principal:
    cached = getattr(request.state, "principal", None)
    if cached is not None:
        return cached

    store = get_access_store()
    api_key = request.headers.get(API_KEY_HEADER)
    token = request.cookies.get(SESSION_COOKIE)

    if api_key:
        principal = _api_key_principal(store, api_key)
    elif token:
        principal = _session_principal(request, store, token)
        if request.method not in SAFE_METHODS and not csrf_matches(
            store.secret(), principal.session_digest, request.headers.get(CSRF_HEADER, "")
        ):
            raise deny(request, principal, "Missing or invalid CSRF token.")
        if principal.user["must_change_password"] and request.url.path not in PASSWORD_CHANGE_PATHS:
            raise HTTPException(status_code=403, detail="Password change required.")
    else:
        raise HTTPException(status_code=401, detail="Authentication required.")

    request.state.principal = principal
    return principal


def require(*permissions: str):
    """Dependency: caller must hold at least one of the permissions."""

    def dependency(request: Request, principal: Principal = Depends(get_principal)) -> Principal:
        if not any(principal.can(p) for p in permissions):
            raise deny(request, principal,
                       f"Role {principal.role} lacks permission: {' or '.join(permissions)}.")
        return principal

    return dependency


def check_engine(request: Request, principal: Principal, engine_code: Optional[str]) -> None:
    scope = principal.scope()
    if scope is None:
        return
    if not engine_code:
        raise deny(request, principal, "engine_id is required for your role.")
    if engine_code not in scope.engines:
        raise deny(request, principal, f"Engine {engine_code} is not assigned to you.")


def check_mission(request: Request, principal: Principal, mission_code: Optional[str]) -> None:
    scope = principal.scope()
    if scope is None:
        return
    if not mission_code or mission_code not in scope.missions:
        raise deny(request, principal, f"Mission {mission_code} is not assigned to you.")
