/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   ROLE PAGES: WORKSPACE, MAINTENANCE TASKS, OPERATIONS,
   NOTIFICATIONS, MY ACCOUNT

   Every value shown comes from the backend. Buttons appear only
   for actions the role may take, but the backend authorises each
   request again (a hidden button is never the protection).
========================================================= */

(function () {

    "use strict";

    const core = window.MALE_UAV_MODULE_CORE;
    const { esc, fmtTime, fmtLabel, severityBadge, statusBadge, kpi, section, table } = core;

    const SEVERITIES = ["INFO", "LOW", "MODERATE", "HIGH", "CRITICAL"];
    const PRIORITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];


    /* =====================================================
       SHARED HELPERS (also used by access-admin.js)
    ====================================================== */

    function auth() {
        return window.MALE_UAV_AUTH;
    }

    function can(permission) {
        return !!auth() && auth().can(permission);
    }

    function me() {
        return auth() ? auth().me() : null;
    }

    function go(page) {
        window.MALE_UAV_NAV?.navigateTo(page);
    }

    async function authApi(path) {
        const response = await fetch(`${auth().API_ROOT}/api/auth${path}`, { credentials: "include" });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(data.detail || `Request failed: ${response.status}`);
        }
        return data;
    }

    function options(list, current, labelOf) {
        return list.map(item => {
            const value = typeof item === "object" ? item.value : item;
            const label = typeof item === "object" ? item.label : (labelOf ? labelOf(item) : item);
            return `<option value="${esc(value)}" ${value === current ? "selected" : ""}>${esc(label)}</option>`;
        }).join("");
    }

    function field(label, control, wide) {
        return `<label class="mod-field ${wide ? "acc-wide" : ""}"><span>${esc(label)}</span>${control}</label>`;
    }

    function input(name, attrs = "") {
        return `<input class="trend-selector" name="${esc(name)}" ${attrs}>`;
    }

    function textarea(name, attrs = "") {
        return `<textarea class="trend-selector acc-textarea" name="${esc(name)}" ${attrs}></textarea>`;
    }

    function select(name, html, attrs = "") {
        return `<select class="trend-selector" name="${esc(name)}" ${attrs}>${html}</select>`;
    }

    function form(id, fields, submitLabel, note = "") {
        return `
            <form class="mod-form acc-form" id="${esc(id)}" novalidate>
                <div class="acc-form-grid">${fields}</div>
                ${note ? `<p class="mod-note">${note}</p>` : ""}
                <div class="mod-toolbar">
                    <button type="submit" class="primary-button">${esc(submitLabel)}</button>
                    <span class="acc-form-status" role="status"></span>
                </div>
            </form>
        `;
    }

    function formValues(formElement) {
        const values = {};
        Array.from(formElement.elements).forEach(element => {
            if (!element.name || element.type === "file" || element.type === "submit") {
                return;
            }
            if (element.type === "checkbox") {
                values[element.name] = element.checked;
                return;
            }
            /* Passwords are sent exactly as typed. */
            values[element.name] = element.type === "password" ? element.value : element.value.trim();
        });
        return values;
    }

    function setStatus(formElement, text, tone) {
        const status = formElement.querySelector(".acc-form-status");
        if (status) {
            status.textContent = text;
            status.className = `acc-form-status ${tone || ""}`;
        }
    }

    /*
     * Submit handler: runs action(values); on success calls done(result),
     * on failure shows the backend's message next to the button.
     */
    function onSubmit(body, id, action, done) {
        const element = body.querySelector(`#${id}`);
        if (!element) {
            return;
        }
        element.addEventListener("submit", async event => {
            event.preventDefault();
            const button = element.querySelector("button[type=submit]");
            button.disabled = true;
            setStatus(element, "Saving…");
            try {
                const result = await action(formValues(element), element);
                setStatus(element, "Saved.", "ok");
                await done(result, element);
            } catch (error) {
                setStatus(element, error.message, "bad");
            } finally {
                button.disabled = false;
            }
        });
    }

    /*
     * Click handler for [data-act] buttons inside a module body.
     * The body element survives repaints, so the listener is bound
     * once and the latest handlers are looked up on each click.
     */
    function onAction(body, handlers) {
        body.accHandlers = handlers;
        if (body.accBound) {
            return;
        }
        body.accBound = true;
        body.addEventListener("click", async event => {
            const button = event.target.closest("[data-act]");
            if (!button || !body.contains(button)) {
                return;
            }
            const handler = (body.accHandlers || {})[button.dataset.act];
            if (!handler) {
                return;
            }
            event.preventDefault();
            button.disabled = true;
            try {
                await handler(button.dataset, button);
            } catch (error) {
                window.alert(error.message);
            } finally {
                button.disabled = false;
            }
        });
    }

    function actButton(act, label, data = {}, tone = "") {
        const attrs = Object.entries(data)
            .map(([key, value]) => `data-${esc(key)}="${esc(value)}"`).join(" ");
        return `<button type="button" class="mod-action-button ${esc(tone)}" data-act="${esc(act)}" ${attrs}>${esc(label)}</button>`;
    }

    function who(username, role) {
        if (!username) {
            return `<span class="muted-text">--</span>`;
        }
        return `${esc(username)}${role ? ` <span class="muted-text">(${esc(fmtLabel(role))})</span>` : ""}`;
    }

    function refreshButton() {
        return actButton("refresh", "Refresh");
    }

    /*
     * Pages with forms are not reloaded on every telemetry tick
     * (that would discard typed input); they reload after each
     * action and with their Refresh button.
     */
    function define(definition) {
        const module = core.createModule(definition);
        module.update = function () {};
        return module;
    }

    window.MALE_UAV_ACCESS_UI = {
        auth, can, me, go, authApi, options, field, input, textarea, select, form,
        formValues, setStatus, onSubmit, onAction, actButton, who, refreshButton, define,
        SEVERITIES, PRIORITIES
    };


    /* =====================================================
       MY WORKSPACE (role home)
    ====================================================== */

    const ROLE_SUMMARY = {
        SUPER_ADMIN: "Full system administration: user accounts and roles, security settings, ingestion API keys, the fleet registry, simulations and the audit log.",
        ADMIN: "Operational administration: manage Maintenance Managers, Technicians, Operators and Analysts, missions and assignments, operational settings and escalations.",
        MAINTENANCE_MANAGER: "Plan and assign maintenance work, assign technicians to engines, and approve or reject submitted work.",
        TECHNICIAN: "Carry out the maintenance tasks assigned to you: acknowledge, record findings, upload evidence and submit for review.",
        UAV_OPERATOR: "Monitor your assigned UAVs: engine health, alerts and telemetry. Record observations and escalate issues to administrators.",
        DATA_ANALYST: "Analyse telemetry, anomaly, fault prediction, RUL and degradation results and export reports (read-only).",
        AUDITOR: "Independent read-only oversight: audit log, user accounts, tasks, observations, escalations and reports."
    };

    const QUICK_LINKS = [
        ["dashboard", "Dashboard"], ["telemetry", "Live Telemetry"], ["alerts", "Alerts"],
        ["tasks", "Maintenance Tasks"], ["operations", "Observations & Escalations"],
        ["users", "Users & Roles"], ["assets", "Fleet & Assignments"], ["audit", "Audit Log"],
        ["server-settings", "Server Settings"], ["reports", "Reports"]
    ];

    async function settle(promise) {
        try {
            return await promise;
        } catch (error) {
            return { error: error.message };
        }
    }

    define({
        name: "workspace",

        async load() {

            const user = await auth().refreshMe();
            const jobs = {};

            jobs.notifications = settle(core.get("/notifications", { limit: 6 }));

            if (can("tasks.read.all") || can("tasks.read.assigned") || can("tasks.read.scoped")) {
                jobs.tasks = settle(core.get("/tasks", { open_only: true }));
            }
            if (can("escalations.manage") || can("escalations.read.all") || can("escalations.create")) {
                jobs.escalations = settle(core.get("/escalations"));
            }
            if (can("users.read")) {
                jobs.users = settle(core.get("/users"));
            }
            if (can("audit.read")) {
                jobs.audit = settle(core.get("/audit-log", { limit: 8 }));
            }
            if (user.scoped && user.engines.length && can("telemetry.read")) {
                jobs.latest = settle(core.get("/telemetry/history", { limit: 1, order: "desc" }));
                jobs.transitions = settle(core.get("/health/transitions", { limit: 5 }));
                jobs.alerts = settle(core.get("/events", { category: "alert", status: "active", limit: 10 }));
            }

            const keys = Object.keys(jobs);
            const values = await Promise.all(keys.map(key => jobs[key]));
            const data = { user };
            keys.forEach((key, index) => { data[key] = values[index]; });
            return data;

        },

        view(data) {

            const user = data.user;
            const tasks = data.tasks && !data.tasks.error ? data.tasks.tasks : null;
            const notifications = data.notifications && !data.notifications.error ? data.notifications : null;
            const escalations = data.escalations && !data.escalations.error ? data.escalations.escalations : null;
            const kpis = [];

            if (notifications) {
                kpis.push(kpi("Unread notifications", esc(notifications.unread), "", notifications.unread ? "tone-warn" : ""));
                kpis.push(kpi("Active monitoring alerts", esc(notifications.monitoring_alerts.length),
                    "at or above the configured severity"));
            }
            if (tasks) {
                const mine = tasks.filter(t => t.assigned_to === user.user.id);
                const review = tasks.filter(t => t.status === "SUBMITTED");
                const overdue = tasks.filter(t => t.overdue);
                if (can("tasks.work")) {
                    kpis.push(kpi("My open tasks", esc(mine.length)));
                } else {
                    kpis.push(kpi("Open tasks", esc(tasks.length)));
                }
                if (can("tasks.review")) {
                    kpis.push(kpi("Awaiting review", esc(review.length), "", review.length ? "tone-warn" : ""));
                }
                kpis.push(kpi("Overdue", esc(overdue.length), "", overdue.length ? "tone-bad" : ""));
            }
            if (escalations) {
                const open = escalations.filter(e => !["RESOLVED", "DISMISSED"].includes(e.status));
                kpis.push(kpi(can("escalations.manage") ? "Open escalations" : "My open escalations", esc(open.length)));
            }
            if (data.users && !data.users.error) {
                kpis.push(kpi("Active users", esc(data.users.users.filter(u => u.is_active).length)));
            }

            let html = `
                <div class="acc-role-card">
                    <div>
                        <span class="acc-role-chip">${esc(user.role_label)}</span>
                        <h3>${esc(user.user.full_name || user.user.username)}</h3>
                        <p>${esc(ROLE_SUMMARY[user.role] || "")}</p>
                    </div>
                    <div class="acc-quick-links">
                        ${QUICK_LINKS.filter(([page]) => auth().allowed(page))
                            .map(([page, label]) => `<button type="button" class="secondary-button" data-act="go" data-page="${esc(page)}">${esc(label)}</button>`).join("")}
                    </div>
                </div>
                <div class="mod-kpis">${kpis.join("")}</div>
            `;

            if (user.scoped) {
                const scope = user.scope || { uavs: [], engines: [], missions: [] };
                const latest = data.latest && !data.latest.error ? (data.latest.records || [])[0] : null;
                html += section("My assignments", `
                    <div class="acc-scope">
                        <div><span>UAVs</span><strong>${esc(scope.uavs.join(", ") || "none")}</strong></div>
                        <div><span>Engines</span><strong>${esc(scope.engines.join(", ") || "none")}</strong></div>
                        <div><span>Missions</span><strong>${esc(scope.missions.join(", ") || "none")}</strong></div>
                    </div>
                    ${!scope.engines.length ? `<p class="mod-note">No engine is assigned to you yet. Ask an administrator or maintenance manager for an assignment.</p>` : ""}
                `);
                if (scope.engines.length && can("telemetry.read")) {
                    html += section(`Engine ${auth().selectedEngine()} — latest processed record`, latest ? `
                        <div class="mod-kpis">
                            ${kpi("Health status", statusBadge(latest.health_status))}
                            ${kpi("RPM", esc(core.fmtNum(latest.rpm, 0)))}
                            ${kpi("EGT", `${esc(core.fmtNum(latest.egt, 0))} <small>°C</small>`)}
                            ${kpi("Oil pressure", `${esc(core.fmtNum(latest.oil_pressure, 1))} <small>psi</small>`)}
                            ${kpi("Vibration", esc(core.fmtNum(latest.vibration, 2)))}
                            ${kpi("Processed", esc(fmtTime(latest.processed_at)))}
                        </div>` : `<div class="mod-empty">No telemetry has been processed for this engine yet.</div>`);
                    const transitions = data.transitions && !data.transitions.error ? data.transitions.transitions || [] : [];
                    html += section("Health status changes", table([
                        { label: "Time", render: r => esc(fmtTime(r.time)) },
                        { label: "From", render: r => statusBadge(r.from) },
                        { label: "To", render: r => statusBadge(r.to) },
                        { label: "Change", render: r => `<span class="mod-dir ${esc(r.direction)}">${esc(fmtLabel(r.direction))}</span>` }
                    ], transitions, "No health status changes recorded."));
                    const alerts = data.alerts && !data.alerts.error ? data.alerts.events : [];
                    html += section("Active alerts on this engine", core.eventTable(alerts, {
                        emptyText: "No active alerts."
                    }), auth().allowed("alerts") ? actButton("go", "All alerts", { page: "alerts" }) : "");
                }
            }

            if (tasks) {
                const list = can("tasks.work") ? tasks.filter(t => t.assigned_to === user.user.id) : tasks;
                html += section(can("tasks.work") ? "My open tasks" : "Open maintenance tasks", table([
                    { label: "#", render: t => esc(t.task_number) },
                    { label: "Title", render: t => esc(t.title) },
                    { label: "Engine", render: t => esc(t.engine_code) },
                    { label: "Priority", render: t => severityBadge(t.priority) },
                    { label: "Status", render: t => statusBadge(t.status) },
                    { label: "Assigned", render: t => who(t.assigned_username) },
                    { label: "Due", render: t => `${esc(fmtTime(t.due_at))}${t.overdue ? ` <span class="mod-badge sev-CRITICAL">OVERDUE</span>` : ""}` },
                    { label: "", render: t => actButton("task", "Open", { id: t.id }) }
                ], list.slice(0, 10), "No open tasks."), actButton("go", "All tasks", { page: "tasks" }));
            }

            if (escalations && can("escalations.manage")) {
                const open = escalations.filter(e => !["RESOLVED", "DISMISSED"].includes(e.status));
                html += section("Open escalations", table([
                    { label: "Raised", render: e => esc(fmtTime(e.created_at)) },
                    { label: "Title", render: e => esc(e.title) },
                    { label: "Severity", render: e => severityBadge(e.severity) },
                    { label: "Status", render: e => statusBadge(e.status) },
                    { label: "By", render: e => who(e.created_by_username) }
                ], open.slice(0, 8), "No open escalations."), actButton("go", "Handle", { page: "operations" }));
            }

            if (notifications) {
                html += section("Recent notifications", table([
                    { label: "Time", render: n => esc(fmtTime(n.created_at)) },
                    { label: "Notification", render: n => `<strong>${esc(n.title)}</strong>${n.body ? `<div class="muted-text">${esc(n.body)}</div>` : ""}` },
                    { label: "", render: n => n.read_at ? `<span class="muted-text">read</span>` : `<span class="mod-badge sev-HIGH">NEW</span>` }
                ], notifications.notifications, "No notifications."), actButton("go", "All notifications", { page: "notifications" }));
            }

            if (data.audit && !data.audit.error) {
                html += section("Latest audit entries", table([
                    { label: "Time", render: a => esc(fmtTime(a.at)) },
                    { label: "Actor", render: a => who(a.actor_username, a.actor_role) },
                    { label: "Action", render: a => esc(a.action) },
                    { label: "Outcome", render: a => statusBadge(a.outcome) }
                ], data.audit.entries, "No audit entries."), actButton("go", "Audit log", { page: "audit" }));
            }

            return html;

        },

        afterRender(body, data, ui, reload) {
            onAction(body, {
                go: d => go(d.page),
                task: d => openTask(d.id),
                refresh: () => reload(true)
            });
        }
    });


    /* =====================================================
       MAINTENANCE TASKS
    ====================================================== */

    const tasksModule = define({
        name: "tasks",

        ui: { taskId: null, status: "", openOnly: true },

        async load(ui) {

            if (ui.taskId) {
                const detail = await core.get(`/tasks/${encodeURIComponent(ui.taskId)}`);
                const extra = {};
                if (detail.actions.manage && can("users.read")) {
                    extra.technicians = (await core.get("/users", { role: "TECHNICIAN", active: true })).users;
                }
                return { mode: "detail", detail, ...extra };
            }

            const list = await core.get("/tasks", {
                status: ui.status || null,
                open_only: ui.openOnly ? true : null
            });
            const data = { mode: "list", list };

            if (list.can_manage) {
                const [engines, technicians] = await Promise.all([
                    core.get("/engines"),
                    can("users.read") ? core.get("/users", { role: "TECHNICIAN", active: true }) : { users: [] }
                ]);
                data.engines = engines.engines;
                data.technicians = technicians.users;
            }
            return data;

        },

        view(data, ui) {
            return data.mode === "detail" ? taskDetailView(data) : taskListView(data, ui);
        },

        afterRender(body, data, ui, reload) {

            onAction(body, {
                refresh: () => reload(true),
                task: d => { ui.taskId = d.id; reload(true); },
                back: () => { ui.taskId = null; reload(true); },
                ack: async d => { await core.post(`/tasks/${d.id}/acknowledge`); await reload(true); },
                status: async d => {
                    const note = d.to === "ON_HOLD" ? window.prompt("Reason for putting the task on hold:", "") : null;
                    if (d.to === "ON_HOLD" && note === null) {
                        return;
                    }
                    await core.post(`/tasks/${d.id}/status`, { status: d.to, note: note || null });
                    await reload(true);
                },
                review: async d => {
                    let comment = null;
                    if (d.decision === "REJECTED") {
                        comment = window.prompt("Reason for rejection (required):", "");
                        if (!comment) {
                            return;
                        }
                    } else {
                        comment = window.prompt("Optional approval comment:", "") || null;
                    }
                    await core.post(`/tasks/${d.id}/review`, { decision: d.decision, comment });
                    await reload(true);
                },
                cancel: async d => {
                    const reason = window.prompt("Reason for cancelling this task (required):", "");
                    if (!reason) {
                        return;
                    }
                    await core.post(`/tasks/${d.id}/cancel`, { reason });
                    await reload(true);
                }
            });

            const filter = body.querySelector("#taskStatusFilter");
            filter?.addEventListener("change", () => { ui.status = filter.value; reload(true); });
            const open = body.querySelector("#taskOpenOnly");
            open?.addEventListener("change", () => { ui.openOnly = open.checked; reload(true); });

            onSubmit(body, "taskCreateForm", values => core.post("/tasks", {
                title: values.title,
                description: values.description || null,
                engine_code: values.engine_code || null,
                source_event_id: values.source_event_id || null,
                priority: values.priority,
                due_at: values.due_at ? new Date(values.due_at).toISOString() : null,
                assigned_to: values.assigned_to || null
            }), result => { ui.taskId = result.task.id; return reload(true); });

            const taskId = data.mode === "detail" ? data.detail.task.id : null;

            onSubmit(body, "taskAssignForm", values => core.post(`/tasks/${taskId}/assign`, {
                assigned_to: values.assigned_to, note: values.note || null
            }), () => reload(true));

            onSubmit(body, "taskUpdateForm", values => core.post(`/tasks/${taskId}/update`, {
                priority: values.priority || null,
                due_at: values.due_at ? new Date(values.due_at).toISOString() : null
            }), () => reload(true));

            onSubmit(body, "taskFindingForm", values => core.post(`/tasks/${taskId}/findings`, {
                text: values.text
            }), () => reload(true));

            onSubmit(body, "taskEvidenceForm", (values, element) => {
                const file = element.querySelector("input[type=file]").files[0];
                if (!file) {
                    throw new Error("Choose a file first.");
                }
                const payload = new FormData();
                payload.append("file", file);
                return window.MALE_UAV_API.request(`/tasks/${taskId}/evidence`, { method: "POST", body: payload });
            }, () => reload(true));

            onSubmit(body, "taskSubmitForm", values => core.post(`/tasks/${taskId}/submit`, {
                findings: values.findings, completion_report: values.completion_report
            }), () => reload(true));

        }
    });


    function openTask(taskId) {
        tasksModule.ui.taskId = taskId;
        if (window.MALE_UAV_NAV?.getCurrentPage() === "tasks") {
            tasksModule.reload(true);
        } else {
            go("tasks");
        }
    }


    function taskListView(data, ui) {

        const list = data.list;
        const statuses = ["", "OPEN", "ASSIGNED", "ACKNOWLEDGED", "IN_PROGRESS", "ON_HOLD",
            "SUBMITTED", "REJECTED", "APPROVED", "CANCELLED"];

        let html = `
            <div class="mod-toolbar">
                <label class="mod-field"><span>Status</span>
                    <select id="taskStatusFilter" class="trend-selector">
                        ${options(statuses.map(s => ({ value: s, label: s ? fmtLabel(s) : "All" })), ui.status)}
                    </select>
                </label>
                <label class="acc-check"><input type="checkbox" id="taskOpenOnly" ${ui.openOnly ? "checked" : ""}> Open only</label>
                ${refreshButton()}
            </div>
        `;

        if (list.can_manage) {
            const engines = data.engines || [];
            const technicians = data.technicians || [];
            html += section("Create maintenance task", engines.length ? form("taskCreateForm", [
                field("Title", input("title", 'required minlength="3" maxlength="160"'), true),
                field("Engine", select("engine_code", options(engines.map(e => ({
                    value: e.engine_code, label: `${e.engine_code}${e.uav_code ? ` (${e.uav_code})` : ""}` }))))),
                field("Priority", select("priority", options(PRIORITIES, "MEDIUM"))),
                field("Due (blank = server default)", input("due_at", 'type="datetime-local"')),
                field("Assign to technician", select("assigned_to",
                    `<option value="">Leave unassigned</option>` +
                    options(technicians.map(t => ({ value: t.id, label: `${t.full_name} (${t.username})` }))))),
                field("Source event ID (optional)", input("source_event_id", 'maxlength="64"')),
                field("Description", textarea("description", 'maxlength="4000"'), true)
            ].join(""), "Create task",
                "Tasks can only be created for registered engines. Linking a source event records which backend event triggered the work.")
                : `<div class="mod-empty">No engines are registered yet. A Super Admin registers engines on the Fleet &amp; Assignments page.</div>`);
        }

        html += section(`Tasks (${list.count})`, table([
            { label: "#", render: t => esc(t.task_number) },
            { label: "Title", render: t => esc(t.title) },
            { label: "Engine", render: t => esc(t.engine_code) },
            { label: "Priority", render: t => severityBadge(t.priority) },
            { label: "Status", render: t => statusBadge(t.status) },
            { label: "Assigned to", render: t => who(t.assigned_username) },
            { label: "Due", render: t => `${esc(fmtTime(t.due_at))}${t.overdue ? ` <span class="mod-badge sev-CRITICAL">OVERDUE</span>` : ""}` },
            { label: "Updated", render: t => esc(fmtTime(t.updated_at)) },
            { label: "", render: t => actButton("task", "Open", { id: t.id }) }
        ], list.tasks, can("tasks.work") ? "No tasks are assigned to you." : "No tasks match."));

        return html;

    }


    function localInput(iso) {
        const date = core.parseTime(iso);
        if (!date) {
            return "";
        }
        const pad = n => String(n).padStart(2, "0");
        return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
    }


    function taskDetailView(data) {

        const { task, history, submissions, evidence, source_event: sourceEvent, actions } = data.detail;
        const id = task.id;
        const workable = ["ACKNOWLEDGED", "IN_PROGRESS", "ON_HOLD", "REJECTED"].includes(task.status);

        let html = `
            <div class="mod-toolbar">
                ${actButton("back", "← All tasks")}
                ${refreshButton()}
            </div>
            <div class="acc-task-head">
                <div>
                    <span class="muted-text">Task #${esc(task.task_number)} · engine ${esc(task.engine_code)}</span>
                    <h3>${esc(task.title)}</h3>
                    ${task.description ? `<p class="mod-text">${esc(task.description)}</p>` : ""}
                </div>
                <div class="acc-task-badges">${statusBadge(task.status)} ${severityBadge(task.priority)}</div>
            </div>
            <div class="mod-kpis">
                ${kpi("Assigned to", who(task.assigned_username))}
                ${kpi("Created by", who(task.created_by_username), esc(fmtTime(task.created_at)))}
                ${kpi("Due", esc(fmtTime(task.due_at)))}
                ${kpi("Last change", esc(fmtTime(task.updated_at)))}
            </div>
        `;

        /* ---- actions available to this user ---- */

        const buttons = [];

        if (actions.work) {
            if (task.status === "ASSIGNED") {
                buttons.push(actButton("ack", "Acknowledge task", { id }));
            }
            if (["ACKNOWLEDGED", "ON_HOLD", "REJECTED"].includes(task.status)) {
                buttons.push(actButton("status", task.status === "REJECTED" ? "Start rework" : "Start work", { id, to: "IN_PROGRESS" }));
            }
            if (task.status === "IN_PROGRESS") {
                buttons.push(actButton("status", "Put on hold", { id, to: "ON_HOLD" }));
            }
        }
        if (actions.review) {
            buttons.push(actButton("review", "Approve", { id, decision: "APPROVED" }, "acc-approve"));
            buttons.push(actButton("review", "Reject", { id, decision: "REJECTED" }, "acc-reject"));
        }
        if (actions.manage) {
            buttons.push(actButton("cancel", "Cancel task", { id }, "acc-reject"));
        }

        if (buttons.length) {
            html += section("Actions", `<div class="mod-toolbar">${buttons.join("")}</div>`);
        }

        if (actions.manage && task.status !== "SUBMITTED") {
            const technicians = data.technicians || [];
            html += section("Assignment and schedule", `
                ${form("taskAssignForm", [
                    field("Assign / reassign to", select("assigned_to", options(
                        technicians.map(t => ({ value: t.id, label: `${t.full_name} (${t.username})` })), task.assigned_to))),
                    field("Note", input("note", 'maxlength="500"'))
                ].join(""), "Assign")}
                ${form("taskUpdateForm", [
                    field("Priority", select("priority", options(PRIORITIES, task.priority))),
                    field("Due", input("due_at", `type="datetime-local" value="${esc(localInput(task.due_at))}"`))
                ].join(""), "Update")}
            `);
        }

        if (actions.work && workable) {
            html += section("Record work", `
                ${form("taskFindingForm", field("Finding", textarea("text", 'required maxlength="4000"'), true), "Record finding")}
                ${form("taskEvidenceForm", field("Evidence file (PNG, JPEG, PDF or text, max 10 MB)",
                    `<input type="file" name="file" class="trend-selector" accept=".png,.jpg,.jpeg,.pdf,.txt,image/png,image/jpeg,application/pdf,text/plain" required>`, true),
                    "Upload evidence", "The file is stored with its SHA-256 checksum and attached to your next submission.")}
            `);
        }

        if (actions.work && task.status === "IN_PROGRESS") {
            html += section("Submit for review", form("taskSubmitForm", [
                field("Inspection findings", textarea("findings", 'required maxlength="8000"'), true),
                field("Completion report", textarea("completion_report", 'required maxlength="8000"'), true)
            ].join(""), "Submit inspection",
                "A manager reviews the submission. You cannot change it after submitting; a rejection returns the task to you for rework."));
        }

        if (sourceEvent) {
            html += section("Source event", core.eventTable([sourceEvent], { showCategory: true }));
        }

        html += section(`Submissions (${submissions.length})`, submissions.length ? submissions.map(s => `
            <div class="acc-submission">
                <div class="acc-submission-head">
                    <strong>Submission ${esc(s.sequence)}</strong>
                    <span>${who(s.submitted_by_username)} · ${esc(fmtTime(s.submitted_at))}</span>
                    ${s.decision ? statusBadge(s.decision) : `<span class="mod-badge st-SUBMITTED">PENDING REVIEW</span>`}
                </div>
                <div class="mod-subhead">Findings</div>
                <p class="mod-text acc-pre">${esc(s.findings)}</p>
                <div class="mod-subhead">Completion report</div>
                <p class="mod-text acc-pre">${esc(s.completion_report)}</p>
                ${s.decision ? `<p class="mod-note">Reviewed by ${who(s.reviewed_by_username)} at ${esc(fmtTime(s.reviewed_at))}${s.review_comment ? ` — “${esc(s.review_comment)}”` : ""}</p>` : ""}
            </div>`).join("") : `<div class="mod-empty">Nothing submitted yet.</div>`);

        const base = window.MALE_UAV_API.API_BASE_URL;

        html += section(`Evidence (${evidence.length})`, table([
            { label: "Uploaded", render: e => esc(fmtTime(e.uploaded_at)) },
            { label: "File", render: e => `<a href="${esc(`${base}/tasks/${id}/evidence/${e.id}`)}" target="_blank" rel="noopener">${esc(e.original_name)}</a>` },
            { label: "Type", render: e => esc(e.content_type) },
            { label: "Size", render: e => esc(`${(e.size_bytes / 1024).toFixed(1)} KB`) },
            { label: "SHA-256", render: e => `<code class="acc-hash">${esc(e.sha256)}</code>` },
            { label: "By", render: e => who(e.uploaded_by_username) },
            { label: "Submission", render: e => {
                const match = submissions.find(s => s.id === e.submission_id);
                return match ? esc(`#${match.sequence}`) : `<span class="muted-text">not yet submitted</span>`;
            } }
        ], evidence, "No evidence uploaded."));

        html += section("History", table([
            { label: "Time", render: h => esc(fmtTime(h.at)) },
            { label: "By", render: h => who(h.actor_username, h.actor_role) },
            { label: "Action", render: h => esc(fmtLabel(h.action)) },
            { label: "Status", render: h => h.from_status === h.to_status
                ? statusBadge(h.to_status)
                : `${h.from_status ? statusBadge(h.from_status) + " → " : ""}${statusBadge(h.to_status)}` },
            { label: "Details", render: h => historyDetails(h.details) }
        ], history, "No history."), "", "Append-only: entries are never edited or removed.");

        return html;

    }


    function historyDetails(details) {
        if (!details) {
            return "";
        }
        return Object.entries(details)
            .filter(([, value]) => value !== null && value !== undefined && value !== "")
            .map(([key, value]) => `<div><span class="muted-text">${esc(fmtLabel(key))}:</span> ${esc(typeof value === "object" ? JSON.stringify(value) : value)}</div>`)
            .join("");
    }


    /* =====================================================
       OBSERVATIONS & ESCALATIONS
    ====================================================== */

    const ESCALATION_NEXT = {
        OPEN: ["ACKNOWLEDGED", "IN_REVIEW", "RESOLVED", "DISMISSED"],
        ACKNOWLEDGED: ["IN_REVIEW", "RESOLVED", "DISMISSED"],
        IN_REVIEW: ["RESOLVED", "DISMISSED"]
    };

    define({
        name: "operations",

        ui: { openEscalation: null },

        async load(ui) {

            const jobs = {};
            if (can("observations.create") || can("observations.read.all")) {
                jobs.observations = core.get("/observations", { limit: 200 });
            }
            if (can("escalations.create") || can("escalations.manage") || can("escalations.read.all")) {
                jobs.escalations = core.get("/escalations");
            }
            if (can("observations.create") || can("escalations.create")) {
                jobs.uavs = core.get("/uavs");
                jobs.engines = core.get("/engines");
                jobs.missions = core.get("/missions");
            }
            if (ui.openEscalation) {
                jobs.detail = core.get(`/escalations/${encodeURIComponent(ui.openEscalation)}`);
            }
            const keys = Object.keys(jobs);
            const values = await Promise.all(keys.map(k => jobs[k]));
            const data = {};
            keys.forEach((key, index) => { data[key] = values[index]; });
            return data;

        },

        view(data, ui) {

            let html = `<div class="mod-toolbar">${refreshButton()}</div>`;

            const targets = [];
            (data.engines?.engines || []).forEach(e => targets.push({ value: `engine:${e.engine_code}`, label: `Engine ${e.engine_code}` }));
            (data.uavs?.uavs || []).forEach(u => targets.push({ value: `uav:${u.uav_code}`, label: `UAV ${u.uav_code} — ${u.name}` }));
            (data.missions?.missions || []).forEach(m => targets.push({ value: `mission:${m.mission_code}`, label: `Mission ${m.mission_code} — ${m.name}` }));

            if (can("observations.create")) {
                html += section("Record an observation", targets.length ? form("observationForm", [
                    field("About", select("target", options(targets))),
                    field("Severity", select("severity", options(SEVERITIES, "INFO"))),
                    field("Linked event ID (optional)", input("linked_event_id", 'maxlength="64"')),
                    field("Observation", textarea("text", 'required maxlength="4000"'), true)
                ].join(""), "Save observation", "Observations are permanent records with your name and the time.")
                    : `<div class="mod-empty">You have no assigned UAVs, engines or missions to report on.</div>`);
            }

            if (can("escalations.create")) {
                const mine = (data.observations?.observations || []).slice(0, 50);
                html += section("Escalate an issue to administrators", targets.length ? form("escalationForm", [
                    field("Title", input("title", 'required minlength="3" maxlength="160"'), true),
                    field("About", select("target", options(targets))),
                    field("Severity", select("severity", options(SEVERITIES, "HIGH"))),
                    field("From observation (optional)", select("observation_id",
                        `<option value="">None</option>` + options(mine.map(o => ({
                            value: o.id, label: `${fmtTime(o.created_at)} — ${o.text.slice(0, 60)}` }))))),
                    field("Description", textarea("description", 'required maxlength="4000"'), true)
                ].join(""), "Escalate") : "");
            }

            if (data.escalations) {
                const manage = data.escalations.can_manage;
                html += section(manage || can("escalations.read.all") ? "Escalations" : "My escalations", table([
                    { label: "Raised", render: e => esc(fmtTime(e.created_at)) },
                    { label: "Title", render: e => esc(e.title) },
                    { label: "About", render: e => esc([e.engine_code, e.uav_code, e.mission_code].filter(Boolean).join(", ")) },
                    { label: "Severity", render: e => severityBadge(e.severity) },
                    { label: "Status", render: e => statusBadge(e.status) },
                    { label: "Raised by", render: e => who(e.created_by_username) },
                    { label: "", render: e => {
                        const next = manage ? (ESCALATION_NEXT[e.status] || []) : [];
                        return `${actButton("escalation", "History", { id: e.id })}${next.map(s =>
                            actButton("escalate-status", fmtLabel(s), { id: e.id, to: s })).join("")}`;
                    } }
                ], data.escalations.escalations, "No escalations."));
            }

            if (data.detail) {
                const d = data.detail;
                html += section(`Escalation: ${d.escalation.title}`, `
                    <p class="mod-text acc-pre">${esc(d.escalation.description)}</p>
                    ${table([
                        { label: "Time", render: h => esc(fmtTime(h.at)) },
                        { label: "By", render: h => who(h.actor_username, h.actor_role) },
                        { label: "Status", render: h => `${h.from_status ? statusBadge(h.from_status) + " → " : ""}${statusBadge(h.to_status)}` },
                        { label: "Comment", render: h => esc(h.comment) }
                    ], d.history)}
                `, actButton("close-escalation", "Close"));
            }

            if (data.observations) {
                html += section(can("observations.read.all") ? "Observations" : "My observations", table([
                    { label: "Time", render: o => esc(fmtTime(o.created_at)) },
                    { label: "By", render: o => who(o.created_by_username) },
                    { label: "About", render: o => esc([o.engine_code, o.uav_code, o.mission_code].filter(Boolean).join(", ")) },
                    { label: "Severity", render: o => severityBadge(o.severity) },
                    { label: "Observation", render: o => `<span class="acc-pre">${esc(o.text)}</span>` },
                    { label: "Event", render: o => esc(o.linked_event_id) }
                ], data.observations.observations, "No observations recorded."), "", "Observations cannot be edited or deleted.");
            }

            return html;

        },

        afterRender(body, data, ui, reload) {

            const refs = target => {
                const [type, code] = (target || "").split(":");
                return { uav_code: type === "uav" ? code : null, engine_code: type === "engine" ? code : null,
                    mission_code: type === "mission" ? code : null };
            };

            onAction(body, {
                refresh: () => reload(true),
                escalation: d => { ui.openEscalation = d.id; return reload(true); },
                "close-escalation": () => { ui.openEscalation = null; return reload(true); },
                "escalate-status": async d => {
                    const comment = window.prompt(`Comment for ${fmtLabel(d.to)} (optional):`, "");
                    if (comment === null) {
                        return;
                    }
                    await core.post(`/escalations/${d.id}/status`, { status: d.to, comment: comment || null });
                    ui.openEscalation = d.id;
                    await reload(true);
                }
            });

            onSubmit(body, "observationForm", values => core.post("/observations", {
                ...refs(values.target), severity: values.severity, text: values.text,
                linked_event_id: values.linked_event_id || null
            }), (result, element) => { element.reset(); return reload(true); });

            onSubmit(body, "escalationForm", values => core.post("/escalations", {
                ...refs(values.target), title: values.title, description: values.description,
                severity: values.severity, observation_id: values.observation_id || null
            }), (result, element) => { element.reset(); return reload(true); });

        }
    });


    /* =====================================================
       NOTIFICATIONS
    ====================================================== */

    define({
        name: "notifications",

        async load() {
            return core.get("/notifications", { limit: 200 });
        },

        view(data) {

            let html = `
                <div class="mod-toolbar">
                    ${refreshButton()}
                    ${data.unread ? actButton("read-all", `Mark all ${data.unread} as read`) : ""}
                </div>
            `;

            html += section(`Notifications (${data.unread} unread)`, table([
                { label: "Time", render: n => esc(fmtTime(n.created_at)) },
                { label: "Type", render: n => esc(fmtLabel(n.kind)) },
                { label: "Notification", render: n => `<strong>${esc(n.title)}</strong>${n.body ? `<div class="muted-text">${esc(n.body)}</div>` : ""}` },
                { label: "Read", render: n => n.read_at ? esc(fmtTime(n.read_at)) : `<span class="mod-badge sev-HIGH">NEW</span>` },
                { label: "", render: n => [
                    n.ref_type === "task" ? actButton("task", "Open task", { id: n.ref_id }) : "",
                    n.ref_type === "escalation" && auth().allowed("operations") ? actButton("go", "Open", { page: "operations" }) : "",
                    !n.read_at ? actButton("read", "Mark read", { id: n.id }) : ""
                ].join("") }
            ], data.notifications, "No notifications."));

            html += section("Active monitoring alerts", table([
                { label: "Severity", render: e => severityBadge(e.severity) },
                { label: "Category", render: e => esc(fmtLabel(e.category)) },
                { label: "Type", render: e => esc(fmtLabel(e.type)) },
                { label: "Engine", render: e => esc(e.engine_id) },
                { label: "First observed", render: e => esc(fmtTime(e.start_time)) },
                { label: "Last observed", render: e => esc(fmtTime(e.last_observed_time)) },
                { label: "Status", render: e => statusBadge(e.status) }
            ], data.monitoring_alerts, "No active alerts in your scope."), "",
                `Derived live from ${esc(data.monitoring_basis)}.`);

            return html;

        },

        afterRender(body, data, ui, reload) {
            onAction(body, {
                refresh: () => reload(true),
                go: d => go(d.page),
                task: d => openTask(d.id),
                read: async d => {
                    await core.post(`/notifications/${d.id}/read`);
                    auth().updateBadge();
                    await reload(true);
                },
                "read-all": async () => {
                    await core.post("/notifications/read-all");
                    auth().updateBadge();
                    await reload(true);
                }
            });
        }
    });


    /* =====================================================
       MY ACCOUNT
    ====================================================== */

    define({
        name: "profile",

        async load() {
            const [user, matrix] = await Promise.all([auth().refreshMe(), authApi("/permissions")]);
            return { user, matrix };
        },

        view(data) {

            const user = data.user;
            const descriptions = data.matrix.permissions;

            let html = section("Account", `
                <div class="mod-kpis">
                    ${kpi("Name", esc(user.user.full_name))}
                    ${kpi("Username", esc(user.user.username))}
                    ${kpi("Role", esc(user.role_label))}
                    ${kpi("Email", esc(user.user.email || "--"))}
                    ${kpi("Last sign-in", esc(fmtTime(user.user.last_login_at)))}
                </div>
                ${user.scoped ? `
                    <div class="acc-scope">
                        <div><span>UAVs</span><strong>${esc(user.scope.uavs.join(", ") || "none")}</strong></div>
                        <div><span>Engines</span><strong>${esc(user.scope.engines.join(", ") || "none")}</strong></div>
                        <div><span>Missions</span><strong>${esc(user.scope.missions.join(", ") || "none")}</strong></div>
                    </div>` : ""}
            `, `<button type="button" class="secondary-button" data-act="logout">Sign out</button>`);

            html += section("Change password", form("passwordForm", [
                field("Current password", input("current", 'type="password" autocomplete="current-password" required')),
                field("New password", input("next", 'type="password" autocomplete="new-password" required')),
                field("Repeat new password", input("repeat", 'type="password" autocomplete="new-password" required'))
            ].join(""), "Change password",
                "At least 12 characters using three of: lower-case, upper-case, digits, symbols. Your other signed-in sessions are ended."));

            html += section("What your role can do", `
                <ul class="mod-list">
                    ${user.permissions.map(p => `<li><code>${esc(p)}</code> — ${esc(descriptions[p] || "")}</li>`).join("")}
                </ul>
            `, "", "Permissions are fixed per role and enforced by the backend on every request.");

            return html;

        },

        afterRender(body, data, ui, reload) {
            onAction(body, { logout: () => auth().logout() });
            onSubmit(body, "passwordForm", values => {
                if (values.next !== values.repeat) {
                    throw new Error("The new passwords do not match.");
                }
                return auth().changePassword(values.current, values.next);
            }, (result, element) => {
                element.reset();
                setStatus(element, "Password changed. Other sessions were signed out.", "ok");
            });
        }
    });

})();
