/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   ENGINE HEALTH MODULE (sidebar: Engine Health)

   Data: GET /history/cycles (health_index / health_status per
   processed record), GET /health/transitions (status changes
   between consecutive records), GET /events?category=health
   (periods below HEALTHY with start / recovery / duration).
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;


    C.createModule({

        name: "health",

        ui: { range: C.getSettings().defaultRange },

        async load(ui) {

            const start = C.rangeStart(ui.range);

            const [cycles, latest, transitions, events] = await Promise.all([
                C.get("/history/cycles", { start, limit: 2000, order: "desc" }),
                C.get("/history/cycles", { limit: 1, order: "desc", include_analysis: true }),
                C.get("/health/transitions", { start, limit: 200 }),
                C.get("/events", { category: "health", start, limit: 200 })
            ]);

            return {
                cycles: cycles.cycles.reverse(),
                latest: latest.cycles[0] || null,
                transitions: transitions.transitions,
                events: events.events
            };

        },

        view(data, ui) {

            const latest = data.latest;
            const health = latest && latest.analysis ? latest.analysis.health || {} : {};
            const values = data.cycles.map(c => c.health_index).filter(v => v !== null);
            const lastChange = data.transitions[0];

            const kpis = latest ? [
                C.kpi("Current health index", `${C.fmtNum(latest.health_index, 1)}%`,
                    C.esc(C.fmtTime(latest.processed_at))),
                C.kpi("Health status", C.statusBadge(latest.health_status),
                    lastChange
                        ? `since ${C.esc(C.fmtTime(lastChange.time))}`
                        : "no status change in range"),
                C.kpi("Range min / avg / max",
                    values.length
                        ? `${C.fmtNum(Math.min(...values), 1)} / ${C.fmtNum(values.reduce((a, b) => a + b, 0) / values.length, 1)} / ${C.fmtNum(Math.max(...values), 1)}`
                        : "--",
                    `${C.esc(values.length)} samples`),
                C.kpi("Status changes in range", C.esc(data.transitions.length),
                    `${C.esc(data.transitions.filter(t => t.direction === "deterioration").length)} deteriorations · ${C.esc(data.transitions.filter(t => t.direction === "recovery").length)} recoveries`)
            ].join("") : `<div class="mod-empty">No health assessments recorded yet.</div>`;

            const scores = Object.entries(health.parameter_scores || {});

            const transitionsTable = C.table([
                { label: "Time", render: t => C.esc(C.fmtTime(t.time)) },
                { label: "From", render: t => C.statusBadge(t.from) },
                { label: "To", render: t => C.statusBadge(t.to) },
                { label: "Change", render: t => `<span class="mod-dir ${C.esc(t.direction)}">${C.esc(t.direction)}</span>` },
                { label: "Health index", render: t => `${C.fmtNum(t.health_index, 1)}%` }
            ], data.transitions, "No health status changes in the selected range.");

            const recommendations = (health.recommendations || []).map(r => `<li>${C.esc(r)}</li>`).join("");
            const alerts = (health.alerts || []).map(a => `<li>${C.esc(a)}</li>`).join("");

            return `
                <div class="mod-toolbar">${C.rangeSelect("hlRange", ui.range)}</div>

                <div class="mod-kpis">${kpis}</div>

                ${C.section("Health index over time", C.chartBox("hlChart", 240), "",
                    "Dashed lines: HealthMonitor status bands (HEALTHY ≥ 90, DEGRADED ≥ 75, WARNING ≥ 50).")}

                <div class="mod-grid-2">
                    ${C.section("Parameter health scores (latest record)", C.bars(scores))}
                    ${C.section("Latest assessment",
                        `<strong class="mod-subhead">Alerts</strong>
                         ${alerts ? `<ul class="mod-list">${alerts}</ul>` : '<div class="mod-empty">No alerts.</div>'}
                         <strong class="mod-subhead">Recommendations</strong>
                         ${recommendations ? `<ul class="mod-list">${recommendations}</ul>` : '<div class="mod-empty">None.</div>'}`)}
                </div>

                ${C.section("Recovery and deterioration history", transitionsTable, "",
                    "Each row is a change of health status between two consecutive processed records.")}

                ${C.section("Health events (periods below HEALTHY)",
                    C.eventTable(data.events, {
                        typeLabel: "Latest status",
                        startLabel: "Started",
                        endLabel: "Recovered to HEALTHY",
                        emptyText: "No periods below HEALTHY recorded."
                    }), "",
                    "An event stays ONGOING until a HEALTHY record is processed; no recovery time is assumed.")}
            `;

        },

        afterRender(body, data, ui, reload) {

            body.querySelector("#hlRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

            C.drawSeries("hlChart", [C.series(data.cycles, "health_index", "Health index", "#22c55e")], {
                yMin: 0,
                yMax: 100,
                lines: [
                    { value: 90, label: "HEALTHY", color: "#22c55e" },
                    { value: 75, label: "DEGRADED", color: "#f4b93f" },
                    { value: 50, label: "WARNING", color: "#ef4444" }
                ]
            });

        }

    });

})();
