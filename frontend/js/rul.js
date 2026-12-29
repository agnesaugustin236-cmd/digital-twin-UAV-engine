/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   RUL ESTIMATION MODULE (sidebar: RUL Estimation)

   Data: RULEstimator output per processed record
   (GET /history/cycles). The estimator's unit is pipeline
   steps (processed records), not flight cycles or hours.
   rul_steps is null when the health trend is not declining;
   that is shown as "Not estimable", never as a number.
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;


    C.createModule({

        name: "rul",

        ui: { range: C.getSettings().defaultRange },

        async load(ui) {

            const start = C.rangeStart(ui.range);

            const [cycles, latest, config] = await Promise.all([
                C.get("/history/cycles", { start, limit: 2000, order: "desc" }),
                C.get("/history/cycles", { limit: 1, order: "desc", include_analysis: true }),
                C.getConfig().catch(() => null)
            ]);

            return {
                cycles: cycles.cycles.reverse(),
                latest: latest.cycles[0] || null,
                estimator: config ? config.rul_estimator : {}
            };

        },

        view(data, ui) {

            const latest = data.latest;
            const rul = latest && latest.analysis ? latest.analysis.rul || {} : {};
            const estimable = data.cycles.filter(c => c.rul_steps !== null);
            const estimator = data.estimator || {};

            const kpis = latest ? [
                C.kpi("Remaining useful life",
                    latest.rul_steps === null
                        ? "Not estimable"
                        : `${C.fmtNum(latest.rul_steps, 1)} <small>steps</small>`,
                    latest.rul_steps === null
                        ? "health trend is not declining"
                        : C.esc(C.fmtTime(latest.processed_at))),
                C.kpi("RUL category", C.statusBadge(latest.rul_category), ""),
                C.kpi("Estimate confidence",
                    latest.rul_confidence === null ? "--" : `${C.fmtNum(latest.rul_confidence * 100, 0)}%`,
                    "RULEstimator confidence"),
                C.kpi("Failure threshold",
                    `${C.fmtNum(rul.failure_threshold ?? estimator.failure_threshold, 0)}%`,
                    `current health ${C.fmtNum(rul.current_health, 1)}%`)
            ].join("") : `<div class="mod-empty">No RUL estimates recorded yet.</div>`;

            const windowText = latest && latest.rul_steps !== null
                ? `At the current degradation rate the health index reaches the failure threshold in about
                   <strong>${C.fmtNum(latest.rul_steps, 1)} processed records</strong>
                   (category ${C.esc(latest.rul_category)}). Converting this to calendar time is not
                   supported: it would require assuming a fixed sampling interval.`
                : "No maintenance window can be estimated: the RUL estimator reports no declining health trend.";

            const categories = estimator.critical_steps !== undefined ? C.table([
                { label: "Category", render: r => C.statusBadge(r[0]) },
                { label: "RUL (steps)", render: r => C.esc(r[1]) }
            ], [
                ["CRITICAL", `≤ ${estimator.critical_steps}`],
                ["LOW", `≤ ${estimator.low_steps}`],
                ["MODERATE", `≤ ${estimator.moderate_steps}`],
                ["HIGH", `≤ ${estimator.high_steps}`],
                ["VERY_HIGH", `> ${estimator.high_steps} or not declining`]
            ]) : "";

            const historyTable = C.table([
                { label: "Processed at", render: r => C.esc(C.fmtTime(r.processed_at)) },
                { label: "RUL (steps)", render: r => r.rul_steps === null ? "Not estimable" : C.fmtNum(r.rul_steps, 1) },
                { label: "Category", render: r => C.statusBadge(r.rul_category) },
                { label: "Confidence", render: r => r.rul_confidence === null ? "--" : `${C.fmtNum(r.rul_confidence * 100, 0)}%` },
                { label: "Health index", render: r => `${C.fmtNum(r.health_index, 1)}%` },
                { label: "Trend", render: r => C.esc(C.fmtLabel(r.trend_direction)) }
            ], [...data.cycles].reverse().slice(0, Number(C.getSettings().tableRows) || 50),
                "No RUL estimates in the selected range.");

            return `
                <div class="mod-toolbar">${C.rangeSelect("rlRange", ui.range)}</div>

                <div class="mod-kpis">${kpis}</div>

                ${C.section("RUL trend", C.chartBox("rlChart", 230), "",
                    `${C.esc(estimable.length)} of ${C.esc(data.cycles.length)} records in range had an estimable RUL; gaps in the line are records where it was not estimable.`)}

                <div class="mod-grid-2">
                    ${C.section("Estimated maintenance window", `<p class="mod-text">${windowText}</p>`)}
                    ${C.section("RUL categories (estimator configuration)", categories || '<div class="mod-empty">Configuration unavailable.</div>')}
                </div>

                ${C.section("Estimation history", historyTable)}
            `;

        },

        afterRender(body, data, ui, reload) {

            body.querySelector("#rlRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

            C.drawSeries("rlChart", [C.series(data.cycles, "rul_steps", "RUL (steps)", "#4c8dff")], {
                yMin: 0,
                emptyText: "No estimable RUL in the selected range (health not declining)"
            });

        }

    });

})();
