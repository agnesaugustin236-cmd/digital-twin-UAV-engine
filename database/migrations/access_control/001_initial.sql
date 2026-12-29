-- MALE UAV Digital Twin - access control, workflow and audit schema.
-- Migration 001. Forward-only: never drops or rewrites existing data.
-- All timestamps are ISO-8601 UTC strings (microsecond precision).
-- Tables marked APPEND-ONLY are never updated or deleted by the code.

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- ---------------------------------------------------------- users

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT,
    role TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    must_change_password INTEGER NOT NULL DEFAULT 1,
    failed_login_count INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT,
    last_login_at TEXT,
    password_changed_at TEXT,
    created_at TEXT NOT NULL,
    created_by TEXT,
    updated_at TEXT NOT NULL,
    updated_by TEXT
);

-- APPEND-ONLY
CREATE TABLE IF NOT EXISTS role_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL REFERENCES users(id),
    old_role TEXT,
    new_role TEXT NOT NULL,
    changed_by TEXT,
    changed_at TEXT NOT NULL,
    reason TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,
    revoked_reason TEXT,
    ip TEXT,
    user_agent TEXT
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id, revoked_at);

CREATE TABLE IF NOT EXISTS api_keys (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    prefix TEXT NOT NULL,
    key_hash TEXT NOT NULL UNIQUE,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_used_at TEXT,
    revoked_by TEXT,
    revoked_at TEXT
);

-- ---------------------------------------------------------- assets

CREATE TABLE IF NOT EXISTS uavs (
    id TEXT PRIMARY KEY,
    uav_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    model TEXT,
    status TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_by TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS engines (
    id TEXT PRIMARY KEY,
    engine_code TEXT NOT NULL UNIQUE,      -- equals telemetry engine_id
    uav_code TEXT REFERENCES uavs(uav_code),
    model TEXT,
    serial_number TEXT,
    status TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_by TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS missions (
    id TEXT PRIMARY KEY,
    mission_code TEXT NOT NULL UNIQUE,     -- equals telemetry mission_id
    uav_code TEXT REFERENCES uavs(uav_code),
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    planned_start TEXT,
    planned_end TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_by TEXT,
    updated_at TEXT NOT NULL
);

-- Revocation sets revoked_*; rows are never deleted.
CREATE TABLE IF NOT EXISTS assignments (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    scope_type TEXT NOT NULL,              -- uav | engine | mission
    scope_code TEXT NOT NULL,
    note TEXT,
    granted_by TEXT NOT NULL,
    granted_at TEXT NOT NULL,
    revoked_by TEXT,
    revoked_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_assignments_user ON assignments (user_id, revoked_at);

-- ---------------------------------------------------------- maintenance

CREATE TABLE IF NOT EXISTS maintenance_tasks (
    id TEXT PRIMARY KEY,
    task_number INTEGER NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT,
    engine_code TEXT NOT NULL,
    source_event_id TEXT,
    priority TEXT NOT NULL,
    due_at TEXT,
    status TEXT NOT NULL,
    assigned_to TEXT REFERENCES users(id),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_assignee ON maintenance_tasks (assigned_to, status);

-- APPEND-ONLY
CREATE TABLE IF NOT EXISTS task_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL REFERENCES maintenance_tasks(id),
    at TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    actor_username TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT,
    details_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_task_history_task ON task_history (task_id, id);

-- APPEND-ONLY (each submission is a new row)
CREATE TABLE IF NOT EXISTS inspection_submissions (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES maintenance_tasks(id),
    sequence INTEGER NOT NULL,
    submitted_by TEXT NOT NULL,
    submitted_at TEXT NOT NULL,
    findings TEXT NOT NULL,
    completion_report TEXT NOT NULL
);

-- APPEND-ONLY (one review per submission)
CREATE TABLE IF NOT EXISTS submission_reviews (
    id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL UNIQUE REFERENCES inspection_submissions(id),
    decision TEXT NOT NULL,                -- APPROVED | REJECTED
    comment TEXT,
    reviewed_by TEXT NOT NULL,
    reviewed_at TEXT NOT NULL
);

-- submission_id is set once, when the pending evidence is submitted.
CREATE TABLE IF NOT EXISTS evidence (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES maintenance_tasks(id),
    submission_id TEXT REFERENCES inspection_submissions(id),
    uploaded_by TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    original_name TEXT NOT NULL,
    content_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    stored_name TEXT NOT NULL
);

-- ---------------------------------------------------------- operations

-- APPEND-ONLY
CREATE TABLE IF NOT EXISTS observations (
    id TEXT PRIMARY KEY,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    uav_code TEXT,
    engine_code TEXT,
    mission_code TEXT,
    severity TEXT NOT NULL,
    text TEXT NOT NULL,
    linked_event_id TEXT
);

CREATE TABLE IF NOT EXISTS escalations (
    id TEXT PRIMARY KEY,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    observation_id TEXT REFERENCES observations(id),
    linked_event_id TEXT,
    uav_code TEXT,
    engine_code TEXT,
    mission_code TEXT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- APPEND-ONLY
CREATE TABLE IF NOT EXISTS escalation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    escalation_id TEXT NOT NULL REFERENCES escalations(id),
    at TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    actor_username TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    comment TEXT
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT,
    ref_type TEXT,
    ref_id TEXT,
    read_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications (user_id, read_at);

-- ---------------------------------------------------------- settings

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_by TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- APPEND-ONLY
CREATE TABLE IF NOT EXISTS settings_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL,
    old_value_json TEXT,
    new_value_json TEXT NOT NULL,
    changed_by TEXT NOT NULL,
    changed_at TEXT NOT NULL
);

-- ---------------------------------------------------------- audit

-- APPEND-ONLY, hash-chained: entry_hash = sha256(prev_hash + canonical entry)
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id TEXT,
    actor_username TEXT,
    actor_role TEXT,
    action TEXT NOT NULL,
    target_type TEXT,
    target_id TEXT,
    outcome TEXT NOT NULL,                 -- success | denied | failed
    details_json TEXT,
    ip TEXT,
    user_agent TEXT,
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_at ON audit_log (at);
CREATE INDEX IF NOT EXISTS idx_audit_actor ON audit_log (actor_id, at);
