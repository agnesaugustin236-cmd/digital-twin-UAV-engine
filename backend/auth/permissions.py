"""
Role-based permission matrix (fixed in code, versioned with the source).

Roles never come from the client: the role of a request is read from the
users table on every request. SCOPED roles only see the UAVs, engines,
missions and tasks assigned to them (see backend.auth.context.Scope).
"""

from __future__ import annotations

from typing import Dict, FrozenSet, List

SUPER_ADMIN = "SUPER_ADMIN"
ADMIN = "ADMIN"
MAINTENANCE_MANAGER = "MAINTENANCE_MANAGER"
TECHNICIAN = "TECHNICIAN"
UAV_OPERATOR = "UAV_OPERATOR"
DATA_ANALYST = "DATA_ANALYST"
AUDITOR = "AUDITOR"
SERVICE = "SERVICE"        # API-key principal for telemetry ingestion scripts

ROLES = (
    SUPER_ADMIN, ADMIN, MAINTENANCE_MANAGER, TECHNICIAN,
    UAV_OPERATOR, DATA_ANALYST, AUDITOR,
)

ROLE_LABELS = {
    SUPER_ADMIN: "Super Admin",
    ADMIN: "Admin",
    MAINTENANCE_MANAGER: "Maintenance Manager",
    TECHNICIAN: "Technician",
    UAV_OPERATOR: "UAV Operator",
    DATA_ANALYST: "Data Analyst / Reliability Engineer",
    AUDITOR: "Auditor / Viewer",
    SERVICE: "Ingestion service",
}

SCOPED_ROLES = frozenset({TECHNICIAN, UAV_OPERATOR})

# Roles each role may create, edit, enable/disable, reset and assign.
MANAGEABLE_ROLES: Dict[str, FrozenSet[str]] = {
    SUPER_ADMIN: frozenset(ROLES),
    ADMIN: frozenset({MAINTENANCE_MANAGER, TECHNICIAN, UAV_OPERATOR, DATA_ANALYST}),
}


# ------------------------------------------------------------------ permissions

P = {
    # accounts
    "users.read": "List and view user accounts",
    "users.manage": "Create, edit, enable/disable, reset and change roles (within managed roles)",
    "apikeys.manage": "Create and revoke telemetry ingestion API keys",
    "settings.system.write": "Change system (security) settings",
    "settings.operational.write": "Change operational settings",
    "settings.read": "Read server settings",
    "config.read": "Read engine specification and model configuration",
    # assets
    "assets.read": "View UAVs, engines and missions",
    "assets.registry.manage": "Register and update UAVs and engines",
    "missions.manage": "Create and update missions",
    "assignments.manage": "Assign users to UAVs, engines and missions",
    "assignments.technician": "Assign technicians to engines",
    # monitoring
    "telemetry.read": "Live and historical telemetry and cycles",
    "health.read": "Engine health and health transitions",
    "analytics.read": "Anomaly, fault prediction, RUL, degradation, predicted vs actual",
    "events.read": "Fault / failure history with detection and recovery timestamps",
    "events.acknowledge": "Acknowledge alerts and events",
    "events.resolve": "Resolve, mark false positive, complete events",
    "telemetry.ingest": "Submit telemetry for processing",
    "simulate.run": "Fault and cyber-attack simulation",
    "analysis.compute": "Stateless analysis endpoints",
    "dataset.read": "Read the runtime training dataset",
    # maintenance
    "tasks.read.all": "View all maintenance tasks",
    "tasks.read.assigned": "View tasks assigned to me",
    "tasks.read.scoped": "View tasks on my assigned engines (read-only)",
    "tasks.manage": "Create, assign, re-prioritise and cancel tasks",
    "tasks.work": "Acknowledge, update, record findings, upload evidence, submit",
    "tasks.review": "Approve or reject submitted work",
    # operations
    "observations.create": "Submit operational observations",
    "observations.read.all": "View all observations",
    "escalations.create": "Escalate issues to Admin",
    "escalations.manage": "Handle escalations",
    "escalations.read.all": "View all escalations",
    # reports / audit
    "reports.read": "Operational reports and CSV export",
    "reports.maintenance": "Maintenance reports",
    "audit.read": "View the audit log",
    "notifications.read": "Own notifications",
}

_ALL = frozenset(P)

ROLE_PERMISSIONS: Dict[str, FrozenSet[str]] = {
    SUPER_ADMIN: _ALL - {"tasks.work", "tasks.read.assigned", "tasks.read.scoped",
                         "assignments.technician"},
    ADMIN: frozenset({
        "users.read", "users.manage", "settings.operational.write", "settings.read",
        "config.read", "assets.read", "missions.manage", "assignments.manage",
        "telemetry.read", "health.read", "analytics.read", "events.read",
        "events.acknowledge", "events.resolve", "telemetry.ingest", "simulate.run",
        "analysis.compute", "dataset.read", "tasks.read.all", "tasks.manage",
        "tasks.review", "observations.create", "observations.read.all",
        "escalations.create", "escalations.manage", "escalations.read.all",
        "reports.read", "reports.maintenance", "audit.read", "notifications.read",
    }),
    MAINTENANCE_MANAGER: frozenset({
        "config.read", "assets.read", "assignments.technician", "users.read",
        "telemetry.read", "health.read", "analytics.read", "events.read",
        "events.acknowledge", "events.resolve", "analysis.compute",
        "tasks.read.all", "tasks.manage", "tasks.review",
        "observations.read.all", "escalations.read.all",
        "reports.read", "reports.maintenance", "notifications.read",
    }),
    TECHNICIAN: frozenset({
        "config.read", "assets.read", "telemetry.read", "health.read",
        "analytics.read", "events.read", "events.acknowledge",
        "tasks.read.assigned", "tasks.work", "reports.read",
        "reports.maintenance", "notifications.read",
    }),
    UAV_OPERATOR: frozenset({
        "config.read", "assets.read", "telemetry.read", "health.read",
        "events.read", "events.acknowledge", "tasks.read.scoped",
        "observations.create", "escalations.create", "reports.read",
        "notifications.read",
    }),
    DATA_ANALYST: frozenset({
        "config.read", "assets.read", "telemetry.read", "health.read",
        "analytics.read", "events.read", "analysis.compute", "dataset.read",
        "tasks.read.all", "reports.read", "reports.maintenance",
        "notifications.read",
    }),
    AUDITOR: frozenset({
        "config.read", "settings.read", "assets.read", "users.read",
        "events.read", "tasks.read.all", "observations.read.all",
        "escalations.read.all", "reports.read", "reports.maintenance",
        "audit.read", "notifications.read",
    }),
    SERVICE: frozenset({"telemetry.ingest", "dataset.read"}),
}

# Event categories a UAV operator may read (health / faults / alerts only).
OPERATOR_EVENT_CATEGORIES = frozenset({"health", "alert", "fault", "actual_fault", "maintenance"})


# ------------------------------------------------------------------ frontend pages

# Page -> permission needed to show it. The backend enforces the data;
# this only decides which sidebar entries a role sees.
PAGE_PERMISSIONS = {
    "workspace": "notifications.read",     # role home page
    "dashboard": "analytics.read",
    "telemetry": "telemetry.read",
    "health": "health.read",
    "anomaly": "analytics.read",
    "fault": "analytics.read",
    "rul": "analytics.read",
    "degradation": "analytics.read",
    "cyber": "analytics.read",
    "maintenance": "analytics.read",
    "alerts": "events.read",
    "reports": "reports.read",
    "settings": "notifications.read",
    "users": "users.read",
    "assets": "assets.read",
    "tasks": ("tasks.read.all", "tasks.read.assigned", "tasks.read.scoped"),
    "operations": ("observations.create", "observations.read.all", "escalations.manage"),
    "notifications": "notifications.read",
    "audit": "audit.read",
    "server-settings": "settings.read",
    "profile": "notifications.read",
}

# Pages that call unscoped endpoints and so are hidden from scoped roles.
UNSCOPED_PAGES = frozenset({"dashboard", "cyber"})

# Existing pages built on analytics payloads (cycle history, report
# summary) that operators are refused; their workspace page shows
# health status, health transitions and alerts instead.
ROLE_HIDDEN_PAGES = {
    UAV_OPERATOR: frozenset({"health", "reports"}),
}


def permissions_for(role: str) -> FrozenSet[str]:
    return ROLE_PERMISSIONS.get(role, frozenset())


def has(role: str, permission: str) -> bool:
    return permission in permissions_for(role)


def pages_for(role: str) -> List[str]:
    perms = permissions_for(role)
    pages = []
    for page, needed in PAGE_PERMISSIONS.items():
        options = needed if isinstance(needed, tuple) else (needed,)
        if not any(option in perms for option in options):
            continue
        if role in SCOPED_ROLES and page in UNSCOPED_PAGES:
            continue
        if page in ROLE_HIDDEN_PAGES.get(role, ()):
            continue
        pages.append(page)
    return pages


def can_manage(actor_role: str, target_role: str) -> bool:
    return target_role in MANAGEABLE_ROLES.get(actor_role, frozenset())


def matrix() -> Dict[str, Dict[str, bool]]:
    return {perm: {role: perm in permissions_for(role) for role in ROLES} for perm in P}
