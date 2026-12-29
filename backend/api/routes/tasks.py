"""
Maintenance task workflow (/api/engine/tasks).

    OPEN -> ASSIGNED -> ACKNOWLEDGED -> IN_PROGRESS <-> ON_HOLD
         -> SUBMITTED -> APPROVED            (closed)
                      -> REJECTED -> IN_PROGRESS (rework) -> SUBMITTED ...
    any state except APPROVED / CANCELLED -> CANCELLED (manager)

Every step appends a task_history row (who, role, when, from -> to).
Submissions and reviews are separate append-only rows, so a later
status never overwrites an earlier one. A reviewer can never review
work they submitted or were assigned.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.auth import permissions as perms
from backend.auth.context import Principal, deny, get_access_store, require
from backend.auth.settings_registry import get_setting
from backend.api.routes.notify import notify_roles, notify_users
from database.access_store import now_iso
from database.history_store import to_utc, to_utc_iso, utc_now

router = APIRouter(prefix="/api/engine", tags=["Maintenance Tasks"])

PRIORITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
CLOSED = ("APPROVED", "CANCELLED")
WORK_STATES = ("ACKNOWLEDGED", "IN_PROGRESS", "ON_HOLD", "REJECTED")
TECH_TRANSITIONS = {
    ("ACKNOWLEDGED", "IN_PROGRESS"), ("IN_PROGRESS", "ON_HOLD"),
    ("ON_HOLD", "IN_PROGRESS"), ("REJECTED", "IN_PROGRESS"),
}
EVIDENCE_DIR = Path(os.environ.get(
    "MALE_UAV_EVIDENCE_DIR",
    str(Path(__file__).resolve().parents[3] / "database" / "evidence"),
))
MAX_EVIDENCE_BYTES = 10 * 1024 * 1024
EVIDENCE_TYPES = {
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "application/pdf": (b"%PDF-", ".pdf"),
    "text/plain": (None, ".txt"),
}

ANY_READ = ("tasks.read.all", "tasks.read.assigned", "tasks.read.scoped")


# ------------------------------------------------------------------ helpers

def _history(tx, task_id: str, principal: Principal, action: str,
             from_status: Optional[str], to_status: Optional[str],
             details: Optional[Dict[str, Any]] = None) -> None:
    tx.execute(
        "INSERT INTO task_history (task_id, at, actor_id, actor_username, actor_role, action, "
        "from_status, to_status, details_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (task_id, now_iso(), principal.id, principal.username, principal.role, action,
         from_status, to_status, json.dumps(details) if details else None))


def _audit(tx, request: Request, principal: Principal, action: str, task_id: str,
           details: Dict[str, Any]) -> None:
    get_access_store().audit(
        action, actor=principal.actor(), target_type="task", target_id=task_id,
        details=details, ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), conn=tx)


def _visibility(principal: Principal):
    if principal.can("tasks.read.all"):
        return "", []
    if principal.can("tasks.read.assigned"):
        return ("(t.assigned_to = ? OR t.id IN (SELECT task_id FROM inspection_submissions "
                "WHERE submitted_by = ?))"), [principal.id, principal.id]
    if principal.can("tasks.read.scoped"):
        scope = principal.scope()
        engines = sorted(scope.engines) if scope is not None else []
        if not engines:
            return "1 = 0", []
        return f"t.engine_code IN ({','.join('?' for _ in engines)})", engines
    return "1 = 0", []


TASK_SELECT = (
    "SELECT t.*, a.username AS assigned_username, a.full_name AS assigned_name, "
    "c.username AS created_by_username FROM maintenance_tasks t "
    "LEFT JOIN users a ON a.id = t.assigned_to LEFT JOIN users c ON c.id = t.created_by"
)


def _load_task(request: Request, principal: Principal, task_id: str) -> Dict[str, Any]:
    visible, params = _visibility(principal)
    where = "t.id = ?" + (f" AND {visible}" if visible else "")
    task = get_access_store().one(f"{TASK_SELECT} WHERE {where}", [task_id] + params)
    if task is None:
        exists = get_access_store().one("SELECT 1 FROM maintenance_tasks WHERE id = ?", (task_id,))
        if exists:
            raise deny(request, principal, "You do not have access to this task.")
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


def _require_assignee(request: Request, principal: Principal, task: Dict[str, Any]) -> None:
    if not principal.can("tasks.work") or task["assigned_to"] != principal.id:
        raise deny(request, principal, "Only the assigned technician can do this.")


def _technician(user_id: str) -> Dict[str, Any]:
    user = get_access_store().one("SELECT * FROM users WHERE id = ?", (user_id,))
    if user is None or not user["is_active"] or user["role"] != perms.TECHNICIAN:
        raise HTTPException(status_code=400, detail="Tasks can only be assigned to an active technician.")
    return user


def _due(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        return to_utc_iso(to_utc(value))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid due_at: expected ISO-8601.")


def _set_status(tx, task: Dict[str, Any], status: str, extra: Optional[Dict[str, Any]] = None):
    values = {"status": status, "updated_at": now_iso(), **(extra or {})}
    get_access_store().update("maintenance_tasks", "id", task["id"], values, conn=tx)


# ------------------------------------------------------------------ models

class TaskCreate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    engine_code: Optional[str] = Field(default=None, max_length=64)
    source_event_id: Optional[str] = Field(default=None, max_length=64)
    priority: str = "MEDIUM"
    due_at: Optional[str] = None
    assigned_to: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    priority: Optional[str] = None
    due_at: Optional[str] = None


class AssignIn(BaseModel):
    assigned_to: str
    note: Optional[str] = Field(default=None, max_length=500)


class StatusIn(BaseModel):
    status: str
    note: Optional[str] = Field(default=None, max_length=1000)


class FindingIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class SubmitIn(BaseModel):
    findings: str = Field(min_length=1, max_length=8000)
    completion_report: str = Field(min_length=1, max_length=8000)


class ReviewIn(BaseModel):
    decision: str
    comment: Optional[str] = Field(default=None, max_length=2000)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


# ------------------------------------------------------------------ read

@router.get("/tasks")
def list_tasks(status: Optional[str] = None, engine: Optional[str] = None,
               assigned_to: Optional[str] = None, open_only: bool = False,
               principal: Principal = Depends(require(*ANY_READ))):
    visible, params = _visibility(principal)
    clauses = [visible] if visible else []
    if status:
        statuses = [s.strip().upper() for s in status.split(",") if s.strip()]
        clauses.append(f"t.status IN ({','.join('?' for _ in statuses)})")
        params += statuses
    if engine:
        clauses.append("t.engine_code = ?")
        params.append(engine)
    if assigned_to:
        clauses.append("t.assigned_to = ?")
        params.append(assigned_to)
    if open_only:
        clauses.append("t.status NOT IN ('APPROVED', 'CANCELLED')")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    tasks = get_access_store().all(f"{TASK_SELECT} {where} ORDER BY t.task_number DESC", params)
    now = utc_now()
    for task in tasks:
        task["overdue"] = bool(task["due_at"] and task["status"] not in CLOSED
                               and to_utc(task["due_at"]) < now)
    return {"success": True, "count": len(tasks), "tasks": tasks,
            "can_manage": principal.can("tasks.manage"),
            "can_review": principal.can("tasks.review"),
            "can_work": principal.can("tasks.work")}


@router.get("/tasks/{task_id}")
def get_task(task_id: str, request: Request,
             principal: Principal = Depends(require(*ANY_READ))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    history = store.all("SELECT * FROM task_history WHERE task_id = ? ORDER BY id", (task_id,))
    for row in history:
        row["details"] = json.loads(row.pop("details_json")) if row.get("details_json") else None
    submissions = store.all(
        "SELECT s.*, u.username AS submitted_by_username, r.decision, r.comment AS review_comment, "
        "r.reviewed_at, ru.username AS reviewed_by_username FROM inspection_submissions s "
        "JOIN users u ON u.id = s.submitted_by LEFT JOIN submission_reviews r ON r.submission_id = s.id "
        "LEFT JOIN users ru ON ru.id = r.reviewed_by WHERE s.task_id = ? ORDER BY s.sequence", (task_id,))
    evidence = store.all(
        "SELECT e.id, e.submission_id, e.uploaded_at, e.original_name, e.content_type, e.size_bytes, "
        "e.sha256, u.username AS uploaded_by_username FROM evidence e JOIN users u ON u.id = e.uploaded_by "
        "WHERE e.task_id = ? ORDER BY e.uploaded_at", (task_id,))
    source_event = None
    if task["source_event_id"]:
        from backend.history_recorder import get_recorder
        from database.event_tracker import present_event
        event = get_recorder().store.get_event(task["source_event_id"])
        source_event = present_event(event) if event else None
    is_assignee = task["assigned_to"] == principal.id
    return {
        "success": True, "task": task, "history": history, "submissions": submissions,
        "evidence": evidence, "source_event": source_event,
        "actions": {
            "manage": principal.can("tasks.manage") and task["status"] not in CLOSED,
            "review": principal.can("tasks.review") and task["status"] == "SUBMITTED"
            and not is_assignee and not any(s["submitted_by"] == principal.id for s in submissions),
            "work": principal.can("tasks.work") and is_assignee,
        },
    }


# ------------------------------------------------------------------ manage

@router.post("/tasks")
def create_task(body: TaskCreate, request: Request,
                principal: Principal = Depends(require("tasks.manage"))):
    store = get_access_store()
    priority = body.priority.upper()
    if priority not in PRIORITIES:
        raise HTTPException(status_code=400, detail=f"priority must be one of {', '.join(PRIORITIES)}.")
    engine_code = (body.engine_code or "").strip() or None
    if body.source_event_id:
        from backend.history_recorder import get_recorder
        event = get_recorder().store.get_event(body.source_event_id)
        if event is None:
            raise HTTPException(status_code=400, detail="source_event_id does not exist.")
        if engine_code and event.get("engine_id") and event["engine_id"] != engine_code:
            raise HTTPException(status_code=400, detail="Event belongs to a different engine.")
        engine_code = engine_code or event.get("engine_id")
    if not engine_code:
        raise HTTPException(status_code=400, detail="engine_code or source_event_id is required.")
    if store.one("SELECT 1 FROM engines WHERE engine_code = ?", (engine_code,)) is None:
        raise HTTPException(status_code=400, detail=f"Engine {engine_code} is not registered.")
    due_at = _due(body.due_at)
    if due_at is None:
        days = int(get_setting(store, "operations.task_default_due_days"))
        due_at = to_utc_iso(utc_now() + timedelta(days=days))
    assignee = _technician(body.assigned_to) if body.assigned_to else None

    task_id = str(uuid4())
    stamp = now_iso()
    with store.transaction() as tx:
        number = (tx.execute("SELECT COALESCE(MAX(task_number), 0) + 1 FROM maintenance_tasks")
                  .fetchone()[0])
        status = "ASSIGNED" if assignee else "OPEN"
        store.insert("maintenance_tasks", {
            "id": task_id, "task_number": number, "title": body.title.strip(),
            "description": body.description, "engine_code": engine_code,
            "source_event_id": body.source_event_id, "priority": priority, "due_at": due_at,
            "status": status, "assigned_to": assignee["id"] if assignee else None,
            "created_by": principal.id, "created_at": stamp, "updated_at": stamp}, conn=tx)
        _history(tx, task_id, principal, "created", None, "OPEN", {
            "title": body.title, "priority": priority, "due_at": due_at,
            "engine_code": engine_code, "source_event_id": body.source_event_id})
        _audit(tx, request, principal, "task.create", task_id,
               {"task_number": number, "engine_code": engine_code, "priority": priority})
        if assignee:
            _history(tx, task_id, principal, "assigned", "OPEN", "ASSIGNED",
                     {"assigned_to": assignee["username"]})
            _audit(tx, request, principal, "task.assign", task_id, {"assigned_to": assignee["username"]})
            notify_users(tx, [assignee["id"]], "task_assigned", f"Task #{number} assigned to you",
                         body.title, "task", task_id)
    return {"success": True, "task": store.one(f"{TASK_SELECT} WHERE t.id = ?", (task_id,))}


@router.post("/tasks/{task_id}/assign")
def assign_task(task_id: str, body: AssignIn, request: Request,
                principal: Principal = Depends(require("tasks.manage"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    if task["status"] in CLOSED + ("SUBMITTED",):
        raise HTTPException(status_code=409, detail=f"Cannot assign a {task['status']} task.")
    assignee = _technician(body.assigned_to)
    if assignee["id"] == task["assigned_to"]:
        raise HTTPException(status_code=400, detail="Task is already assigned to this technician.")
    with store.transaction() as tx:
        _set_status(tx, task, "ASSIGNED", {"assigned_to": assignee["id"]})
        _history(tx, task_id, principal, "reassigned" if task["assigned_to"] else "assigned",
                 task["status"], "ASSIGNED", {"assigned_to": assignee["username"],
                                              "previous": task["assigned_username"], "note": body.note})
        _audit(tx, request, principal, "task.assign", task_id,
               {"assigned_to": assignee["username"], "previous": task["assigned_username"]})
        notify_users(tx, [assignee["id"]], "task_assigned",
                     f"Task #{task['task_number']} assigned to you", task["title"], "task", task_id)
        if task["assigned_to"]:
            notify_users(tx, [task["assigned_to"]], "task_unassigned",
                         f"Task #{task['task_number']} reassigned", task["title"], "task", task_id)
    return {"success": True, "task": store.one(f"{TASK_SELECT} WHERE t.id = ?", (task_id,))}


@router.post("/tasks/{task_id}/update")
def update_task(task_id: str, body: TaskUpdate, request: Request,
                principal: Principal = Depends(require("tasks.manage"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    if task["status"] in CLOSED:
        raise HTTPException(status_code=409, detail="Closed tasks cannot be changed.")
    changes: Dict[str, Any] = {}
    if body.title is not None:
        changes["title"] = body.title.strip()
    if body.description is not None:
        changes["description"] = body.description
    if body.priority is not None:
        if body.priority.upper() not in PRIORITIES:
            raise HTTPException(status_code=400, detail="Invalid priority.")
        changes["priority"] = body.priority.upper()
    if body.due_at is not None:
        changes["due_at"] = _due(body.due_at)
    if not changes:
        raise HTTPException(status_code=400, detail="Nothing to change.")
    before = {k: task[k] for k in changes}
    with store.transaction() as tx:
        store.update("maintenance_tasks", "id", task_id, {**changes, "updated_at": now_iso()}, conn=tx)
        _history(tx, task_id, principal, "updated", task["status"], task["status"],
                 {"before": before, "after": changes})
        _audit(tx, request, principal, "task.update", task_id, {"before": before, "after": changes})
    return {"success": True, "task": store.one(f"{TASK_SELECT} WHERE t.id = ?", (task_id,))}


@router.post("/tasks/{task_id}/cancel")
def cancel_task(task_id: str, body: ReasonIn, request: Request,
                principal: Principal = Depends(require("tasks.manage"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    if task["status"] in CLOSED:
        raise HTTPException(status_code=409, detail=f"Task is already {task['status']}.")
    with store.transaction() as tx:
        _set_status(tx, task, "CANCELLED")
        _history(tx, task_id, principal, "cancelled", task["status"], "CANCELLED", {"reason": body.reason})
        _audit(tx, request, principal, "task.cancel", task_id, {"reason": body.reason})
        notify_users(tx, [task["assigned_to"]], "task_cancelled",
                     f"Task #{task['task_number']} cancelled", body.reason, "task", task_id)
    return {"success": True}


# ------------------------------------------------------------------ technician work

@router.post("/tasks/{task_id}/acknowledge")
def acknowledge_task(task_id: str, request: Request,
                     principal: Principal = Depends(require("tasks.work"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    _require_assignee(request, principal, task)
    if task["status"] != "ASSIGNED":
        raise HTTPException(status_code=409, detail=f"Only ASSIGNED tasks can be acknowledged (is {task['status']}).")
    with store.transaction() as tx:
        _set_status(tx, task, "ACKNOWLEDGED")
        _history(tx, task_id, principal, "acknowledged", "ASSIGNED", "ACKNOWLEDGED")
        _audit(tx, request, principal, "task.acknowledge", task_id, {})
    return {"success": True}


@router.post("/tasks/{task_id}/status")
def update_status(task_id: str, body: StatusIn, request: Request,
                  principal: Principal = Depends(require("tasks.work"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    _require_assignee(request, principal, task)
    target = body.status.upper()
    if (task["status"], target) not in TECH_TRANSITIONS:
        raise HTTPException(status_code=409, detail=f"Cannot move from {task['status']} to {target}.")
    with store.transaction() as tx:
        _set_status(tx, task, target)
        _history(tx, task_id, principal, "status_changed", task["status"], target, {"note": body.note})
        _audit(tx, request, principal, "task.status", task_id,
               {"from": task["status"], "to": target, "note": body.note})
    return {"success": True}


@router.post("/tasks/{task_id}/findings")
def record_finding(task_id: str, body: FindingIn, request: Request,
                   principal: Principal = Depends(require("tasks.work"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    _require_assignee(request, principal, task)
    if task["status"] not in WORK_STATES:
        raise HTTPException(status_code=409, detail="Findings can be recorded while the task is being worked.")
    with store.transaction() as tx:
        _history(tx, task_id, principal, "finding_recorded", task["status"], task["status"],
                 {"text": body.text})
        _audit(tx, request, principal, "task.finding", task_id, {"length": len(body.text)})
    return {"success": True}


@router.post("/tasks/{task_id}/evidence")
async def upload_evidence(task_id: str, request: Request, file: UploadFile = File(...),
                          principal: Principal = Depends(require("tasks.work"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    _require_assignee(request, principal, task)
    if task["status"] not in WORK_STATES:
        raise HTTPException(status_code=409, detail="Evidence can be uploaded while the task is being worked.")
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type not in EVIDENCE_TYPES:
        raise HTTPException(status_code=415, detail="Allowed evidence types: PNG, JPEG, PDF, plain text.")
    data = await file.read(MAX_EVIDENCE_BYTES + 1)
    if len(data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=413, detail="Evidence file is larger than 10 MB.")
    if not data:
        raise HTTPException(status_code=400, detail="Empty file.")
    magic, extension = EVIDENCE_TYPES[content_type]
    if magic and not data.startswith(magic):
        raise HTTPException(status_code=415, detail="File content does not match its declared type.")
    if content_type == "text/plain":
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code=415, detail="Text evidence must be UTF-8.")

    evidence_id = str(uuid4())
    stored_name = f"{evidence_id}{extension}"
    folder = EVIDENCE_DIR / task_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / stored_name).write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    original = Path(file.filename or "evidence").name[:200]
    with store.transaction() as tx:
        store.insert("evidence", {
            "id": evidence_id, "task_id": task_id, "submission_id": None,
            "uploaded_by": principal.id, "uploaded_at": now_iso(), "original_name": original,
            "content_type": content_type, "size_bytes": len(data), "sha256": digest,
            "stored_name": stored_name}, conn=tx)
        _history(tx, task_id, principal, "evidence_uploaded", task["status"], task["status"],
                 {"evidence_id": evidence_id, "name": original, "sha256": digest, "size": len(data)})
        _audit(tx, request, principal, "task.evidence.upload", task_id,
               {"evidence_id": evidence_id, "sha256": digest, "size": len(data)})
    return {"success": True, "evidence_id": evidence_id, "sha256": digest}


@router.get("/tasks/{task_id}/evidence/{evidence_id}")
def download_evidence(task_id: str, evidence_id: str, request: Request,
                      principal: Principal = Depends(require(*ANY_READ))):
    _load_task(request, principal, task_id)
    row = get_access_store().one("SELECT * FROM evidence WHERE id = ? AND task_id = ?",
                                 (evidence_id, task_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Evidence not found.")
    path = EVIDENCE_DIR / task_id / row["stored_name"]
    if not path.is_file():
        raise HTTPException(status_code=410, detail="Evidence file is missing from storage.")
    return FileResponse(path, media_type=row["content_type"], filename=row["original_name"],
                        headers={"X-Content-Type-Options": "nosniff"})


@router.post("/tasks/{task_id}/submit")
def submit_task(task_id: str, body: SubmitIn, request: Request,
                principal: Principal = Depends(require("tasks.work"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    _require_assignee(request, principal, task)
    if task["status"] != "IN_PROGRESS":
        raise HTTPException(status_code=409, detail=f"Only IN_PROGRESS tasks can be submitted (is {task['status']}).")
    submission_id = str(uuid4())
    with store.transaction() as tx:
        sequence = tx.execute("SELECT COUNT(*) + 1 FROM inspection_submissions WHERE task_id = ?",
                              (task_id,)).fetchone()[0]
        store.insert("inspection_submissions", {
            "id": submission_id, "task_id": task_id, "sequence": sequence,
            "submitted_by": principal.id, "submitted_at": now_iso(),
            "findings": body.findings, "completion_report": body.completion_report}, conn=tx)
        attached = tx.execute(
            "UPDATE evidence SET submission_id = ? WHERE task_id = ? AND submission_id IS NULL",
            (submission_id, task_id)).rowcount
        _set_status(tx, task, "SUBMITTED")
        _history(tx, task_id, principal, "submitted", "IN_PROGRESS", "SUBMITTED",
                 {"submission_id": submission_id, "sequence": sequence, "evidence_attached": attached})
        _audit(tx, request, principal, "task.submit", task_id,
               {"submission_id": submission_id, "sequence": sequence, "evidence_attached": attached})
        notify_roles(tx, [perms.MAINTENANCE_MANAGER], "task_submitted",
                     f"Task #{task['task_number']} submitted for review", task["title"], "task", task_id)
        notify_users(tx, [task["created_by"]], "task_submitted",
                     f"Task #{task['task_number']} submitted for review", task["title"], "task", task_id)
    return {"success": True, "submission_id": submission_id}


# ------------------------------------------------------------------ review

@router.post("/tasks/{task_id}/review")
def review_task(task_id: str, body: ReviewIn, request: Request,
                principal: Principal = Depends(require("tasks.review"))):
    store = get_access_store()
    task = _load_task(request, principal, task_id)
    decision = body.decision.upper()
    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(status_code=400, detail="decision must be APPROVED or REJECTED.")
    if task["status"] != "SUBMITTED":
        raise HTTPException(status_code=409, detail=f"Only SUBMITTED tasks can be reviewed (is {task['status']}).")
    if decision == "REJECTED" and not (body.comment or "").strip():
        raise HTTPException(status_code=400, detail="A comment is required when rejecting.")
    submission = store.one(
        "SELECT * FROM inspection_submissions WHERE task_id = ? ORDER BY sequence DESC LIMIT 1", (task_id,))
    if submission is None:
        raise HTTPException(status_code=409, detail="No submission to review.")
    if principal.id in (submission["submitted_by"], task["assigned_to"]):
        raise deny(request, principal, "You cannot review work you submitted or were assigned.")
    with store.transaction() as tx:
        store.insert("submission_reviews", {
            "id": str(uuid4()), "submission_id": submission["id"], "decision": decision,
            "comment": body.comment, "reviewed_by": principal.id, "reviewed_at": now_iso()}, conn=tx)
        _set_status(tx, task, decision)
        _history(tx, task_id, principal, "reviewed", "SUBMITTED", decision,
                 {"submission_id": submission["id"], "comment": body.comment})
        _audit(tx, request, principal, "task.review", task_id,
               {"decision": decision, "submission_id": submission["id"]})
        notify_users(tx, [task["assigned_to"]], "task_reviewed",
                     f"Task #{task['task_number']} {decision.lower()}", body.comment, "task", task_id)
    return {"success": True, "decision": decision}
