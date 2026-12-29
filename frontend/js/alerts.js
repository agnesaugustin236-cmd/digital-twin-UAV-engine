/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   ALERTS MODULE (sidebar: Alerts)

   Data: lifecycle events (GET /events). By default the
   HealthMonitor rule alerts (category=alert); optionally every
   monitoring category. Severity of a HealthMonitor alert is the
   related parameter score mapped with the HealthMonitor bands.

   States: ACTIVE (ONGOING), ACKNOWLEDGED (still active, operator
   acknowledged), CLEARED (condition no longer observed).
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;

    const SCOPES = {
        alert: "Engine alerts (HealthMonitor)",
        "alert,anomaly,fault,health,degradation,maintenance,cyber": "All monitoring events"
    };


    C.createModule({

        name: "alerts",

        ui: { range: "all", scope: "alert", state: "all" },

        async load(ui) {

            const result = await C.get("/events", {
                category: ui.scope,
                start: C.rangeStart(ui.range),
                limit: 1000
            });

            return { events: result.events };

        },

        view(data, ui) {

            const events = data.events;

            const counts = {
                active: events.filter(e => e.is_active && !e.acknowledged_at).length,
                acknowledged: events.filter(e => e.is_active && e.acknowledged_at).length,
                cleared: events.filter(e => !e.is_active).length
            };

            const filtered = events.filter(e => {
                if (ui.state === "active") return e.is_active && !e.acknowledged_at;
                if (ui.state === "acknowledged") return e.is_active && e.acknowledged_at;
                if (ui.state === "cleared") return !e.is_active;
                return true;
            });

            const chips = [
                ["all", `All (${events.length})`],
                ["active", `Active (${counts.active})`],
                ["acknowledged", `Acknowledged (${counts.acknowledged})`],
                ["cleared", `Cleared (${counts.cleared})`]
            ].map(([value, label]) => `
                <button type="button" class="mod-chip ${ui.state === value ? "active" : ""}" data-state="${value}">${C.esc(label)}</button>
            `).join("");

            const table = C.table([
                {
                    label: "Alert",
                    render: e => `${C.esc((e.details || {}).message || (e.details || {}).description || C.fmtLabel(e.type))}`
                        + (ui.scope !== "alert" ? `<br><span class="muted-text">${C.esc(C.fmtLabel(e.category))}</span>` : "")
                },
                { label: "Severity", render: e => `${C.severityBadge(e.severity)}${e.peak_severity && e.peak_severity !== e.severity ? `<br><span class="muted-text">peak ${C.esc(e.peak_severity)}</span>` : ""}` },
                { label: "Triggered", render: e => C.esc(C.fmtTime(e.start_time)) },
                { label: "Last observed", render: e => C.esc(C.fmtTime(e.last_observed_time)) },
                { label: "Resolved", render: C.endCell },
                { label: "Duration", render: e => C.esc(C.fmtDuration(e.duration_seconds)) + (e.end_time ? "" : ' <span class="muted-text">(so far)</span>') },
                { label: "Acknowledged", render: e => e.acknowledged_at ? C.esc(C.fmtTime(e.acknowledged_at)) : "--" },
                {
                    label: "State",
                    render: e => C.statusBadge(
                        !e.is_active ? (e.status === "COMPLETED" ? "COMPLETED" : "CLEARED")
                            : e.acknowledged_at ? "ACKNOWLEDGED" : "ACTIVE"
                    )
                },
                {
                    label: "Actions",
                    render: e => e.is_active && !e.acknowledged_at
                        ? C.actionButton(e.event_id, "acknowledge", "Acknowledge")
                        : ""
                }
            ], filtered, "No alerts for this filter.");

            return `
                <div class="mod-toolbar">
                    ${C.rangeSelect("alRange", ui.range)}
                    <label class="mod-field"><span>Scope</span>
                        <select id="alScope" class="trend-selector">
                            ${Object.entries(SCOPES).map(([value, label]) => `<option value="${value}" ${value === ui.scope ? "selected" : ""}>${C.esc(label)}</option>`).join("")}
                        </select>
                    </label>
                </div>

                <div class="mod-kpis">
                    ${C.kpi("Active", C.esc(counts.active), "not acknowledged", counts.active ? "tone-bad" : "")}
                    ${C.kpi("Acknowledged", C.esc(counts.acknowledged), "still active")}
                    ${C.kpi("Cleared", C.esc(counts.cleared), "condition no longer observed")}
                    ${C.kpi("Total in range", C.esc(events.length), "")}
                </div>

                ${C.section("Alert history", `<div class="mod-chip-row">${chips}</div>${table}`, "",
                    "Trigger, last-observed and resolved times are backend processing times. An alert is resolved only when a record without that condition is processed.")}
            `;

        },

        afterRender(body, data, ui, reload, paint) {

            body.querySelector("#alRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

            body.querySelector("#alScope")?.addEventListener("change", event => {
                ui.scope = event.target.value;
                reload(true);
            });

            body.querySelectorAll("[data-state]").forEach(chip => {
                chip.addEventListener("click", () => {
                    ui.state = chip.dataset.state;
                    paint();
                });
            });

            C.bindEventActions(body, reload);

        }

    });

})();
