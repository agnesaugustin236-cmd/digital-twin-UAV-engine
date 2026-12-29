/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   SETTINGS MODULE (sidebar: Settings)

   - Local display preferences (browser localStorage).
   - Backend configuration shown READ-ONLY from GET /config:
     engine specification thresholds, health bands, RUL and
     degradation settings, models, integrity monitor, history.
     Editing backend thresholds is intentionally not offered:
     it would change how the trained pipeline scores health.
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;


    C.createModule({

        name: "settings",

        ui: { saved: null },

        async load(ui, force) {

            if (!force && ui.config) {
                return ui.config;
            }

            ui.config = await C.get("/config");

            return ui.config;

        },

        view(config, ui) {

            const settings = C.getSettings();
            const spec = config.engine_specification || {};
            const ranges = config.parameter_ranges || {};

            const limitRows = Object.keys(ranges).map(key => ({
                key,
                min: ranges[key].min,
                max: ranges[key].max,
                warning: spec[`${key}_warning`] ?? spec[`${key}_warning_low`] ?? null,
                critical: spec[`${key}_critical`] ?? spec[`${key}_critical_low`] ?? null
            }));

            const keyValues = object => C.table([
                { label: "Setting", render: r => C.esc(C.fmtLabel(r[0])) },
                { label: "Value", render: r => C.esc(typeof r[1] === "object" ? JSON.stringify(r[1]) : r[1]) }
            ], Object.entries(object || {}), "Not available.");

            const models = config.models || {};

            const select = (id, value, options) => `
                <select id="${id}" class="trend-selector">
                    ${options.map(([v, label]) => `<option value="${C.esc(v)}" ${String(v) === String(value) ? "selected" : ""}>${C.esc(label)}</option>`).join("")}
                </select>
            `;

            return `
                ${C.section("Display and refresh preferences (this browser)", `
                    <form id="stForm" class="mod-form">
                        <label class="mod-field"><span>Time display</span>
                            ${select("stTimezone", settings.timezone, [["local", `Browser local (${Intl.DateTimeFormat().resolvedOptions().timeZone})`], ["utc", "UTC"]])}
                        </label>
                        <label class="mod-field"><span>Module data refresh (seconds)</span>
                            <input id="stRefresh" type="number" min="2" max="300" class="trend-selector" value="${C.esc(settings.moduleRefreshSeconds)}">
                        </label>
                        <label class="mod-field"><span>Live telemetry interval (ms, applies after reload)</span>
                            <input id="stInterval" type="number" min="500" max="60000" step="100" class="trend-selector" value="${C.esc(settings.simulatorIntervalMs)}">
                        </label>
                        <label class="mod-field"><span>Rows per history table</span>
                            <input id="stRows" type="number" min="10" max="500" class="trend-selector" value="${C.esc(settings.tableRows)}">
                        </label>
                        <label class="mod-field"><span>Default time range</span>
                            ${select("stRange", settings.defaultRange, C.RANGES.map(r => [r[0], r[1]]))}
                        </label>
                        <label class="mod-field"><span>UAV label (local only — backend provides no UAV ID)</span>
                            <input id="stUav" type="text" maxlength="40" class="trend-selector" value="${C.esc(settings.uavLabel)}">
                        </label>
                        <div class="mod-toolbar">
                            <button type="submit" class="primary-button">Save preferences</button>
                            <button type="button" class="secondary-button" id="stReset">Reset to defaults</button>
                            ${ui.saved ? `<span class="mod-note">Saved ${C.esc(C.fmtTime(ui.saved))}</span>` : ""}
                        </div>
                    </form>
                `)}

                ${C.section("Engine and telemetry thresholds (backend, read-only)", C.table([
                    { label: "Parameter", render: r => C.esc(C.fmtLabel(r.key)) },
                    { label: "Normal min", render: r => C.fmtNum(r.min, 1) },
                    { label: "Normal max", render: r => C.fmtNum(r.max, 1) },
                    { label: "Warning", render: r => C.fmtNum(r.warning, 1) },
                    { label: "Critical", render: r => C.fmtNum(r.critical, 1) }
                ], limitRows), "", `Engine: ${C.esc(spec.engine_type || "--")} · source: digital_twin/engine/engine_spec.py`)}

                <div class="mod-grid-2">
                    ${C.section("Alert / health configuration (read-only)", keyValues(config.health_status_bands), "",
                        "Alert severity = related parameter score mapped with these bands (≥ 90 LOW, ≥ 75 MODERATE, ≥ 50 HIGH, otherwise CRITICAL).")}
                    ${C.section("RUL estimator (read-only)", keyValues(config.rul_estimator))}
                    ${C.section("Degradation tracker (read-only)", keyValues(config.degradation_tracker))}
                    ${C.section("Models (read-only)", keyValues({
                        runtime_training_records: models.runtime_training_records,
                        runtime_training_classes: (models.runtime_training_classes || []).join(", "),
                        anomaly_detector: models.anomaly_detector ? models.anomaly_detector.model : "--",
                        anomaly_contamination: models.anomaly_detector ? models.anomaly_detector.contamination : "--",
                        fault_predictor: models.fault_predictor ? (models.fault_predictor.model || "RandomForest") : "--"
                    }))}
                    ${C.section("Integrity monitor (read-only)", keyValues({
                        type: config.integrity_monitor ? config.integrity_monitor.type : "--",
                        stuck_window_records: config.integrity_monitor ? config.integrity_monitor.stuck_window_records : "--",
                        future_tolerance_seconds: config.integrity_monitor ? config.integrity_monitor.future_tolerance_seconds : "--"
                    }))}
                    ${C.section("History storage (read-only)", keyValues({
                        database: config.history ? config.history.database : "--",
                        recorded_cycles: config.history ? config.history.cycles.total : "--",
                        first_record: config.history ? C.fmtTime(config.history.cycles.first_processed_at) : "--",
                        last_record: config.history ? C.fmtTime(config.history.cycles.last_processed_at) : "--",
                        time_basis: config.history ? config.history.time_basis : "--"
                    }))}
                </div>
            `;

        },

        afterRender(body, config, ui, reload, paint) {

            body.querySelector("#stForm")?.addEventListener("submit", event => {

                event.preventDefault();

                const number = (id, min, max, fallback) => {
                    const value = Number(body.querySelector(id).value);
                    return Number.isFinite(value) ? Math.min(max, Math.max(min, value)) : fallback;
                };

                const defaults = C.DEFAULT_SETTINGS;

                C.saveSettings({
                    timezone: body.querySelector("#stTimezone").value,
                    moduleRefreshSeconds: number("#stRefresh", 2, 300, defaults.moduleRefreshSeconds),
                    simulatorIntervalMs: number("#stInterval", 500, 60000, defaults.simulatorIntervalMs),
                    tableRows: number("#stRows", 10, 500, defaults.tableRows),
                    defaultRange: body.querySelector("#stRange").value,
                    uavLabel: body.querySelector("#stUav").value.trim() || defaults.uavLabel
                });

                ui.saved = new Date().toISOString();
                window.MALE_UAV_APP?.updateHeader?.();
                paint();

            });

            body.querySelector("#stReset")?.addEventListener("click", () => {
                C.saveSettings({ ...C.DEFAULT_SETTINGS });
                ui.saved = new Date().toISOString();
                window.MALE_UAV_APP?.updateHeader?.();
                paint();
            });

        }

    });

})();
