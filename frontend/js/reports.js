/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   REPORTS MODULE (sidebar: Reports)

   Data: GET /reports/summary (daily / weekly / monthly, local
   calendar), CSV via GET /reports/export.csv, PDF via the
   browser's print dialog (no extra dependency).

   A report covers only the time the system actually processed
   telemetry; its coverage window is shown and empty periods
   say so.
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;


    function today() {

        const now = new Date();

        if (C.getSettings().timezone === "utc") {
            return now.toISOString().slice(0, 10);
        }

        const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);

        return local.toISOString().slice(0, 10);

    }


    function offset() {

        return C.getSettings().timezone === "utc"
            ? 0
            : new Date().getTimezoneOffset();

    }


    const SENSORS = [
        ["rpm", "RPM", 0], ["cht", "CHT (°C)", 1], ["egt", "EGT (°C)", 1],
        ["oil_pressure", "Oil pressure (psi)", 1], ["oil_temperature", "Oil temp. (°C)", 1],
        ["fuel_flow", "Fuel flow (L/h)", 2], ["vibration", "Vibration (mm/s)", 2],
        ["battery_voltage", "Battery (V)", 2]
    ];


    C.createModule({

        name: "reports",

        ui: { period: "daily", date: today(), cache: null },

        async load(ui, force) {

            if (!force && ui.cache) {
                return ui.cache;
            }

            ui.cache = await C.get("/reports/summary", {
                period: ui.period,
                date: ui.date,
                tz_offset_minutes: offset()
            });

            return ui.cache;

        },

        view(report, ui) {

            const period = {
                start: report.window_start,
                end: report.window_end
            };

            const controls = `
                <div class="mod-toolbar mod-no-print">
                    <label class="mod-field"><span>Period</span>
                        <select id="rpPeriod" class="trend-selector">
                            ${["daily", "weekly", "monthly"].map(p => `<option value="${p}" ${p === ui.period ? "selected" : ""}>${p}</option>`).join("")}
                        </select>
                    </label>
                    <label class="mod-field"><span>Date</span>
                        <input type="date" id="rpDate" class="trend-selector" value="${C.esc(ui.date)}">
                    </label>
                    <button type="button" class="primary-button" id="rpGenerate">Generate</button>
                    <button type="button" class="secondary-button" id="rpPrint">Print / Save as PDF</button>
                    <a class="secondary-button" target="_blank" rel="noopener" href="${C.csvUrl({ dataset: "telemetry", start: period.start, end: period.end })}">Telemetry CSV</a>
                    <a class="secondary-button" target="_blank" rel="noopener" href="${C.csvUrl({ dataset: "cycles", start: period.start, end: period.end })}">Analysis CSV</a>
                    <a class="secondary-button" target="_blank" rel="noopener" href="${C.csvUrl({ dataset: "events", start: period.start, end: period.end })}">Events CSV</a>
                </div>
            `;

            const title = `
                <div class="mod-report-title">
                    <h3>Engine Digital Twin ${C.esc(report.period)} report</h3>
                    <span>Period: ${C.esc(C.fmtTime(period.start))} → ${C.esc(C.fmtTime(period.end))}</span>
                    <span>Generated: ${C.esc(C.fmtTime(new Date().toISOString()))}</span>
                </div>
            `;

            if (!report.has_data) {
                return `${controls}${title}<div class="mod-empty">No telemetry was processed by the backend in this period.</div>`;
            }

            const coverage = report.coverage;
            const health = report.health;

            const statusRows = Object.entries(health.status_distribution || {});

            const healthSection = C.section("Engine health", `
                <div class="mod-kpis">
                    ${C.kpi("Records processed", C.esc(coverage.total), `${C.esc(coverage.anomalies)} anomalous`)}
                    ${C.kpi("Health min / avg / max", `${C.fmtNum(health.min, 1)} / ${C.fmtNum(health.avg, 1)} / ${C.fmtNum(health.max, 1)}`, "%")}
                    ${C.kpi("Last health", `${C.fmtNum(health.last, 1)}%`, C.esc(health.last_status || ""))}
                    ${C.kpi("Last RUL", report.rul.last_steps === null ? "Not estimable" : `${C.fmtNum(report.rul.last_steps, 1)} steps`, C.esc(report.rul.last_category || ""))}
                </div>
                ${C.table([
                    { label: "Health status", render: r => C.statusBadge(r[0]) },
                    { label: "Records", render: r => C.esc(r[1]) },
                    { label: "Share", render: r => `${C.fmtNum((r[1] / coverage.total) * 100, 1)}%` }
                ], statusRows)}
            `, "", `Data coverage: ${C.esc(C.fmtTime(coverage.first_processed_at))} → ${C.esc(C.fmtTime(coverage.last_processed_at))}`);

            const telemetrySection = C.section("Telemetry summary", C.table([
                { label: "Sensor", render: r => C.esc(r[1]) },
                { label: "Min", render: r => C.fmtNum(report.telemetry.sensors[r[0]].min, r[2]) },
                { label: "Average", render: r => C.fmtNum(report.telemetry.sensors[r[0]].avg, r[2]) },
                { label: "Max", render: r => C.fmtNum(report.telemetry.sensors[r[0]].max, r[2]) },
                { label: "Samples", render: r => C.esc(report.telemetry.sensors[r[0]].count) }
            ], SENSORS));

            const categoryRows = Object.entries(report.events || {});
            const eventsSection = C.section("Faults, anomalies and events", C.table([
                { label: "Category", render: r => C.esc(C.fmtLabel(r[0])) },
                { label: "Events", render: r => C.esc(r[1].total) },
                { label: "Still active", render: r => C.esc(r[1].active) },
                { label: "By type", render: r => C.esc(Object.entries(r[1].by_type).map(([k, v]) => `${C.fmtLabel(k)}: ${v}`).join(", ")) },
                { label: "By peak severity", render: r => C.esc(Object.entries(r[1].by_severity).map(([k, v]) => `${k}: ${v}`).join(", ")) },
                { label: "Total duration", render: r => C.esc(C.fmtDuration(r[1].total_duration_seconds)) }
            ], categoryRows, "No events in this period."));

            const evaluation = report.fault_evaluation;
            const faultSection = C.section("Fault prediction vs labels", `
                <p class="mod-text">Labelled records: ${C.esc(evaluation.labelled_records)} ·
                accuracy ${evaluation.accuracy === null ? "--" : `${C.fmtNum(evaluation.accuracy * 100, 1)}%`}</p>
                <p class="mod-note">${C.esc(evaluation.note)}</p>
            `);

            const maintenance = report.maintenance;
            const maintenanceSection = C.section("Maintenance", `
                <div class="mod-kpis">
                    ${C.kpi("Recommendations", C.esc(maintenance.recommendations), "")}
                    ${C.kpi("Pending", C.esc(maintenance.pending), "")}
                    ${C.kpi("Completed", C.esc(maintenance.completed), "by operator")}
                </div>
                ${C.table([
                    { label: "Advisor priority", render: r => C.statusBadge(r[0]) },
                    { label: "Records", render: r => C.esc(r[1]) }
                ], Object.entries(maintenance.priority_distribution || {}))}
            `);

            const eventList = C.section("Event log",
                C.eventTable(report.event_list || [], { showCategory: true, emptyText: "No events." }));

            return `
                ${controls}
                <div class="mod-report">
                    ${title}
                    ${healthSection}
                    ${telemetrySection}
                    ${eventsSection}
                    ${faultSection}
                    ${maintenanceSection}
                    ${eventList}
                </div>
            `;

        },

        afterRender(body, data, ui, reload) {

            const regenerate = () => {
                ui.period = body.querySelector("#rpPeriod").value;
                ui.date = body.querySelector("#rpDate").value || today();
                reload(true);
            };

            body.querySelector("#rpGenerate")?.addEventListener("click", regenerate);
            body.querySelector("#rpPeriod")?.addEventListener("change", regenerate);
            body.querySelector("#rpPrint")?.addEventListener("click", () => window.print());

        }

    });

})();
