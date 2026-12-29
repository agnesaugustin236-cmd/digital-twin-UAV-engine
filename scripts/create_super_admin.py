"""
Create the first SUPER_ADMIN account (interactive, one time).

    python -m scripts.create_super_admin

Refuses to run if an active Super Admin already exists: further accounts
are created by signed-in administrators through the API / Users page.
The password is typed at the prompt (not echoed) and never stored in
plain text. No credentials are hard-coded anywhere.
"""

from __future__ import annotations

import getpass
import re
import sys
from uuid import uuid4

from backend.auth import permissions as perms
from backend.auth.security import hash_password, password_problems
from backend.auth.settings_registry import get_setting
from database.access_store import AccessStore, now_iso

USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,39}$")


def main() -> int:
    store = AccessStore()
    existing = store.scalar(
        "SELECT COUNT(*) FROM users WHERE role = ? AND is_active = 1", (perms.SUPER_ADMIN,))
    if existing:
        print("An active Super Admin already exists. Sign in and create users from the Users page.")
        return 1

    print(f"Access database: {store.path}")
    username = input("Super Admin username: ").strip().lower()
    if not USERNAME_RE.match(username):
        print("Username: 3-40 characters a-z, 0-9, '.', '_' or '-'.")
        return 1
    if store.one("SELECT 1 FROM users WHERE username = ?", (username,)):
        print("That username is already taken.")
        return 1
    full_name = input("Full name: ").strip()
    if not full_name:
        print("Full name is required.")
        return 1
    email = input("Email (optional): ").strip() or None

    password = getpass.getpass("Password: ")
    problems = password_problems(password, username,
                                 int(get_setting(store, "security.password_min_length")))
    if problems:
        print("\n".join(problems))
        return 1
    if getpass.getpass("Repeat password: ") != password:
        print("Passwords do not match.")
        return 1

    user_id = str(uuid4())
    stamp = now_iso()
    with store.transaction() as tx:
        store.insert("users", {
            "id": user_id, "username": username, "full_name": full_name, "email": email,
            "role": perms.SUPER_ADMIN, "password_hash": hash_password(password),
            "is_active": 1, "must_change_password": 0, "failed_login_count": 0,
            "locked_until": None, "last_login_at": None, "password_changed_at": stamp,
            "created_at": stamp, "created_by": None, "updated_at": stamp, "updated_by": None,
        }, conn=tx)
        store.insert("role_history", {
            "user_id": user_id, "old_role": None, "new_role": perms.SUPER_ADMIN,
            "changed_by": None, "changed_at": stamp, "reason": "bootstrap (create_super_admin)",
        }, conn=tx)
        store.audit("user.bootstrap_super_admin",
                    actor={"id": None, "username": "local-console", "role": None},
                    target_type="user", target_id=user_id, details={"username": username}, conn=tx)
    print(f"Super Admin '{username}' created.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
