/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   FAULT PREDICTION MODULE (sidebar: Fault Prediction)

   Data: Random Forest prediction per processed record
   (GET /history/cycles), predicted-fault events
   (category=fault), labelled ground-truth fault events
   (category=actual_fault) and predicted-vs-actual evaluation
   (GET /fault/evaluation).

   Note: when the Isolation Forest finds no anomaly, the
   pipeline's consistency rule reports "normal" with
   confidence 1.0; that confidence is not a model output.
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;


    C.createModule({

        name: "fault",

        ui: { range: C.getSettings().defaultRange },

        async load(ui) {

            const start = C.rangeStart(ui.range);

            const [latest, cycles, predicted, actual, evaluation] = await Promise.all([
                C.get("/history/cycles", { limit: 1, order: "desc", include_analysis: true }),
                C.get("/history/cycles", { start, limit: 100, order: "desc" }),
                C.get("/events", { category: "fault", start, limit: 200 }),
                C.get("/events", { category: "actual_fault", start, limit: 200 }),
                C.get("/fault/evaluation", { start })
            ]);

            return {
                latest: latest.cycles[0] || null,
                cycles: cycles.cycles,
                predicted: predicted.events,
                actual: actual.events,
                evaluation
            };

        },

        view(data, ui) {

            const latest = data.latest;
            const prediction = latest && latest.analysis
                ? latest.analysis.fault_prediction || {}
                : {};
            const probabilities = prediction.probabilities || prediction.fault_probabilities || {};
            const forcedNormal = latest && !latest.is_anomaly;
            const evaluation = data.evaluation;

            const kpis = latest ? [
                C.kpi("Predicted fault", C.esc(C.fmtLabel(latest.predicted_fault)),
                    C.esc(C.fmtTime(latest.processed_at))),
                C.kpi("Confidence",
                    latest.fault_confidence === null ? "--" : `${C.fmtNum(latest.fault_confidence * 100, 1)}%`,
                    forcedNormal
                        ? "no anomaly → pipeline reports normal (not a model probability)"
                        : "Random Forest class probability"),
                C.kpi("Actual label (record)", C.esc(C.fmtLabel(latest.actual_fault, "unlabelled")),
                    latest.actual_fault === null
                        ? "record carries no ground truth"
                        : latest.actual_fault === latest.predicted_fault ? "matches prediction" : "differs from prediction"),
                C.kpi("Labelled accuracy (range)",
                    evaluation.accuracy === null ? "--" : `${C.fmtNum(evaluation.accuracy * 100, 1)}%`,
                    `${C.esc(evaluation.labelled_records)} labelled records`)
            ].join("") : `<div class="mod-empty">No predictions recorded yet.</div>`;

            const probabilityBars = C.bars(
                Object.entries(probabilities)
                    .sort((a, b) => b[1] - a[1])
                    .map(([label, value]) => [label, Number(value) * 100])
            );

            const historyTable = C.table([
                { label: "Processed at", render: r => C.esc(C.fmtTime(r.processed_at)) },
                { label: "Predicted", render: r => C.esc(C.fmtLabel(r.predicted_fault)) },
                { label: "Confidence", render: r => r.fault_confidence === null ? "--" : `${C.fmtNum(r.fault_confidence * 100, 1)}%` },
                { label: "Anomaly", render: r => r.is_anomaly ? "Yes" : "No" },
                { label: "Actual", render: r => C.esc(C.fmtLabel(r.actual_fault, "unlabelled")) },
                {
                    label: "Match",
                    render: r => r.actual_fault === null
                        ? "--"
                        : r.actual_fault === r.predicted_fault
                            ? '<span class="green-text">✓</span>'
                            : '<span class="red-text">✗</span>'
                }
            ], data.cycles, "No predictions in the selected range.");

            const classes = evaluation.classes || [];
            const matrix = evaluation.confusion_matrix || {};
            const confusion = classes.length ? `
                <div class="mod-table-wrap">
                    <table class="mod-table mod-matrix">
                        <thead><tr><th>Actual \\ Predicted</th>${classes.map(c => `<th>${C.esc(C.fmtLabel(c))}</th>`).join("")}</tr></thead>
                        <tbody>
                            ${classes.filter(c => matrix[c]).map(actual => `
                                <tr><th>${C.esc(C.fmtLabel(actual))}</th>
                                ${classes.map(p => {
                                    const value = (matrix[actual] || {})[p] || 0;
                                    return `<td class="${value ? (p === actual ? "hit" : "miss") : ""}">${value || ""}</td>`;
                                }).join("")}</tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            ` : `<div class="mod-empty">No labelled records in the selected range.</div>`;

            const perClass = C.table([
                { label: "Class", render: r => C.esc(C.fmtLabel(r.class)) },
                { label: "Support", render: r => C.esc(r.support) },
                { label: "Precision", render: r => r.precision === null ? "--" : `${C.fmtNum(r.precision * 100, 1)}%` },
                { label: "Recall", render: r => r.recall === null ? "--" : `${C.fmtNum(r.recall * 100, 1)}%` }
            ], evaluation.per_class, "No labelled records.");

            return `
                <div class="mod-toolbar">${C.rangeSelect("ftRange", ui.range)}</div>

                <div class="mod-kpis">${kpis}</div>

                <div class="mod-grid-2">
                    ${C.section("Class probabilities (latest record)", probabilityBars)}
                    ${C.section("Per-class evaluation", perClass, "", C.esc(evaluation.note))}
                </div>

                ${C.section("Predicted vs actual (confusion matrix)", confusion)}

                ${C.section("Predicted fault events",
                    C.eventTable(data.predicted, {
                        typeLabel: "Predicted fault",
                        extraColumns: [
                            { label: "Last confidence", render: e => e.details && e.details.confidence !== null && e.details.confidence !== undefined ? `${C.fmtNum(e.details.confidence * 100, 1)}%` : "--" }
                        ],
                        emptyText: "No non-normal fault predictions in the selected range."
                    }), "",
                    "Repeated predictions of the same fault update one event; a different fault REPLACES it; a normal prediction CLEARS it.")}

                ${C.section("Actual (labelled) fault occurrences",
                    C.eventTable(data.actual, {
                        typeLabel: "Labelled fault",
                        emptyText: "No labelled faults in the selected range."
                    }), "",
                    "Built from the fault_label carried by each record.")}

                ${C.section("Prediction history (latest 100 records)", historyTable)}
            `;

        },

        afterRender(body, data, ui, reload) {

            body.querySelector("#ftRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

        }

    });

})();
