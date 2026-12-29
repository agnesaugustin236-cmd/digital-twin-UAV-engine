"""Workflow notifications (stored per user, written inside the caller's transaction)."""

from __future__ import annotations

from typing import Iterable, Optional
from uuid import uuid4

from database.access_store import now_iso


def notify_users(tx, user_ids: Iterable[str], kind: str, title: str,
                 body: Optional[str] = None, ref_type: Optional[str] = None,
                 ref_id: Optional[str] = None) -> int:
    count = 0
    stamp = now_iso()
    for user_id in dict.fromkeys(u for u in user_ids if u):
        tx.execute(
            "INSERT INTO notifications (id, user_id, created_at, kind, title, body, ref_type, ref_id, read_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
            (str(uuid4()), user_id, stamp, kind, title[:200], (body or "")[:1000] or None, ref_type, ref_id),
        )
        count += 1
    return count


def notify_roles(tx, roles: Iterable[str], kind: str, title: str,
                 body: Optional[str] = None, ref_type: Optional[str] = None,
                 ref_id: Optional[str] = None, exclude: Optional[str] = None) -> int:
    roles = list(roles)
    marks = ",".join("?" for _ in roles)
    rows = tx.execute(
        f"SELECT id FROM users WHERE is_active = 1 AND role IN ({marks})", roles
    ).fetchall()
    return notify_users(tx, [r["id"] for r in rows if r["id"] != exclude],
                        kind, title, body, ref_type, ref_id)
