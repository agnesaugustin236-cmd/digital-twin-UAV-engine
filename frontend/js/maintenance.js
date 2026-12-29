/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   MAINTENANCE ADVISORY MODULE (sidebar: Maintenance Advisory)

   Data: MaintenanceAdvisor output (latest record via
   GET /history/cycles?include_analysis) and recommendation
   events (category=maintenance).

   Lifecycle: a recommendation (priority above NORMAL) opens an
   event; it is CLEARED when the advisor returns to NORMAL, or
   COMPLETED when an operator marks the work done (the time of
   that action is recorded; no recovery time is assumed).
   "Affected component" is derived from the contributing
   parameters by a fixed parameter→subsystem mapping.
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;


    C.createModule({

        name: "maintenance",

        ui: { range: "all" },

        async load(ui) {

            const start = C.rangeStart(ui.range);

            const [latest, events] = await Promise.all([
                C.get("/history/cycles", { limit: 1, order: "desc", include_analysis: true }),
                C.get("/events", { category: "maintenance", start, limit: 500 })
            ]);

            return {
                latest: latest.cycles[0] || null,
                events: events.events
            };

        },

        view(data, ui) {

            const latest = data.latest;
            const advisory = latest && latest.analysis ? latest.analysis.maintenance || {} : {};
            const pending = data.events.filter(e => e.is_active);
            const history = data.events.filter(e => !e.is_active);

            const kpis = latest ? [
                C.kpi("Current priority", C.statusBadge(advisory.priority),
                    C.esc(C.fmtTime(latest.processed_at))),
                C.kpi("Recommended action", C.esc(advisory.action || "--"), ""),
                C.kpi("Pending recommendations", C.esc(pending.length), "awaiting completion or recovery"),
                C.kpi("Completed by operator", C.esc(data.events.filter(e => e.completed_at).length),
                    `${C.esc(history.filter(e => e.status === "CLEARED").length)} cleared by recovery`)
            ].join("") : `<div class="mod-empty">No maintenance assessments recorded yet.</div>`;

            const list = items => items && items.length
                ? `<ul class="mod-list">${items.map(item => `<li>${C.esc(item)}</li>`).join("")}</ul>`
                : '<div class="muted-text">None.</div>';

            const details = e => {
                const d = e.details || {};
                return `
                    <strong>${C.esc(d.action || "--")}</strong>
                    ${list(d.recommendations)}
                    ${d.reasons && d.reasons.length ? `<span class="muted-text">Reason: ${C.esc(d.reasons.join("; "))}</span>` : ""}
                `;
            };

            const components = e => {
                const d = e.details || {};
                return d.affected_components && d.affected_components.length
                    ? `${C.esc(d.affected_components.join(", "))}<br><span class="muted-text">from ${C.esc((d.affected_parameters || []).map(C.fmtLabel).join(", "))}</span>`
                    : '<span class="muted-text">Not identified</span>';
            };

            const pendingActions = e => [
                e.acknowledged_at ? "" : C.actionButton(e.event_id, "acknowledge", "Acknowledge"),
                C.actionButton(e.event_id, "complete", "Mark completed")
            ].join(" ");

            const historyColumns = [
                { label: "Priority", render: e => C.statusBadge(e.type) },
                { label: "Recommendation", render: details },
                { label: "Affected component (derived)", render: components },
                { label: "Issued at", render: e => C.esc(C.fmtTime(e.start_time)) },
                { label: "Last observed", render: e => C.esc(C.fmtTime(e.last_observed_time)) },
                { label: "Cleared (advisor NORMAL)", render: C.endCell },
                { label: "Completed (operator)", render: e => e.completed_at ? `${C.esc(C.fmtTime(e.completed_at))}${e.note ? `<br><span class="muted-text">${C.esc(e.note)}</span>` : ""}` : "--" },
                { label: "Duration", render: e => C.esc(C.fmtDuration(e.duration_seconds)) },
                { label: "Status", render: e => C.statusBadge(e.status) }
            ];

            return `
                <div class="mod-toolbar">${C.rangeSelect("mtRange", ui.range)}</div>

                <div class="mod-kpis">${kpis}</div>

                ${latest ? C.section("Current advisory",
                    `<div class="mod-grid-2">
                        <div><strong class="mod-subhead">Recommendations</strong>${list(advisory.recommendations)}</div>
                        <div><strong class="mod-subhead">Reasons</strong>${list(advisory.reasons)}</div>
                     </div>`, "",
                    `Fault ${C.esc(C.fmtLabel(advisory.predicted_fault))} · health ${C.fmtNum(advisory.health_index, 1)}% (${C.esc(advisory.health_status || "--")}) · degradation ${C.esc(advisory.degradation_level || "--")} · RUL ${advisory.rul_steps === null || advisory.rul_steps === undefined ? "not estimable" : `${C.fmtNum(advisory.rul_steps, 1)} steps`}`) : ""}

                ${C.section("Pending maintenance",
                    C.table([...historyColumns.slice(0, 5), { label: "Status", render: e => C.statusBadge(e.status) }, { label: "Actions", render: pendingActions }],
                        pending, "No pending maintenance recommendations."))}

                ${C.section("Maintenance history", C.table(historyColumns, history, "No closed recommendations yet."), "",
                    "Affected component is derived from the FaultExplainer contributing parameters (or parameters scoring below 90) through a fixed parameter→subsystem mapping.")}
            `;

        },

        afterRender(body, data, ui, reload) {

            body.querySelector("#mtRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

            C.bindEventActions(body, reload);

        }

    });

})();
