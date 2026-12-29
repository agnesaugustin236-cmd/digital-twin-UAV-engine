"""
Shared test setup.

The access-control database and evidence folder are pointed at a
temporary directory *before* the application is imported, so tests
never touch database/access_control.db or database/evidence/. Every
account a test needs is created inside that temporary database only.
"""

import os
import tempfile
from uuid import uuid4

_TMP = tempfile.mkdtemp(prefix="male_uav_tests_")
os.environ["MALE_UAV_ACCESS_DB"] = os.path.join(_TMP, "access_control.db")
os.environ["MALE_UAV_EVIDENCE_DIR"] = os.path.join(_TMP, "evidence")

import pytest  # noqa: E402

from backend.auth import permissions as perms  # noqa: E402
from backend.auth.security import hash_password  # noqa: E402
from database.access_store import now_iso  # noqa: E402


def create_user(store, role, username=None, password=None, must_change=False, created_by=None):
    """Insert a user into the (temporary) access store; returns (id, username, password)."""
    username = username or f"{role.lower()}-{uuid4().hex[:8]}"
    password = password or f"Test-{uuid4().hex[:10]}-Pw9"
    user_id = str(uuid4())
    stamp = now_iso()
    with store.transaction() as tx:
        store.insert("users", {
            "id": user_id, "username": username, "full_name": f"Test {role.title()}",
            "email": None, "role": role, "password_hash": hash_password(password),
            "is_active": 1, "must_change_password": 1 if must_change else 0,
            "failed_login_count": 0, "locked_until": None, "last_login_at": None,
            "password_changed_at": stamp, "created_at": stamp, "created_by": created_by,
            "updated_at": stamp, "updated_by": created_by,
        }, conn=tx)
        store.insert("role_history", {
            "user_id": user_id, "old_role": None, "new_role": role,
            "changed_by": created_by, "changed_at": stamp, "reason": "test fixture",
        }, conn=tx)
    return user_id, username, password


@pytest.fixture(autouse=True, scope="module")
def _legacy_principal(request):
    """
    Pre-RBAC route tests (test_history_routes) exercise behaviour, not
    authorization: they run as a real SUPER_ADMIN principal from the
    temporary database. RBAC tests log in for real and are not affected.
    """
    if not request.module.__name__.endswith("test_history_routes"):
        yield
        return
    from backend.auth.context import Principal, get_access_store, get_principal
    from backend.main import app

    store = get_access_store()
    user_id, username, _ = create_user(store, perms.SUPER_ADMIN)
    user = dict(store.one("SELECT * FROM users WHERE id = ?", (user_id,)))
    principal = Principal(user=user, kind="session",
                          permissions=perms.permissions_for(perms.SUPER_ADMIN))
    app.dependency_overrides[get_principal] = lambda: principal
    yield
    app.dependency_overrides.pop(get_principal, None)
