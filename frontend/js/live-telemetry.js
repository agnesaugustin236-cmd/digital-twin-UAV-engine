/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   LIVE TELEMETRY MODULE (sidebar: Live Telemetry)

   Data: GET /telemetry/history, GET /telemetry/stats,
         GET /config (normal ranges). All values are records
         actually processed by the backend.
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;

    const SENSORS = [
        ["rpm", "RPM", "rpm", 0],
        ["cht", "Cylinder Head Temp.", "°C", 1],
        ["egt", "Exhaust Gas Temp.", "°C", 1],
        ["oil_pressure", "Oil Pressure", "psi", 1],
        ["oil_temperature", "Oil Temperature", "°C", 1],
        ["fuel_flow", "Fuel Flow", "L/h", 2],
        ["vibration", "Vibration", "mm/s", 2],
        ["battery_voltage", "Battery Voltage", "V", 2],
        ["alternator_voltage", "Alternator Voltage", "V", 2],
        ["alternator_current", "Alternator Current", "A", 2],
        ["injection_timing", "Injection Timing", "°", 2]
    ];

    const COLORS = ["#22c55e", "#4c8dff", "#f4b93f", "#22d3ee", "#8b5cf6", "#ef4444"];


    C.createModule({

        name: "telemetry",

        ui: {
            range: C.getSettings().defaultRange,
            sensors: ["rpm", "cht", "egt", "oil_pressure"]
        },

        async load(ui) {

            const start = C.rangeStart(ui.range);
            const rows = Number(C.getSettings().tableRows) || 50;

            const [config, history, stats] = await Promise.all([
                C.getConfig().catch(() => null),
                C.get("/telemetry/history", { start, limit: 2000, order: "desc" }),
                C.get("/telemetry/stats", { start })
            ]);

            return {
                ranges: config ? config.parameter_ranges : {},
                records: history.records,
                total: history.total,
                stats,
                rows
            };

        },

        view(data, ui) {

            const latest = data.records[0];

            const current = latest
                ? SENSORS.map(([key, label, unit, digits]) => C.kpi(
                    label,
                    `${C.fmtNum(latest[key], digits)} <small>${C.esc(unit)}</small>`,
                    rangeText(data.ranges[key], unit)
                )).join("")
                : `<div class="mod-empty">No telemetry has been processed yet.</div>`;

            const chips = SENSORS.map(([key, label]) => `
                <button type="button"
                    class="mod-chip ${ui.sensors.includes(key) ? "active" : ""}"
                    data-sensor="${key}">${C.esc(label)}</button>
            `).join("");

            const charts = ui.sensors.map(key => {
                const meta = SENSORS.find(s => s[0] === key);
                return `
                    <div class="mod-chart-card">
                        <span>${C.esc(meta[1])} (${C.esc(meta[2])})</span>
                        ${C.chartBox(`ltChart_${key}`, 170)}
                    </div>
                `;
            }).join("");

            const statsRows = SENSORS.map(([key, label, unit, digits]) => {
                const s = data.stats.sensors[key] || {};
                return { key, label, unit, digits, ...s };
            });

            const statsTable = C.table([
                { label: "Sensor", render: r => C.esc(r.label) },
                { label: "Min", render: r => `${C.fmtNum(r.min, r.digits)} ${C.esc(r.unit)}` },
                { label: "Max", render: r => `${C.fmtNum(r.max, r.digits)} ${C.esc(r.unit)}` },
                { label: "Average", render: r => `${C.fmtNum(r.avg, r.digits)} ${C.esc(r.unit)}` },
                { label: "Samples", render: r => C.esc(r.count) },
                { label: "Normal range", render: r => C.esc(rangeText(data.ranges[r.key], r.unit)) }
            ], data.stats.samples ? statsRows : [], "No telemetry in the selected range.");

            const historyTable = C.table([
                { label: "Processed at", render: r => C.esc(C.fmtTime(r.processed_at)) },
                { label: "Record timestamp", render: r => C.esc(C.fmtTime(r.source_timestamp)) },
                ...SENSORS.slice(0, 8).map(([key, label, unit, digits]) => ({
                    label: `${label} (${unit})`,
                    render: r => C.fmtNum(r[key], digits)
                })),
                { label: "Health", render: r => C.statusBadge(r.health_status) },
                { label: "Anomaly", render: r => r.is_anomaly ? C.severityBadge("HIGH") : "No" }
            ], data.records.slice(0, data.rows), "No telemetry in the selected range.");

            const coverage = data.stats.samples
                ? `${C.fmtTime(data.stats.first_processed_at)} → ${C.fmtTime(data.stats.last_processed_at)}`
                : "No samples";

            return `
                <div class="mod-toolbar">
                    ${C.rangeSelect("ltRange", ui.range)}
                    <span class="mod-note">
                        ${C.esc(data.stats.samples)} samples · ${C.esc(coverage)}
                    </span>
                    <a class="secondary-button" target="_blank" rel="noopener"
                       href="${C.csvUrl({ dataset: "telemetry", start: C.rangeStart(ui.range) })}">
                       Export CSV
                    </a>
                </div>

                ${C.section(
                    "Latest processed reading",
                    `<div class="mod-kpis mod-kpis-wide">${current}</div>`,
                    "",
                    latest
                        ? `Processed by backend at ${C.esc(C.fmtTime(latest.processed_at))}
                           · record timestamp ${C.esc(C.fmtTime(latest.source_timestamp))}`
                        : ""
                )}

                ${C.section(
                    "Sensor trends",
                    `<div class="mod-chip-row">${chips}</div>
                     <div class="mod-chart-grid">${charts || '<div class="mod-empty">Select a sensor.</div>'}</div>`,
                    "",
                    "Dashed lines mark the engine specification normal range."
                )}

                ${C.section("Statistics for selected range", statsTable)}

                ${C.section(
                    "Telemetry history",
                    historyTable,
                    "",
                    `Showing newest ${C.esc(Math.min(data.rows, data.records.length))}
                     of ${C.esc(data.total)} records in range (rows per table: Settings).`
                )}
            `;

        },

        afterRender(body, data, ui, reload, paint) {

            body.querySelector("#ltRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

            body.querySelectorAll("[data-sensor]").forEach(chip => {
                chip.addEventListener("click", () => {
                    const key = chip.dataset.sensor;
                    ui.sensors = ui.sensors.includes(key)
                        ? ui.sensors.filter(s => s !== key)
                        : [...ui.sensors, key];
                    paint();
                });
            });

            const ascending = [...data.records].reverse();

            ui.sensors.forEach((key, index) => {
                const range = data.ranges[key] || {};
                C.drawSeries(
                    `ltChart_${key}`,
                    [C.series(ascending, key, key, COLORS[index % COLORS.length])],
                    {
                        lines: [
                            { value: range.min, label: "min", color: "#66748e" },
                            { value: range.max, label: "max", color: "#66748e" }
                        ]
                    }
                );
            });

        }

    });


    function rangeText(range, unit) {

        if (!range) {
            return "";
        }

        return `normal ${C.fmtNum(range.min, 1)} – ${C.fmtNum(range.max, 1)} ${unit}`;

    }

})();
