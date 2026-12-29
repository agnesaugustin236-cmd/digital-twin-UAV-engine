"""
Role-based access control tests.

Every request here goes through the real authentication path: users are
created in the temporary access database (see conftest.py), sign in with
POST /api/auth/login, and call the API with the session cookie and CSRF
token exactly like the browser does. Telemetry comes from the real
runtime dataset; history is written to a temporary history database.
"""

import sqlite3

import pytest
from fastapi.testclient import TestClient

import backend.history_recorder as history_recorder
from backend.auth import permissions as perms
from backend.auth.context import get_access_store
from backend.auth.route_policy import POLICY
from backend.history_recorder import HistoryRecorder
from database.history_store import HistoryStore
from tests.conftest import create_user

ALL_ROLES = perms.ROLES
PUBLIC_PATHS = {("GET", "/"), ("GET", "/health"), ("GET", "/info"), ("POST", "/api/auth/login")}


# ------------------------------------------------------------------ fixtures

@pytest.fixture(scope="module")
def app(tmp_path_factory):
    path = tmp_path_factory.mktemp("rbac_history") / "history.db"
    previous = history_recorder._recorder
    history_recorder._recorder = HistoryRecorder(HistoryStore(str(path)))
    from backend.main import app as fastapi_app
    with TestClient(fastapi_app):
        yield fastapi_app
    history_recorder._recorder.store.close()
    history_recorder._recorder = previous


@pytest.fixture(scope="module")
def store(app):
    return get_access_store()


class Session:
    """A signed-in browser: own cookie jar, sends the CSRF header on writes."""

    def __init__(self, app, username, password):
        self.client = TestClient(app)
        self.username = username
        response = self.client.post("/api/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text
        self.me = response.json()
        self.csrf = self.me["csrf_token"]

    def get(self, url, **kw):
        return self.client.get(url, **kw)

    def _write(self, method, url, **kw):
        headers = {"X-CSRF-Token": self.csrf, **kw.pop("headers", {})}
        return self.client.request(method, url, headers=headers, **kw)

    def post(self, url, **kw):
        return self._write("POST", url, **kw)

    def put(self, url, **kw):
        return self._write("PUT", url, **kw)

    def patch(self, url, **kw):
        return self._write("PATCH", url, **kw)


@pytest.fixture(scope="module")
def users(store):
    """One real account per role (temporary database only)."""
    out = {}
    for role in ALL_ROLES:
        user_id, username, password = create_user(store, role)
        out[role] = {"id": user_id, "username": username, "password": password}
    # A second technician / operator to test that scope is per person.
    for key, role in (("TECHNICIAN_2", perms.TECHNICIAN), ("UAV_OPERATOR_2", perms.UAV_OPERATOR)):
        user_id, username, password = create_user(store, role)
        out[key] = {"id": user_id, "username": username, "password": password}
    return out


@pytest.fixture(scope="module")
def s(app, users):
    """Signed-in sessions keyed by role."""
    return {key: Session(app, u["username"], u["password"]) for key, u in users.items()}


@pytest.fixture(scope="module")
def dataset(s):
    response = s[perms.SUPER_ADMIN].get("/api/engine/training-data")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 400
    return body["records"]


@pytest.fixture(scope="module")
def fleet(s, users, dataset):
    """
    Registry built through the API by the roles allowed to do so, using the
    engine / mission identifiers that appear in the real dataset.
    """
    sa, ad = s[perms.SUPER_ADMIN], s[perms.ADMIN]
    engine_a = dataset[0]["engine_id"]
    mission_a = dataset[0]["mission_id"]
    engine_b = f"{engine_a}-B"

    assert sa.post("/api/engine/uavs", json={"uav_code": "UAV-A", "name": "UAV A"}).status_code == 200
    assert sa.post("/api/engine/uavs", json={"uav_code": "UAV-B", "name": "UAV B"}).status_code == 200
    assert sa.post("/api/engine/engines", json={"engine_code": engine_a, "uav_code": "UAV-A"}).status_code == 200
    assert sa.post("/api/engine/engines", json={"engine_code": engine_b, "uav_code": "UAV-B"}).status_code == 200
    assert ad.post("/api/engine/missions", json={
        "mission_code": mission_a, "name": "Mission A", "uav_code": "UAV-A"}).status_code == 200

    # Operator 1 flies UAV-A; operator 2 flies UAV-B.
    for key, uav in ((perms.UAV_OPERATOR, "UAV-A"), ("UAV_OPERATOR_2", "UAV-B")):
        response = ad.post("/api/engine/assignments", json={
            "user_id": users[key]["id"], "scope_type": "uav", "scope_code": uav})
        assert response.status_code == 200, response.text
    # Technician 1 maintains engine A (granted by the maintenance manager).
    response = s[perms.MAINTENANCE_MANAGER].post("/api/engine/assignments", json={
        "user_id": users[perms.TECHNICIAN]["id"], "scope_type": "engine", "scope_code": engine_a})
    assert response.status_code == 200, response.text

    # Feed a few real records through the pipeline (as the ingestion role).
    for record in dataset[:5]:
        response = sa.post("/api/engine/analyze", json={"telemetry": record, "health_history": []})
        assert response.status_code == 200, response.text
    return {"engine_a": engine_a, "engine_b": engine_b, "mission_a": mission_a}


def fresh(app, store, role, **kw):
    user_id, username, password = create_user(store, role, **kw)
    return user_id, username, password


# ------------------------------------------------------------------ coverage

def _routes(app):
    out = []
    for path, item in app.openapi()["paths"].items():
        for method in item:
            out.append((method.upper(), path))
    return out


def _fill(path):
    return path.replace("{", "").replace("}", "")


def test_every_route_requires_authentication(app):
    client = TestClient(app)
    checked = 0
    for method, path in _routes(app):
        if (method, path) in PUBLIC_PATHS:
            continue
        response = client.request(method, _fill(path), json={})
        assert response.status_code == 401, f"{method} {path} -> {response.status_code}"
        checked += 1
    assert checked > 60


def test_every_route_has_a_permission_gate(app, s):
    """
    The ingestion service principal holds only telemetry.ingest and
    dataset.read, so every other route must refuse it with 403. A route
    without a policy entry or require() would let it through.
    """
    sa = s[perms.SUPER_ADMIN]
    key = sa.post("/api/engine/api-keys", json={"name": "coverage test"}).json()["api_key"]
    client = TestClient(app)
    service = perms.permissions_for(perms.SERVICE)
    for method, path in _routes(app):
        if (method, path) in PUBLIC_PATHS or path.startswith("/api/auth/"):
            continue
        rule = POLICY.get((method, path))
        if rule and set(rule[0]) & service:
            continue
        response = client.request(method, _fill(path), json={}, headers={"X-API-Key": key})
        assert response.status_code == 403, f"{method} {path} -> {response.status_code}"


def test_policy_table_has_no_stale_entries(app):
    routes = set(_routes(app))
    assert [k for k in POLICY if k not in routes] == []


# ------------------------------------------------------------------ authentication

def test_login_failures_are_generic_and_audited(app, store, users):
    client = TestClient(app)
    unknown = client.post("/api/auth/login", json={"username": "nobody-here", "password": "x"})
    wrong = client.post("/api/auth/login", json={
        "username": users[perms.AUDITOR]["username"], "password": "wrong-password"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["detail"] == wrong.json()["detail"]
    assert store.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'auth.login' AND outcome = 'failed'") >= 2


def test_session_cookie_is_httponly_and_strict(app, users):
    client = TestClient(app)
    response = client.post("/api/auth/login", json={
        "username": users[perms.DATA_ANALYST]["username"], "password": users[perms.DATA_ANALYST]["password"]})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert "password_hash" not in response.text


def test_passwords_are_not_stored_in_plain_text(store, users):
    row = store.one("SELECT password_hash FROM users WHERE id = ?", (users[perms.ADMIN]["id"],))
    assert users[perms.ADMIN]["password"] not in row["password_hash"]
    assert row["password_hash"].startswith("scrypt$")


def test_lockout_after_repeated_failures(app, store):
    _, username, password = fresh(app, store, perms.DATA_ANALYST)
    client = TestClient(app)
    for _ in range(5):
        assert client.post("/api/auth/login", json={"username": username, "password": "bad"}).status_code == 401
    # The correct password is now refused too, until the lock expires.
    assert client.post("/api/auth/login", json={"username": username, "password": password}).status_code == 401
    assert store.one("SELECT locked_until FROM users WHERE username = ?", (username,))["locked_until"]


def test_csrf_token_required_for_writes(app, s):
    analyst = s[perms.DATA_ANALYST]
    no_header = analyst.client.post("/api/engine/notifications/read-all")
    assert no_header.status_code == 403
    bad_header = analyst.client.post("/api/engine/notifications/read-all", headers={"X-CSRF-Token": "forged"})
    assert bad_header.status_code == 403
    assert analyst.post("/api/engine/notifications/read-all").status_code == 200


def test_forced_password_change(app, store):
    _, username, password = fresh(app, store, perms.DATA_ANALYST, must_change=True)
    session = Session(app, username, password)
    assert session.get("/api/engine/config").status_code == 403
    assert session.get("/api/auth/me").status_code == 200
    weak = session.post("/api/auth/change-password", json={"current_password": password, "new_password": "short"})
    assert weak.status_code == 400
    ok = session.post("/api/auth/change-password", json={
        "current_password": password, "new_password": "Correct-Horse-42-battery"})
    assert ok.status_code == 200, ok.text
    assert session.get("/api/engine/config").status_code == 200


def test_logout_revokes_the_session(app, store):
    _, username, password = fresh(app, store, perms.AUDITOR)
    session = Session(app, username, password)
    assert session.post("/api/auth/logout").status_code == 200
    session.client.cookies.clear()
    assert session.get("/api/auth/me").status_code == 401


def test_stolen_cookie_is_useless_after_logout(app, store):
    _, username, password = fresh(app, store, perms.AUDITOR)
    session = Session(app, username, password)
    token = session.client.cookies.get("male_uav_session")
    session.post("/api/auth/logout")
    thief = TestClient(app)
    thief.cookies.set("male_uav_session", token)
    assert thief.get("/api/auth/me").status_code == 401


# ------------------------------------------------------------------ role matrix

# (method, path) -> roles that must be allowed; every other role must get 403.
MATRIX = {
    ("GET", "/api/engine/users"): {"SUPER_ADMIN", "ADMIN", "MAINTENANCE_MANAGER", "AUDITOR"},
    ("GET", "/api/engine/audit-log"): {"SUPER_ADMIN", "ADMIN", "AUDITOR"},
    ("GET", "/api/engine/audit-log/verify"): {"SUPER_ADMIN", "ADMIN", "AUDITOR"},
    ("GET", "/api/engine/settings"): {"SUPER_ADMIN", "ADMIN", "AUDITOR"},
    ("GET", "/api/engine/api-keys"): {"SUPER_ADMIN"},
    ("GET", "/api/engine/training-data"): {"SUPER_ADMIN", "ADMIN", "DATA_ANALYST"},
    ("GET", "/api/engine/events/summary"): {"SUPER_ADMIN", "ADMIN", "MAINTENANCE_MANAGER",
                                            "DATA_ANALYST", "AUDITOR"},
    ("GET", "/api/engine/simulate/faults"): {"SUPER_ADMIN", "ADMIN", "MAINTENANCE_MANAGER",
                                             "TECHNICIAN", "DATA_ANALYST"},
    ("GET", "/api/engine/telemetry"): {"SUPER_ADMIN", "ADMIN", "DATA_ANALYST"},
    ("GET", "/api/engine/observations"): {"SUPER_ADMIN", "ADMIN", "MAINTENANCE_MANAGER",
                                          "UAV_OPERATOR", "AUDITOR"},
    ("GET", "/api/engine/escalations"): {"SUPER_ADMIN", "ADMIN", "MAINTENANCE_MANAGER",
                                         "UAV_OPERATOR", "AUDITOR"},
    ("GET", "/api/engine/assets/observed"): {"SUPER_ADMIN", "ADMIN"},
    ("GET", "/api/engine/config"): set(ALL_ROLES),
    ("GET", "/api/engine/notifications"): set(ALL_ROLES),
    ("GET", "/api/engine/tasks"): set(ALL_ROLES),
}


@pytest.mark.parametrize("route", sorted(MATRIX), ids=lambda r: f"{r[0]} {r[1]}")
def test_role_matrix(s, fleet, route):
    method, path = route
    for role in ALL_ROLES:
        response = s[role].client.request(method, path)
        if role in MATRIX[route]:
            assert response.status_code == 200, f"{role} {method} {path}: {response.status_code} {response.text}"
        else:
            assert response.status_code == 403, f"{role} {method} {path}: {response.status_code}"


# Writes that must be refused at the authorization layer (403 before any
# validation or work), for every role outside the allowed set.
WRITE_MATRIX = {
    ("POST", "/api/engine/simulate/fault"): {"SUPER_ADMIN", "ADMIN"},
    ("POST", "/api/engine/simulate/cyber"): {"SUPER_ADMIN", "ADMIN"},
    ("POST", "/api/engine/analyze"): {"SUPER_ADMIN", "ADMIN"},
    ("POST", "/api/engine/telemetry"): {"SUPER_ADMIN", "ADMIN"},
    ("POST", "/api/engine/users"): {"SUPER_ADMIN", "ADMIN"},
    ("POST", "/api/engine/api-keys"): {"SUPER_ADMIN"},
    ("POST", "/api/engine/uavs"): {"SUPER_ADMIN"},
    ("POST", "/api/engine/engines"): {"SUPER_ADMIN"},
    ("POST", "/api/engine/missions"): {"SUPER_ADMIN", "ADMIN"},
    ("POST", "/api/engine/tasks"): {"SUPER_ADMIN", "ADMIN", "MAINTENANCE_MANAGER"},
    ("POST", "/api/engine/observations"): {"SUPER_ADMIN", "ADMIN", "UAV_OPERATOR"},
    ("POST", "/api/engine/escalations"): {"SUPER_ADMIN", "ADMIN", "UAV_OPERATOR"},
}


@pytest.mark.parametrize("route", sorted(WRITE_MATRIX), ids=lambda r: f"{r[0]} {r[1]}")
def test_write_matrix(s, fleet, route):
    method, path = route
    for role in ALL_ROLES:
        # A JSON array is never a valid body, so nothing is stored by authorised roles.
        response = s[role].post(path, json=[])
        if role in WRITE_MATRIX[route]:
            # Authorised: reaches validation rather than 403.
            assert response.status_code in (400, 422), f"{role} {path}: {response.status_code} {response.text}"
        else:
            assert response.status_code == 403, f"{role} {path}: {response.status_code}"


def test_denials_are_audited(s, store):
    s[perms.AUDITOR].post("/api/engine/simulate/fault", json={})
    row = store.one("SELECT * FROM audit_log WHERE action = 'access.denied' AND actor_role = 'AUDITOR' "
                    "AND target_id LIKE '%simulate/fault' ORDER BY id DESC")
    assert row is not None and row["outcome"] == "denied"


def test_me_pages_follow_role(s):
    pages = {role: set(s[role].me["pages"]) for role in ALL_ROLES}
    assert all("workspace" in p for p in pages.values())
    assert "users" in pages["SUPER_ADMIN"] and "audit" in pages["SUPER_ADMIN"]
    assert "audit" not in pages["MAINTENANCE_MANAGER"]
    assert "dashboard" not in pages["TECHNICIAN"] and "dashboard" not in pages["UAV_OPERATOR"]
    assert "anomaly" not in pages["UAV_OPERATOR"]
    assert "users" not in pages["DATA_ANALYST"]
    assert "anomaly" not in pages["AUDITOR"] and "audit" in pages["AUDITOR"]


# ------------------------------------------------------------------ privilege escalation

@pytest.mark.parametrize("role", ["ADMIN", "SUPER_ADMIN", "AUDITOR"])
def test_admin_cannot_create_privileged_accounts(s, role):
    response = s[perms.ADMIN].post("/api/engine/users", json={
        "username": f"esc-{role.lower()}", "full_name": "Escalation", "role": role})
    assert response.status_code == 403


def test_admin_cannot_promote_or_touch_privileged_users(s, users, store):
    ad = s[perms.ADMIN]
    analyst = users[perms.DATA_ANALYST]["id"]
    assert ad.post(f"/api/engine/users/{analyst}/role", json={"role": "ADMIN"}).status_code == 403
    assert ad.post(f"/api/engine/users/{analyst}/role", json={"role": "SUPER_ADMIN"}).status_code == 403
    sa_id = users[perms.SUPER_ADMIN]["id"]
    assert ad.post(f"/api/engine/users/{sa_id}/disable", json={}).status_code == 403
    assert ad.post(f"/api/engine/users/{sa_id}/reset-password").status_code == 403
    auditor = users[perms.AUDITOR]["id"]
    assert ad.patch(f"/api/engine/users/{auditor}", json={"full_name": "x"}).status_code == 403
    assert store.one("SELECT role FROM users WHERE id = ?", (analyst,))["role"] == perms.DATA_ANALYST


def test_nobody_changes_their_own_role(s, users):
    for role in (perms.SUPER_ADMIN, perms.ADMIN):
        me = users[role]["id"]
        assert s[role].post(f"/api/engine/users/{me}/role", json={"role": "TECHNICIAN"}).status_code == 403
        assert s[role].post(f"/api/engine/users/{me}/disable", json={}).status_code == 403


def test_non_admins_cannot_manage_users(s, users):
    target = users[perms.TECHNICIAN]["id"]
    for role in ("MAINTENANCE_MANAGER", "TECHNICIAN", "UAV_OPERATOR", "DATA_ANALYST", "AUDITOR"):
        assert s[role].post(f"/api/engine/users/{target}/role", json={"role": "ADMIN"}).status_code == 403
        assert s[role].post("/api/engine/users", json={
            "username": "sneaky", "full_name": "x", "role": "TECHNICIAN"}).status_code == 403


def test_role_cannot_be_spoofed_by_the_client(app, s):
    analyst = s[perms.DATA_ANALYST]
    response = analyst.client.get("/api/engine/audit-log",
                                  headers={"X-Role": "SUPER_ADMIN", "X-User-Role": "SUPER_ADMIN"})
    assert response.status_code == 403
    login = analyst.client.post("/api/auth/login", json={
        "username": analyst.username, "password": "x", "role": "SUPER_ADMIN"})
    assert login.status_code == 401


def test_admin_user_lifecycle_and_audit(app, s, store):
    ad = s[perms.ADMIN]
    created = ad.post("/api/engine/users", json={
        "username": "tech-lifecycle", "full_name": "Lifecycle Tech", "role": "TECHNICIAN"})
    assert created.status_code == 200, created.text
    user_id = created.json()["user"]["id"]
    temporary = created.json()["temporary_password"]

    newcomer = Session(app, "tech-lifecycle", temporary)
    assert newcomer.me["user"]["must_change_password"] == 1
    assert newcomer.get("/api/engine/tasks").status_code == 403    # must change password first

    # Role change ends the user's sessions and is recorded.
    assert ad.post(f"/api/engine/users/{user_id}/role", json={"role": "DATA_ANALYST",
                                                              "reason": "moved team"}).status_code == 200
    assert newcomer.get("/api/auth/me").status_code == 401
    history = store.all("SELECT * FROM role_history WHERE user_id = ? ORDER BY id", (user_id,))
    assert [h["new_role"] for h in history] == ["TECHNICIAN", "DATA_ANALYST"]

    # Disabled users cannot sign in.
    assert ad.post(f"/api/engine/users/{user_id}/disable", json={"reason": "left"}).status_code == 200
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"username": "tech-lifecycle",
                                                "password": temporary}).status_code == 401

    actions = {r["action"] for r in store.all(
        "SELECT action FROM audit_log WHERE target_id = ?", (user_id,))}
    assert {"user.create", "user.role.change", "user.disable"} <= actions
    entry = store.one("SELECT * FROM audit_log WHERE action = 'user.create' AND target_id = ?", (user_id,))
    assert entry["actor_username"] == ad.username and entry["at"]


def test_settings_split_by_category(s):
    assert s[perms.ADMIN].put("/api/engine/settings/security.lockout_threshold",
                              json={"value": 3}).status_code == 403
    assert s[perms.ADMIN].put("/api/engine/settings/operations.task_default_due_days",
                              json={"value": 5}).status_code == 200
    assert s[perms.SUPER_ADMIN].put("/api/engine/settings/security.lockout_threshold",
                                    json={"value": 0}).status_code == 400
    for role in ("MAINTENANCE_MANAGER", "TECHNICIAN", "UAV_OPERATOR", "DATA_ANALYST", "AUDITOR"):
        assert s[role].put("/api/engine/settings/operations.task_default_due_days",
                           json={"value": 9}).status_code == 403


def test_api_key_scope_and_revocation(app, s, dataset):
    sa = s[perms.SUPER_ADMIN]
    created = sa.post("/api/engine/api-keys", json={"name": "stream script"}).json()
    client = TestClient(app)
    headers = {"X-API-Key": created["api_key"]}
    ok = client.post("/api/engine/analyze", json={"telemetry": dataset[5], "health_history": []},
                     headers=headers)
    assert ok.status_code == 200, ok.text
    assert client.get("/api/engine/users", headers=headers).status_code == 403
    assert client.get("/api/engine/events/summary", headers=headers).status_code == 403
    assert sa.post(f"/api/engine/api-keys/{created['id']}/revoke").status_code == 200
    assert client.post("/api/engine/analyze", json={"telemetry": dataset[6], "health_history": []},
                       headers=headers).status_code == 401
    assert s[perms.ADMIN].post("/api/engine/api-keys", json={"name": "x"}).status_code == 403


# ------------------------------------------------------------------ scope

def test_operator_scope(s, fleet):
    op = s[perms.UAV_OPERATOR]
    a, b = fleet["engine_a"], fleet["engine_b"]
    me = op.get("/api/auth/me").json()
    assert a in me["scope"]["engines"] and b not in me["scope"]["engines"]
    assert fleet["mission_a"] in me["scope"]["missions"]

    assert op.get("/api/engine/telemetry/latest", params={"engine_id": a}).status_code == 200
    assert op.get("/api/engine/telemetry/latest", params={"engine_id": b}).status_code == 403
    assert op.get("/api/engine/telemetry/latest").status_code == 403
    assert op.get(f"/api/engine/telemetry/engine/{b}").status_code == 403
    assert op.get(f"/api/engine/telemetry/mission/{fleet['mission_a']}").status_code == 200
    # Operators see health / fault / alert events only, never analytics.
    assert op.get("/api/engine/events", params={"engine_id": a}).status_code == 403
    assert op.get("/api/engine/events", params={"engine_id": a, "category": "health"}).status_code == 200
    assert op.get("/api/engine/events", params={"engine_id": a, "category": "anomaly"}).status_code == 403
    assert op.get("/api/engine/fault/evaluation", params={"engine_id": a}).status_code == 403
    assert op.get("/api/engine/events/summary").status_code == 403
    # Payloads with anomaly / fault / RUL / degradation columns are refused.
    assert op.get("/api/engine/history/cycles", params={"engine_id": a}).status_code == 403
    assert op.get("/api/engine/reports/summary", params={"engine_id": a}).status_code == 403
    assert op.get("/api/engine/reports/export.csv",
                  params={"engine_id": a, "dataset": "cycles"}).status_code == 403
    assert op.get("/api/engine/reports/export.csv",
                  params={"engine_id": a, "dataset": "telemetry"}).status_code == 200
    assert op.get("/api/engine/telemetry/history", params={"engine_id": a, "limit": 1}).status_code == 200
    assert op.get("/api/engine/health/transitions", params={"engine_id": a}).status_code == 200
    # Registry is filtered to assignments.
    engines = {e["engine_code"] for e in op.get("/api/engine/engines").json()["engines"]}
    assert engines == {a}

    other = s["UAV_OPERATOR_2"]
    assert other.get("/api/engine/telemetry/latest", params={"engine_id": a}).status_code == 403
    assert other.get("/api/engine/telemetry/latest", params={"engine_id": b}).status_code in (200, 404)


def test_technician_scope(s, fleet):
    te, te2 = s[perms.TECHNICIAN], s["TECHNICIAN_2"]
    a = fleet["engine_a"]
    assert te.get("/api/engine/history/cycles", params={"engine_id": a}).status_code == 200
    assert te.get("/api/engine/history/cycles", params={"engine_id": fleet["engine_b"]}).status_code == 403
    assert te2.get("/api/engine/history/cycles", params={"engine_id": a}).status_code == 403
    assert te.get("/api/engine/training-data").status_code == 403


def test_event_by_id_respects_scope(s, fleet):
    sa = s[perms.SUPER_ADMIN]
    events = sa.get("/api/engine/events", params={"engine_id": fleet["engine_a"], "limit": 5}).json()["events"]
    if not events:
        pytest.skip("No events produced by the first records.")
    event_id = events[0]["event_id"]
    assert s[perms.TECHNICIAN].get(f"/api/engine/events/{event_id}").status_code == 200
    assert s["TECHNICIAN_2"].get(f"/api/engine/events/{event_id}").status_code == 403
    # Technicians may acknowledge but never resolve.
    assert s["TECHNICIAN_2"].post(f"/api/engine/events/{event_id}/action",
                                  json={"action": "acknowledge"}).status_code == 403
    assert s[perms.TECHNICIAN].post(f"/api/engine/events/{event_id}/action",
                                    json={"action": "resolve"}).status_code == 403
    assert s[perms.AUDITOR].post(f"/api/engine/events/{event_id}/action",
                                 json={"action": "acknowledge"}).status_code == 403


def test_mm_assignment_limits(s, users, fleet):
    mm = s[perms.MAINTENANCE_MANAGER]
    assert mm.post("/api/engine/assignments", json={
        "user_id": users["UAV_OPERATOR_2"]["id"], "scope_type": "uav", "scope_code": "UAV-A"}).status_code == 403
    assert mm.post("/api/engine/assignments", json={
        "user_id": users["TECHNICIAN_2"]["id"], "scope_type": "uav", "scope_code": "UAV-A"}).status_code == 403
    assert s[perms.TECHNICIAN].post("/api/engine/assignments", json={
        "user_id": users[perms.TECHNICIAN]["id"], "scope_type": "engine",
        "scope_code": fleet["engine_b"]}).status_code == 403


# ------------------------------------------------------------------ maintenance workflow

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_maintenance_workflow_end_to_end(s, users, fleet, store):
    mm, te, te2, ad = (s[perms.MAINTENANCE_MANAGER], s[perms.TECHNICIAN],
                       s["TECHNICIAN_2"], s[perms.ADMIN])
    created = mm.post("/api/engine/tasks", json={
        "title": "Borescope inspection", "engine_code": fleet["engine_a"], "priority": "HIGH",
        "assigned_to": users[perms.TECHNICIAN]["id"]})
    assert created.status_code == 200, created.text
    task = created.json()["task"]
    tid = task["id"]
    assert task["status"] == "ASSIGNED"

    # Visibility: the assignee sees it, another technician does not.
    assert tid in {t["id"] for t in te.get("/api/engine/tasks").json()["tasks"]}
    assert tid not in {t["id"] for t in te2.get("/api/engine/tasks").json()["tasks"]}
    assert te2.get(f"/api/engine/tasks/{tid}").status_code == 403
    assert te2.post(f"/api/engine/tasks/{tid}/acknowledge").status_code == 403
    # Operator flying UAV-A can read it, but cannot work it.
    assert s[perms.UAV_OPERATOR].get(f"/api/engine/tasks/{tid}").status_code == 200
    assert s[perms.UAV_OPERATOR].post(f"/api/engine/tasks/{tid}/acknowledge").status_code == 403
    assert s["UAV_OPERATOR_2"].get(f"/api/engine/tasks/{tid}").status_code == 403

    assert te.post(f"/api/engine/tasks/{tid}/acknowledge").status_code == 200
    assert te.post(f"/api/engine/tasks/{tid}/submit", json={
        "findings": "x", "completion_report": "x"}).status_code == 409   # not IN_PROGRESS yet
    assert te.post(f"/api/engine/tasks/{tid}/status", json={"status": "IN_PROGRESS"}).status_code == 200
    assert te.post(f"/api/engine/tasks/{tid}/status", json={"status": "APPROVED"}).status_code == 409
    assert te.post(f"/api/engine/tasks/{tid}/findings", json={"text": "Minor blade tip wear"}).status_code == 200

    fake = te.post(f"/api/engine/tasks/{tid}/evidence",
                   files={"file": ("photo.png", b"not a png", "image/png")})
    assert fake.status_code == 415
    exe = te.post(f"/api/engine/tasks/{tid}/evidence",
                  files={"file": ("tool.exe", b"MZ\x90\x00", "application/octet-stream")})
    assert exe.status_code == 415
    good = te.post(f"/api/engine/tasks/{tid}/evidence", files={"file": ("photo.png", PNG, "image/png")})
    assert good.status_code == 200, good.text
    evidence_id = good.json()["evidence_id"]
    assert te2.get(f"/api/engine/tasks/{tid}/evidence/{evidence_id}").status_code == 403
    download = mm.get(f"/api/engine/tasks/{tid}/evidence/{evidence_id}")
    assert download.status_code == 200 and download.content == PNG

    assert te.post(f"/api/engine/tasks/{tid}/submit", json={
        "findings": "Tip wear within limits", "completion_report": "Inspected all stages"}).status_code == 200

    # Separation of duties: no self-approval, no approval by unauthorised roles.
    assert te.post(f"/api/engine/tasks/{tid}/review", json={"decision": "APPROVED"}).status_code == 403
    for role in ("DATA_ANALYST", "AUDITOR", "UAV_OPERATOR"):
        assert s[role].post(f"/api/engine/tasks/{tid}/review", json={"decision": "APPROVED"}).status_code == 403
    assert mm.post(f"/api/engine/tasks/{tid}/review", json={"decision": "REJECTED"}).status_code == 400
    assert mm.post(f"/api/engine/tasks/{tid}/review", json={
        "decision": "REJECTED", "comment": "Add stage 3 photos"}).status_code == 200

    # Rework and resubmission keep the first submission and its review.
    assert te.post(f"/api/engine/tasks/{tid}/status", json={"status": "IN_PROGRESS"}).status_code == 200
    assert te.post(f"/api/engine/tasks/{tid}/submit", json={
        "findings": "Stage 3 photographed", "completion_report": "Complete"}).status_code == 200
    assert ad.post(f"/api/engine/tasks/{tid}/review", json={"decision": "APPROVED"}).status_code == 200

    detail = mm.get(f"/api/engine/tasks/{tid}").json()
    assert detail["task"]["status"] == "APPROVED"
    assert [x["decision"] for x in detail["submissions"]] == ["REJECTED", "APPROVED"]
    assert detail["evidence"][0]["submission_id"] == detail["submissions"][0]["id"]
    actions = [h["action"] for h in detail["history"]]
    assert actions[0] == "created" and actions.count("submitted") == 2 and actions[-1] == "reviewed"
    assert all(h["actor_username"] and h["at"] for h in detail["history"])

    audited = {r["action"] for r in store.all("SELECT action FROM audit_log WHERE target_id = ?", (tid,))}
    assert {"task.create", "task.assign", "task.acknowledge", "task.status", "task.finding",
            "task.evidence.upload", "task.submit", "task.review"} <= audited

    # Closed tasks cannot be reopened or changed.
    assert te.post(f"/api/engine/tasks/{tid}/status", json={"status": "IN_PROGRESS"}).status_code == 409
    assert mm.post(f"/api/engine/tasks/{tid}/cancel", json={"reason": "x"}).status_code == 409


def test_task_on_unregistered_engine_refused(s):
    assert s[perms.MAINTENANCE_MANAGER].post("/api/engine/tasks", json={
        "title": "Ghost task", "engine_code": "NOT-REGISTERED"}).status_code == 400


def test_tasks_only_assignable_to_technicians(s, users, fleet):
    response = s[perms.MAINTENANCE_MANAGER].post("/api/engine/tasks", json={
        "title": "Wrong assignee", "engine_code": fleet["engine_a"],
        "assigned_to": users[perms.DATA_ANALYST]["id"]})
    assert response.status_code == 400


# ------------------------------------------------------------------ operations

def test_observation_and_escalation_flow(s, fleet, store):
    op, ad, mm = s[perms.UAV_OPERATOR], s[perms.ADMIN], s[perms.MAINTENANCE_MANAGER]
    obs = op.post("/api/engine/observations", json={
        "engine_code": fleet["engine_a"], "severity": "MODERATE", "text": "Vibration felt at climb"})
    assert obs.status_code == 200, obs.text
    assert op.post("/api/engine/observations", json={
        "engine_code": fleet["engine_b"], "text": "Not my engine"}).status_code == 403

    esc = op.post("/api/engine/escalations", json={
        "title": "Vibration at climb", "description": "Repeated on two sorties",
        "observation_id": obs.json()["observation"]["id"], "engine_code": fleet["engine_a"]})
    assert esc.status_code == 200, esc.text
    esc_id = esc.json()["escalation"]["id"]

    assert s["UAV_OPERATOR_2"].get(f"/api/engine/escalations/{esc_id}").status_code == 403
    assert mm.post(f"/api/engine/escalations/{esc_id}/status", json={"status": "RESOLVED"}).status_code == 403
    assert op.post(f"/api/engine/escalations/{esc_id}/status", json={"status": "RESOLVED"}).status_code == 403
    assert ad.post(f"/api/engine/escalations/{esc_id}/status", json={
        "status": "ACKNOWLEDGED", "comment": "Looking"}).status_code == 200

    history = ad.get(f"/api/engine/escalations/{esc_id}").json()["history"]
    assert [h["to_status"] for h in history] == ["OPEN", "ACKNOWLEDGED"]
    # Admin was notified; the operator was told about the status change.
    assert any(n["ref_id"] == esc_id for n in ad.get("/api/engine/notifications").json()["notifications"])
    assert any(n["ref_id"] == esc_id for n in op.get("/api/engine/notifications").json()["notifications"])


def test_notifications_are_private(s, users, store):
    mine = s[perms.UAV_OPERATOR].get("/api/engine/notifications").json()["notifications"]
    if not mine:
        pytest.skip("Operator has no notifications.")
    nid = mine[0]["id"]
    assert s["UAV_OPERATOR_2"].post(f"/api/engine/notifications/{nid}/read").status_code == 404


# ------------------------------------------------------------------ integrity

def test_audit_chain_verifies(s):
    result = s[perms.AUDITOR].get("/api/engine/audit-log/verify").json()
    assert result["valid"] is True and result["entries_checked"] > 10


def test_append_only_tables_cannot_be_rewritten(store):
    for sql in (
        "UPDATE audit_log SET outcome = 'success'",
        "DELETE FROM audit_log",
        "UPDATE task_history SET action = 'x'",
        "DELETE FROM task_history",
        "UPDATE role_history SET new_role = 'SUPER_ADMIN'",
        "UPDATE submission_reviews SET decision = 'APPROVED'",
        "DELETE FROM users",
        "DELETE FROM maintenance_tasks",
    ):
        with pytest.raises(sqlite3.DatabaseError):
            with store.transaction() as tx:
                tx.execute(sql)


def test_auditor_is_read_only(s, users):
    au = s[perms.AUDITOR]
    assert au.get("/api/engine/tasks").status_code == 200
    assert au.get("/api/engine/audit-log/export.csv").status_code == 200
    target = users[perms.TECHNICIAN]["id"]
    for method, path, body in (
        ("POST", "/api/engine/tasks", {"title": "x"}),
        ("POST", f"/api/engine/users/{target}/disable", {}),
        ("PUT", "/api/engine/settings/operations.notify_min_severity", {"value": "LOW"}),
        ("POST", "/api/engine/notifications/read-all", None),
    ):
        response = au._write(method, path, json=body)
        if path.endswith("read-all"):
            assert response.status_code == 200     # own notifications only
        else:
            assert response.status_code == 403, f"{method} {path}"
