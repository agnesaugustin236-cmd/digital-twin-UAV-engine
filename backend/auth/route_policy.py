"""
Authorization policy for the pre-existing engine and history routes.

Attached as a router-level dependency in backend/main.py, so the route
functions themselves are unchanged. Every route must have an entry:
a route that is missing is refused (default deny), and a test asserts
that the table covers every registered route.

Scope rules for TECHNICIAN / UAV_OPERATOR:
    engine_query   ?engine_id= is required and must be assigned
    engine_path    {engine_id} path parameter must be assigned
    mission_path   {mission_id} path parameter must be assigned
    event          the event's engine_id must be assigned
    none           route is refused for scoped roles
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from fastapi import Depends, HTTPException, Request

from backend.auth import permissions as perms
from backend.auth.context import (
    Principal, audit, check_engine, check_mission, deny, get_principal,
)


# (method, path) -> (permission(s), scope rule)
POLICY: Dict[Tuple[str, str], Tuple[Tuple[str, ...], str]] = {
    # ----- engine.py
    ("GET", "/api/engine/"): (("config.read",), "any"),
    ("GET", "/api/engine/training-data"): (("dataset.read",), "none"),
    ("POST", "/api/engine/telemetry"): (("telemetry.ingest",), "none"),
    ("GET", "/api/engine/telemetry"): (("dataset.read",), "none"),
    ("GET", "/api/engine/telemetry/latest"): (("telemetry.read",), "engine_query"),
    ("GET", "/api/engine/telemetry/engine/{engine_id}"): (("telemetry.read",), "engine_path"),
    ("GET", "/api/engine/telemetry/mission/{mission_id}"): (("telemetry.read",), "mission_path"),
    ("POST", "/api/engine/health"): (("analysis.compute",), "none"),
    ("GET", "/api/engine/simulate/faults"): (("analytics.read",), "any"),
    ("POST", "/api/engine/simulate/fault"): (("simulate.run",), "none"),
    ("GET", "/api/engine/simulate/cyber/attacks"): (("analytics.read",), "any"),
    ("POST", "/api/engine/simulate/cyber"): (("simulate.run",), "none"),
    ("POST", "/api/engine/telemetry/process"): (("telemetry.ingest",), "none"),
    ("POST", "/api/engine/degradation"): (("analysis.compute",), "none"),
    ("POST", "/api/engine/rul"): (("analysis.compute",), "none"),
    ("POST", "/api/engine/explain"): (("analysis.compute",), "none"),
    ("POST", "/api/engine/maintenance"): (("analysis.compute",), "none"),
    ("POST", "/api/engine/analyze"): (("telemetry.ingest",), "none"),
    # ----- history.py
    ("GET", "/api/engine/history/cycles"): (("telemetry.read",), "engine_query"),
    ("GET", "/api/engine/telemetry/history"): (("telemetry.read",), "engine_query"),
    ("GET", "/api/engine/telemetry/stats"): (("telemetry.read",), "engine_query"),
    ("GET", "/api/engine/health/transitions"): (("health.read",), "engine_query"),
    ("GET", "/api/engine/degradation/transitions"): (("analytics.read",), "engine_query"),
    ("GET", "/api/engine/fault/evaluation"): (("analytics.read",), "engine_query"),
    ("GET", "/api/engine/events/summary"): (("events.read",), "none"),
    ("GET", "/api/engine/events"): (("events.read",), "engine_query"),
    ("GET", "/api/engine/events/{event_id}"): (("events.read",), "event"),
    ("POST", "/api/engine/events/{event_id}/action"): (("events.acknowledge", "events.resolve"), "event"),
    ("GET", "/api/engine/reports/summary"): (("reports.read",), "engine_query"),
    ("GET", "/api/engine/reports/export.csv"): (("reports.read",), "engine_query"),
    ("GET", "/api/engine/config"): (("config.read",), "any"),
}

# Routes whose payload carries analytics (anomaly, fault prediction, RUL,
# degradation) columns: refused to UAV operators, who see telemetry,
# health and alerts only. /telemetry/history and /health/transitions
# serve their live view instead.
OPERATOR_EXCLUDED = {
    "/api/engine/history/cycles",
    "/api/engine/reports/summary",
}

# Audited when they succeed (state changes / data export).
AUDITED = {
    ("POST", "/api/engine/simulate/fault"): "simulation.fault",
    ("POST", "/api/engine/simulate/cyber"): "simulation.cyber",
    ("POST", "/api/engine/events/{event_id}/action"): "event.action",
    ("GET", "/api/engine/reports/export.csv"): "report.export",
}


def _event_engine(event_id: str) -> Optional[str]:
    from backend.history_recorder import get_recorder
    event = get_recorder().store.get_event(event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found.")
    return event.get("engine_id")


async def enforce_route_policy(
    request: Request, principal: Principal = Depends(get_principal)
) -> Principal:
    route = request.scope.get("route")
    path = getattr(route, "path", None) or request.url.path
    key = (request.method, path)
    rule = POLICY.get(key)
    if rule is None:
        raise deny(request, principal, "No access policy for this route.")

    needed, scope_rule = rule
    if not any(principal.can(p) for p in needed):
        raise deny(request, principal,
                   f"Role {principal.role} lacks permission: {' or '.join(needed)}.")

    body = None
    if key == ("POST", "/api/engine/events/{event_id}/action"):
        try:
            body = await request.json()
        except Exception:
            body = {}
        action = str((body or {}).get("action", "")).strip().lower()
        wanted = "events.acknowledge" if action == "acknowledge" else "events.resolve"
        if not principal.can(wanted):
            raise deny(request, principal, f"Role {principal.role} may not '{action}' events.")

    if principal.scoped:
        params = request.path_params
        if scope_rule == "none":
            raise deny(request, principal, "This data is not available to scoped roles.")
        if scope_rule == "engine_query":
            check_engine(request, principal, request.query_params.get("engine_id"))
        elif scope_rule == "engine_path":
            check_engine(request, principal, params.get("engine_id"))
        elif scope_rule == "mission_path":
            check_mission(request, principal, params.get("mission_id"))
        elif scope_rule == "event":
            check_engine(request, principal, _event_engine(params.get("event_id")))

        if principal.role == perms.UAV_OPERATOR and path in OPERATOR_EXCLUDED:
            raise deny(request, principal, "Analytics data is not available to operators.")

        if principal.role == perms.UAV_OPERATOR and path in (
            "/api/engine/events", "/api/engine/reports/export.csv"
        ):
            category = request.query_params.get("category")
            dataset = request.query_params.get("dataset")
            if path.endswith("export.csv") and dataset not in (None, "telemetry", "events"):
                raise deny(request, principal, "Operators may export telemetry or permitted events only.")
            if path.endswith("export.csv") and dataset == "events" and not category:
                raise deny(request, principal, "Operators must export a permitted event category.")
            if category:
                requested = {c.strip() for c in category.split(",") if c.strip()}
                if not requested <= perms.OPERATOR_EVENT_CATEGORIES:
                    raise deny(request, principal, "Event category not permitted for operators.")
            elif path == "/api/engine/events":
                raise deny(request, principal, "Operators must request a permitted event category.")

    action_name = AUDITED.get(key)
    if action_name:
        details = {"query": dict(request.query_params), "path": dict(request.path_params)}
        if body:
            details["body"] = {k: body.get(k) for k in ("action", "note") if k in body}
        # Recorded when authorised, before the route runs.
        audit(request, principal, action_name, outcome="authorized", target_type="route",
              target_id=f"{request.method} {request.url.path}", details=details)
    return principal
