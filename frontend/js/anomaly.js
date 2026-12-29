/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   ANOMALY DETECTION MODULE (sidebar: Anomaly Detection)

   Data: Isolation Forest output per processed record
   (GET /history/cycles) and anomaly lifecycle events
   (GET /events?category=anomaly).

   The Isolation Forest returns only is_anomaly and a score.
   "Type" is the fault classification of the anomalous records
   (or "unclassified"); "severity" is the worst severity of the
   FaultExplainer contributing factors. Both are labelled as
   derived in the UI.
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;


    C.createModule({

        name: "anomaly",

        ui: { range: C.getSettings().defaultRange, expanded: null },

        async load(ui) {

            const start = C.rangeStart(ui.range);

            const [cycles, events] = await Promise.all([
                C.get("/history/cycles", { start, limit: 2000, order: "desc" }),
                C.get("/events", { category: "anomaly", start, limit: 300 })
            ]);

            return {
                cycles: cycles.cycles.reverse(),
                totals: cycles.totals,
                events: events.events
            };

        },

        view(data, ui) {

            const latest = data.cycles[data.cycles.length - 1];
            const active = data.events.filter(e => e.is_active);
            const rate = data.totals.total
                ? (data.totals.anomalies / data.totals.total) * 100
                : null;

            const kpis = latest ? [
                C.kpi("Current record",
                    latest.is_anomaly ? C.severityBadge("HIGH").replace("HIGH", "ANOMALY") : C.statusBadge("NORMAL"),
                    C.esc(C.fmtTime(latest.processed_at))),
                C.kpi("Anomaly score", C.fmtNum(latest.anomaly_score, 4),
                    "&gt; 0 = anomalous (Isolation Forest)"),
                C.kpi("Active anomaly events", C.esc(active.length),
                    active[0] ? `since ${C.esc(C.fmtTime(active[0].start_time))}` : "none ongoing"),
                C.kpi("Anomalous records in range",
                    rate === null ? "--" : `${C.fmtNum(rate, 1)}%`,
                    `${C.esc(data.totals.anomalies)} of ${C.esc(data.totals.total)}`)
            ].join("") : `<div class="mod-empty">No records processed yet.</div>`;

            const details = event => {
                const factors = (event.details && event.details.contributing_factors) || [];
                if (ui.expanded !== event.event_id) {
                    return `<button type="button" class="mod-action-button" data-expand="${C.esc(event.event_id)}">Factors (${factors.length})</button>`;
                }
                return `
                    <button type="button" class="mod-action-button" data-expand="">Hide</button>
                    ${factors.length ? `<ul class="mod-list">${factors.map(f => `
                        <li>${C.esc(C.fmtLabel(f.parameter))}: ${C.fmtNum(f.value, 2)}
                            (expected ${C.fmtNum(f.expected_min, 1)}–${C.fmtNum(f.expected_max, 1)}) ${C.severityBadge(f.severity)}</li>
                    `).join("")}</ul>` : '<div class="muted-text">No contributing factors reported.</div>'}
                `;
            };

            return `
                <div class="mod-toolbar">${C.rangeSelect("anRange", ui.range)}</div>

                <div class="mod-kpis">${kpis}</div>

                ${C.section("Anomaly score over time", C.chartBox("anChart", 230), "",
                    "Dashed line at 0 is the Isolation Forest decision boundary.")}

                ${C.section("Anomaly events",
                    C.eventTable(data.events, {
                        typeLabel: "Type (derived)",
                        startLabel: "First observed",
                        endLabel: "Resolved at",
                        extraColumns: [
                            { label: "Latest score", render: e => C.fmtNum(e.details && e.details.anomaly_score, 4) }
                        ],
                        actions: details,
                        emptyText: "No anomalies recorded in the selected range."
                    }), "",
                    "Consecutive anomalous records form one event. It is ACTIVE (ONGOING) until a non-anomalous record is processed. Severity = worst FaultExplainer factor severity (UNRATED when none).")}
            `;

        },

        afterRender(body, data, ui, reload, paint) {

            body.querySelector("#anRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

            body.querySelectorAll("[data-expand]").forEach(button => {
                button.addEventListener("click", () => {
                    ui.expanded = button.dataset.expand || null;
                    paint();
                });
            });

            C.drawSeries("anChart", [C.series(data.cycles, "anomaly_score", "Anomaly score", "#ef4444")], {
                lines: [{ value: 0, label: "decision boundary", color: "#f4b93f" }]
            });

        }

    });

})();
