/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   DEGRADATION TRACKING MODULE (sidebar: Degradation Tracking)

   Data: DegradationTracker output per processed record
   (GET /history/cycles), level changes
   (GET /degradation/transitions) and degradation events
   (category=degradation).

   Component-level degradation is not produced by the backend;
   the per-parameter HealthMonitor scores are shown instead and
   labelled as parameter health.
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;

    const LEVEL_VALUE = { NONE: 0, LOW: 1, MODERATE: 2, HIGH: 3, CRITICAL: 4 };


    C.createModule({

        name: "degradation",

        ui: { range: C.getSettings().defaultRange },

        async load(ui) {

            const start = C.rangeStart(ui.range);

            const [cycles, latest, transitions, events] = await Promise.all([
                C.get("/history/cycles", { start, limit: 2000, order: "desc" }),
                C.get("/history/cycles", { limit: 1, order: "desc", include_analysis: true }),
                C.get("/degradation/transitions", { start, limit: 200 }),
                C.get("/events", { category: "degradation", start, limit: 200 })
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
            const degradation = latest && latest.analysis ? latest.analysis.degradation || {} : {};
            const health = latest && latest.analysis ? latest.analysis.health || {} : {};

            const kpis = latest ? [
                C.kpi("Degradation level", C.statusBadge(latest.degradation_level),
                    C.esc(C.fmtTime(latest.processed_at))),
                C.kpi("Trend direction", C.esc(C.fmtLabel(degradation.trend_direction)),
                    `slope ${C.fmtNum(degradation.trend_slope, 3)} / step`),
                C.kpi("Degradation rate", C.fmtNum(degradation.degradation_rate, 3),
                    "health-index change per step"),
                C.kpi("Projected health", `${C.fmtNum(degradation.projected_health, 1)}%`,
                    `window ${C.fmtNum(degradation.health_start, 1)}% → ${C.fmtNum(degradation.health_current, 1)}%`)
            ].join("") : `<div class="mod-empty">No degradation assessments recorded yet.</div>`;

            const transitions = C.table([
                { label: "Time", render: t => C.esc(C.fmtTime(t.time)) },
                { label: "From", render: t => C.statusBadge(t.from) },
                { label: "To", render: t => C.statusBadge(t.to) },
                { label: "Change", render: t => `<span class="mod-dir ${C.esc(t.direction)}">${C.esc(t.direction)}</span>` },
                { label: "Health index", render: t => `${C.fmtNum(t.health_index, 1)}%` }
            ], data.transitions, "No degradation level changes in the selected range.");

            return `
                <div class="mod-toolbar">${C.rangeSelect("dgRange", ui.range)}</div>

                <div class="mod-kpis">${kpis}</div>

                <div class="mod-grid-2">
                    ${C.section("Health index (degradation basis)", C.chartBox("dgHealthChart", 220))}
                    ${C.section("Degradation level progression", C.chartBox("dgLevelChart", 220), "",
                        "0 = NONE, 1 = LOW, 2 = MODERATE, 3 = HIGH, 4 = CRITICAL")}
                </div>

                ${C.section("Timestamped degradation changes", transitions)}

                ${C.section("Degradation events",
                    C.eventTable(data.events, {
                        typeLabel: "Latest level",
                        startLabel: "Degradation detected",
                        endLabel: "Returned to NONE",
                        emptyText: "No degradation periods recorded in the selected range."
                    }))}

                ${C.section("Parameter health (latest record)",
                    C.bars(Object.entries(health.parameter_scores || {})), "",
                    "Component-level degradation is not produced by the backend. These are HealthMonitor per-parameter scores.")}
            `;

        },

        afterRender(body, data, ui, reload) {

            body.querySelector("#dgRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

            C.drawSeries("dgHealthChart", [C.series(data.cycles, "health_index", "Health index", "#22c55e")], {
                yMin: 0,
                yMax: 100
            });

            C.drawSeries("dgLevelChart", [C.series(
                data.cycles.map(c => ({
                    processed_at: c.processed_at,
                    level: c.degradation_level in LEVEL_VALUE ? LEVEL_VALUE[c.degradation_level] : null
                })),
                "level", "Level", "#f4b93f"
            )], { yMin: 0, yMax: 4 });

        }

    });

})();
