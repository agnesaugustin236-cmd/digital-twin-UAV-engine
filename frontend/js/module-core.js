/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   MODULE CORE - shared helpers for sidebar module pages

   - One timestamp formatter for the whole UI (backend sends
     ISO-8601 UTC; shown in browser local time or UTC per
     Settings, always with the time-zone name).
   - Durations always come from the backend.
   - No value is generated here: every module renders data
     returned by the FastAPI backend, or an explicit
     "no data" state.
========================================================= */

(function () {

    "use strict";


    /* =====================================================
       SETTINGS (local browser preferences)
    ====================================================== */

    const SETTINGS_KEY = "maleUav.settings";

    const DEFAULT_SETTINGS = {
        timezone: "local",
        moduleRefreshSeconds: 5,
        simulatorIntervalMs: 2000,
        tableRows: 50,
        defaultRange: "15m",
        uavLabel: "UAV-001"
    };


    function getSettings() {

        try {

            const stored =
                JSON.parse(
                    localStorage.getItem(SETTINGS_KEY) || "{}"
                );

            return { ...DEFAULT_SETTINGS, ...stored };

        } catch (error) {

            return { ...DEFAULT_SETTINGS };

        }

    }


    function saveSettings(values) {

        const merged = { ...getSettings(), ...values };

        localStorage.setItem(
            SETTINGS_KEY,
            JSON.stringify(merged)
        );

        document.dispatchEvent(
            new CustomEvent("maleUavSettingsChanged", { detail: merged })
        );

        return merged;

    }


    /* =====================================================
       FORMATTING
    ====================================================== */

    function esc(value) {

        if (value === null || value === undefined) {
            return "";
        }

        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");

    }


    function timeZoneOption() {

        return getSettings().timezone === "utc"
            ? "UTC"
            : undefined;

    }


    function parseTime(value) {

        if (!value) {
            return null;
        }

        const date = new Date(value);

        return Number.isNaN(date.getTime()) ? null : date;

    }


    function fmtTime(value, fallback = "--") {

        const date = parseTime(value);

        if (!date) {
            return fallback;
        }

        return date.toLocaleString(undefined, {
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
            hour12: false,
            timeZone: timeZoneOption(),
            timeZoneName: "short"
        });

    }


    function fmtClock(value) {

        const date = parseTime(value);

        if (!date) {
            return "";
        }

        return date.toLocaleTimeString(undefined, {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
            hour12: false,
            timeZone: timeZoneOption()
        });

    }


    function fmtDuration(seconds) {

        if (seconds === null || seconds === undefined || !Number.isFinite(Number(seconds))) {
            return "--";
        }

        let s = Math.max(0, Math.round(Number(seconds)));

        const d = Math.floor(s / 86400); s -= d * 86400;
        const h = Math.floor(s / 3600); s -= h * 3600;
        const m = Math.floor(s / 60); s -= m * 60;

        if (d) return `${d} d ${h} h`;
        if (h) return `${h} h ${String(m).padStart(2, "0")} m`;
        if (m) return `${m} m ${String(s).padStart(2, "0")} s`;

        return `${s} s`;

    }


    function fmtNum(value, digits = 1, fallback = "--") {

        if (value === null || value === undefined || value === "") {
            return fallback;
        }

        const number = Number(value);

        return Number.isFinite(number)
            ? number.toFixed(digits)
            : fallback;

    }


    function fmtLabel(value, fallback = "--") {

        if (value === null || value === undefined || value === "") {
            return fallback;
        }

        return String(value).replace(/_/g, " ");

    }


    /* =====================================================
       BADGES
    ====================================================== */

    function severityBadge(severity) {

        const value = severity ? String(severity).toUpperCase() : "UNRATED";

        return `<span class="mod-badge sev-${esc(value)}">${esc(value)}</span>`;

    }


    function statusBadge(status) {

        const value = status ? String(status).toUpperCase() : "--";

        return `<span class="mod-badge st-${esc(value)}">${esc(fmtLabel(value))}</span>`;

    }


    /* =====================================================
       API
    ====================================================== */

    function query(params) {

        const search = new URLSearchParams();

        Object.entries(params || {}).forEach(([key, value]) => {

            if (value !== null && value !== undefined && value !== "") {
                search.set(key, value);
            }

        });

        const text = search.toString();

        return text ? `?${text}` : "";

    }


    async function get(path, params) {

        return window.MALE_UAV_API.request(
            `${path}${query(params)}`
        );

    }


    async function post(path, body) {

        return window.MALE_UAV_API.request(path, {
            method: "POST",
            body: JSON.stringify(body || {})
        });

    }


    async function send(method, path, body) {

        return window.MALE_UAV_API.request(path, {
            method,
            body: JSON.stringify(body || {})
        });

    }


    function csvUrl(params) {

        const url = `${window.MALE_UAV_API.API_BASE_URL}/reports/export.csv${query(params)}`;

        /* Scoped roles: add the assigned engine (see auth.js). */
        return window.MALE_UAV_AUTH ? window.MALE_UAV_AUTH.scopeUrl(url) : url;

    }


    let configCache = null;

    async function getConfig() {

        if (!configCache) {
            configCache = await get("/config");
        }

        return configCache;

    }


    /* =====================================================
       TIME RANGES
    ====================================================== */

    const RANGES = [
        ["5m", "5 min", 5 * 60],
        ["15m", "15 min", 15 * 60],
        ["1h", "1 hour", 3600],
        ["6h", "6 hours", 6 * 3600],
        ["24h", "24 hours", 24 * 3600],
        ["all", "All recorded", null]
    ];


    function rangeStart(range) {

        const entry = RANGES.find(item => item[0] === range);

        if (!entry || entry[2] === null) {
            return null;
        }

        return new Date(Date.now() - entry[2] * 1000).toISOString();

    }


    function rangeSelect(id, current) {

        return `
            <label class="mod-field">
                <span>Time range</span>
                <select id="${esc(id)}" class="trend-selector">
                    ${RANGES.map(([value, label]) => `
                        <option value="${value}" ${value === current ? "selected" : ""}>
                            ${label}
                        </option>
                    `).join("")}
                </select>
            </label>
        `;

    }


    /* =====================================================
       LAYOUT HELPERS
    ====================================================== */

    function kpi(label, value, sub = "", tone = "") {

        return `
            <div class="mod-kpi ${esc(tone)}">
                <span class="mod-kpi-label">${esc(label)}</span>
                <strong class="mod-kpi-value">${value}</strong>
                <span class="mod-kpi-sub">${sub}</span>
            </div>
        `;

    }


    function section(title, body, actions = "", note = "") {

        return `
            <section class="mod-section">
                <div class="mod-section-header">
                    <strong>${esc(title)}</strong>
                    <div class="mod-section-actions">${actions}</div>
                </div>
                ${note ? `<p class="mod-note">${note}</p>` : ""}
                <div class="mod-section-body">${body}</div>
            </section>
        `;

    }


    function table(columns, rows, emptyText = "No records.") {

        if (!rows || !rows.length) {

            return `<div class="mod-empty">${esc(emptyText)}</div>`;

        }

        return `
            <div class="mod-table-wrap">
                <table class="mod-table">
                    <thead>
                        <tr>${columns.map(c => `<th>${esc(c.label)}</th>`).join("")}</tr>
                    </thead>
                    <tbody>
                        ${rows.map(row => `
                            <tr>
                                ${columns.map(c => `<td>${c.render(row)}</td>`).join("")}
                            </tr>
                        `).join("")}
                    </tbody>
                </table>
            </div>
        `;

    }


    function chartBox(id, height = 220) {

        return `
            <div class="mod-chart" style="height:${height}px">
                <canvas id="${esc(id)}"></canvas>
            </div>
        `;

    }


    function bars(entries, max = 100) {

        if (!entries || !entries.length) {
            return `<div class="mod-empty">No data.</div>`;
        }

        return `
            <div class="mod-bars">
                ${entries.map(([label, value]) => {
                    const number = Number(value);
                    const width = Number.isFinite(number)
                        ? Math.max(0, Math.min(100, (number / max) * 100))
                        : 0;
                    const tone = number >= 90 ? "ok" : number >= 75 ? "watch" : number >= 50 ? "warn" : "bad";
                    return `
                        <div class="mod-bar-row">
                            <span>${esc(fmtLabel(label))}</span>
                            <div class="mod-bar-track">
                                <div class="mod-bar-fill ${tone}" style="width:${width}%"></div>
                            </div>
                            <strong>${fmtNum(value, 1)}</strong>
                        </div>
                    `;
                }).join("")}
            </div>
        `;

    }


    /* =====================================================
       EVENT TABLE (shared lifecycle view)
    ====================================================== */

    function endCell(event) {

        if (event.end_time) {
            return esc(fmtTime(event.end_time));
        }

        if (event.is_active) {
            return `<span class="mod-ongoing">ONGOING</span>`;
        }

        if (event.status === "COMPLETED") {
            return `<span class="muted-text">Recovery not observed</span>`;
        }

        return "--";

    }


    function durationCell(event) {

        const text = fmtDuration(event.duration_seconds);

        return event.end_time
            ? esc(text)
            : `${esc(text)} <span class="muted-text">(to last obs.)</span>`;

    }


    function eventTable(events, options = {}) {

        const columns = [
            {
                label: options.typeLabel || "Type",
                render: e => esc(fmtLabel(options.typeOf ? options.typeOf(e) : e.type))
            }
        ];

        if (options.showCategory) {
            columns.push({ label: "Category", render: e => esc(fmtLabel(e.category)) });
        }

        if (options.extraColumns) {
            columns.push(...options.extraColumns);
        }

        columns.push(
            { label: "Severity (peak)", render: e => severityBadge(e.peak_severity) },
            { label: options.startLabel || "First observed", render: e => esc(fmtTime(e.start_time)) },
            { label: "Last observed", render: e => esc(fmtTime(e.last_observed_time)) },
            { label: options.endLabel || "End / recovery", render: endCell },
            { label: "Duration", render: durationCell },
            { label: "Obs.", render: e => esc(e.observation_count) },
            { label: "Status", render: e => statusBadge(e.status) }
        );

        if (options.actions) {
            columns.push({ label: "Actions", render: options.actions });
        }

        return table(
            columns,
            events,
            options.emptyText || "No events recorded yet."
        );

    }


    function actionButton(eventId, action, label) {

        return `
            <button
                type="button"
                class="mod-action-button"
                data-event-action="${esc(action)}"
                data-event-id="${esc(eventId)}"
            >${esc(label)}</button>
        `;

    }


    /*
     * Delegated click handler for event action buttons inside a
     * module body. Records the operator's action with the backend
     * (real time of the action) and reloads the module.
     */
    function bindEventActions(body, reload) {

        body.querySelectorAll("[data-event-action]").forEach(button => {

            button.addEventListener("click", async event => {

                event.stopPropagation();

                const action = button.dataset.eventAction;
                let note = null;

                if (action === "complete" || action === "resolve" || action === "false_positive") {
                    note = window.prompt("Optional note for this action:", "") || null;
                }

                button.disabled = true;

                try {

                    await post(
                        `/events/${encodeURIComponent(button.dataset.eventId)}/action`,
                        { action, note }
                    );

                    await reload(true);

                } catch (error) {

                    button.disabled = false;
                    window.alert(`Action failed: ${error.message}`);

                }

            });

        });

    }


    /* =====================================================
       TIME-SERIES HELPER
    ====================================================== */

    function series(rows, field, label, color) {

        return {
            label,
            color,
            points: (rows || []).map(row => ({
                t: new Date(row.processed_at).getTime(),
                v: row[field] === null || row[field] === undefined
                    ? null
                    : Number(row[field])
            }))
        };

    }


    function drawSeries(canvasId, list, options = {}) {

        if (!window.MALE_UAV_CHARTS || !window.MALE_UAV_CHARTS.drawTimeSeries) {
            return;
        }

        window.MALE_UAV_CHARTS.drawTimeSeries(canvasId, list, {
            formatTime: fmtClock,
            ...options
        });

    }


    /* =====================================================
       MODULE REGISTRY + LIFECYCLE
    ====================================================== */

    window.MALE_UAV_MODULES =
        window.MALE_UAV_MODULES || {};


    /*
     * createModule({ name, load(ui, force), view(data, ui),
     *                afterRender(body, data, ui, reload), ui })
     *
     * - mount(body): first render, loads data.
     * - update(body): called on every live telemetry update;
     *   reloads at most every Settings.moduleRefreshSeconds and
     *   never while the user is typing in a control.
     */
    function createModule(definition) {

        const module = {

            ui: { ...(definition.ui || {}) },

            data: null,

            lastLoad: 0,

            loading: false,

            body: null,

            async reload(force = false) {

                if (!module.body || module.loading) {
                    return;
                }

                module.loading = true;

                try {

                    module.data = await definition.load(module.ui, force);
                    module.error = null;

                } catch (error) {

                    module.error = error;
                    console.error(`[MALE UAV] ${definition.name} module:`, error);

                } finally {

                    module.loading = false;
                    module.lastLoad = Date.now();

                }

                module.paint();

            },

            paint() {

                const body = module.body;

                if (!body || !body.isConnected) {
                    return;
                }

                if (module.error && !module.data) {

                    body.innerHTML = `
                        <div class="mod-empty mod-error">
                            Could not load ${esc(definition.name)} data from the backend:
                            ${esc(module.error.message)}
                        </div>
                    `;

                    return;

                }

                if (!module.data) {

                    body.innerHTML = `<div class="mod-empty">Loading ${esc(definition.name)} data…</div>`;
                    return;

                }

                body.innerHTML = definition.view(module.data, module.ui);

                if (definition.afterRender) {
                    definition.afterRender(body, module.data, module.ui, module.reload, module.paint);
                }

            },

            mount(body) {

                module.body = body;
                module.paint();
                module.reload(true);

            },

            update(body) {

                module.body = body;

                const active = document.activeElement;

                if (active && body.contains(active) &&
                    /^(INPUT|SELECT|TEXTAREA)$/.test(active.tagName)) {
                    return;
                }

                const interval =
                    Math.max(2, Number(getSettings().moduleRefreshSeconds) || 5) * 1000;

                if (Date.now() - module.lastLoad >= interval) {
                    module.reload(false);
                }

            }

        };

        window.MALE_UAV_MODULES[definition.name] = module;

        return module;

    }


    /* =====================================================
       PUBLIC
    ====================================================== */

    window.MALE_UAV_MODULE_CORE = {
        DEFAULT_SETTINGS,
        getSettings,
        saveSettings,
        esc,
        parseTime,
        fmtTime,
        fmtClock,
        fmtDuration,
        fmtNum,
        fmtLabel,
        severityBadge,
        statusBadge,
        get,
        post,
        send,
        query,
        csvUrl,
        getConfig,
        RANGES,
        rangeStart,
        rangeSelect,
        kpi,
        section,
        table,
        chartBox,
        bars,
        eventTable,
        endCell,
        actionButton,
        bindEventActions,
        series,
        drawSeries,
        createModule,
        state: () => window.MALE_UAV_STATE || {}
    };

})();
