"""
Access-control store: users, sessions, assets, assignments, maintenance
workflow, operations, notifications, settings and the audit log.

SQLite via the Python standard library, in a separate file from the
telemetry history (env MALE_UAV_ACCESS_DB, default
database/access_control.db). Schema changes are forward-only SQL
migrations in database/migrations/access_control, applied in order and
recorded in schema_migrations. Nothing here deletes data; append-only
tables are additionally protected by triggers (migration 002).
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from typing import Any, Dict, Iterable, List, Optional

from database.history_store import to_utc_iso, utc_now


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "access_control.db"
MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations" / "access_control"
GENESIS_HASH = "0" * 64


def now_iso() -> str:
    return to_utc_iso(utc_now())


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


class AccessStore:

    def __init__(self, path: Optional[str] = None):
        if path is None:
            path = os.environ.get("MALE_UAV_ACCESS_DB", str(DEFAULT_DB_PATH))
        self.path = str(path)
        self._lock = RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._migrate()

    # ------------------------------------------------------------ schema

    def _migrate(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                " version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            applied = {
                row["version"]
                for row in self._conn.execute("SELECT version FROM schema_migrations")
            }
        for script in sorted(MIGRATIONS_DIR.glob("*.sql")):
            version = script.stem
            if version in applied:
                continue
            with self._lock:
                self._conn.executescript(script.read_text(encoding="utf-8"))
                with self._conn:
                    self._conn.execute(
                        "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                        (version, now_iso()),
                    )

    def migrations(self) -> List[Dict[str, Any]]:
        return self.all("SELECT version, applied_at FROM schema_migrations ORDER BY version")

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ------------------------------------------------------------ helpers

    @contextmanager
    def transaction(self):
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def one(self, sql: str, params: Iterable[Any] = ()) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(sql, tuple(params)).fetchone()
        return dict(row) if row else None

    def all(self, sql: str, params: Iterable[Any] = ()) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(sql, tuple(params)).fetchall()
        return [dict(row) for row in rows]

    def scalar(self, sql: str, params: Iterable[Any] = ()) -> Any:
        with self._lock:
            row = self._conn.execute(sql, tuple(params)).fetchone()
        return row[0] if row else None

    def insert(self, table: str, values: Dict[str, Any], conn=None) -> None:
        columns = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        sql = f"INSERT INTO {table} ({columns}) VALUES ({marks})"
        if conn is not None:
            conn.execute(sql, tuple(values.values()))
            return
        with self.transaction() as tx:
            tx.execute(sql, tuple(values.values()))

    def update(self, table: str, key: str, key_value: Any,
               values: Dict[str, Any], conn=None) -> None:
        assignments = ", ".join(f"{column} = ?" for column in values)
        sql = f"UPDATE {table} SET {assignments} WHERE {key} = ?"
        params = tuple(values.values()) + (key_value,)
        if conn is not None:
            conn.execute(sql, params)
            return
        with self.transaction() as tx:
            tx.execute(sql, params)

    # ------------------------------------------------------------ secret

    def secret(self) -> bytes:
        """Per-installation random secret (CSRF token derivation)."""
        with self.transaction() as tx:
            row = tx.execute("SELECT value FROM meta WHERE key = 'server_secret'").fetchone()
            if row:
                return bytes.fromhex(row["value"])
            value = secrets.token_hex(32)
            tx.execute("INSERT INTO meta (key, value) VALUES ('server_secret', ?)", (value,))
            return bytes.fromhex(value)

    # ------------------------------------------------------------ audit

    def audit(
        self,
        action: str,
        outcome: str = "success",
        actor: Optional[Dict[str, Any]] = None,
        target_type: Optional[str] = None,
        target_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        conn=None,
    ) -> Dict[str, Any]:
        """Append one hash-chained audit entry."""

        actor = actor or {}
        entry = {
            "at": now_iso(),
            "actor_id": actor.get("id"),
            "actor_username": actor.get("username"),
            "actor_role": actor.get("role"),
            "action": action,
            "target_type": target_type,
            "target_id": None if target_id is None else str(target_id),
            "outcome": outcome,
            "details_json": _canonical(details) if details is not None else None,
            "ip": ip,
            "user_agent": (user_agent or "")[:300] or None,
        }

        def write(tx):
            row = tx.execute(
                "SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1"
            ).fetchone()
            prev_hash = row["entry_hash"] if row else GENESIS_HASH
            entry_hash = hashlib.sha256(
                (prev_hash + _canonical(entry)).encode("utf-8")
            ).hexdigest()
            values = {**entry, "prev_hash": prev_hash, "entry_hash": entry_hash}
            self.insert("audit_log", values, conn=tx)
            return values

        if conn is not None:
            return write(conn)
        with self.transaction() as tx:
            return write(tx)

    def verify_audit_chain(self) -> Dict[str, Any]:
        prev_hash = GENESIS_HASH
        count = 0
        with self._lock:
            rows = self._conn.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
        for row in rows:
            item = dict(row)
            entry = {key: item[key] for key in (
                "at", "actor_id", "actor_username", "actor_role", "action",
                "target_type", "target_id", "outcome", "details_json", "ip",
                "user_agent",
            )}
            expected = hashlib.sha256(
                (prev_hash + _canonical(entry)).encode("utf-8")
            ).hexdigest()
            if item["prev_hash"] != prev_hash or item["entry_hash"] != expected:
                return {"valid": False, "entries_checked": count, "broken_at_id": item["id"]}
            prev_hash = item["entry_hash"]
            count += 1
        return {"valid": True, "entries_checked": count, "broken_at_id": None}
