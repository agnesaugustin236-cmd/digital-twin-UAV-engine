/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   LIVE TELEMETRY CONTROLLER
========================================================= */

(function () {

    "use strict";


    /* =====================================================
       STATE
    ====================================================== */

    const state = {

        telemetry: null,

        history: [],

        autoRefresh: true,

        refreshInterval: 5000,

        timer: null,

        loading: false,

        error: null

    };

    const TABLE_COLUMNS = [
        { label: "Timestamp", key: "timestamp" },
        { label: "RPM", key: "rpm", decimals: 0 },
        { label: "CHT (°C)", key: "cht", decimals: 1 },
        { label: "EGT (°C)", key: "egt", decimals: 1 },
        { label: "Oil Pressure", key: "oil_pressure", decimals: 1 },
        { label: "Oil Temperature", key: "oil_temperature", decimals: 1 },
        { label: "Fuel Flow", key: "fuel_flow", decimals: 2 },
        { label: "Vibration", key: "vibration", decimals: 2 },
        { label: "Battery Voltage", key: "battery_voltage", decimals: 2 },
        { label: "Alternator Voltage", key: "alternator_voltage", decimals: 2 },
        { label: "Alternator Current", key: "alternator_current", decimals: 2 },
        { label: "Injection Timing", key: "injection_timing", decimals: 2 },
        { label: "Ambient Temperature", key: "ambient_temperature", decimals: 1 },
        { label: "Ambient Pressure", key: "ambient_pressure", decimals: 1 },
        { label: "Humidity (%)", key: "humidity", decimals: 1 },
        { label: "Altitude", key: "altitude", decimals: 1 },
        { label: "Throttle (%)", key: "throttle_position", decimals: 1 },
        { label: "Engine Load (%)", key: "engine_load", decimals: 1 },
        { label: "Mission Phase", key: "mission_phase" },
        { label: "Operating Condition", key: "operating_condition" },
        { label: "Fault Label", key: "fault_label" },
        { label: "Status", key: "status" }
    ];


    /* =====================================================
       HELPERS
    ====================================================== */

    function api() {

        return window.MALE_UAV_API;

    }


    function globalState() {

        if (!window.MALE_UAV_STATE) {

            window.MALE_UAV_STATE = {};

        }

        return window.MALE_UAV_STATE;

    }


    function number(
        value,
        fallback = 0
    ) {

        const parsed = Number(value);

        return Number.isFinite(parsed)
            ? parsed
            : fallback;

    }


    function optionalNumber(value) {

        if (
            value === undefined ||
            value === null ||
            value === ""
        ) {

            return null;

        }


        const parsed = Number(value);

        return Number.isFinite(parsed)
            ? parsed
            : null;

    }


    function fixed(
        value,
        decimals = 1
    ) {

        return number(value).toFixed(decimals);

    }


    function escapeHTML(value) {

        return String(value ?? "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");

    }


    function getValue(
        object,
        keys,
        fallback = 0
    ) {

        if (!object) {

            return fallback;

        }


        for (const key of keys) {

            if (
                object[key] !== undefined &&
                object[key] !== null
            ) {

                return object[key];

            }

        }


        return fallback;

    }


    /* =====================================================
       NORMALIZE TELEMETRY
    ====================================================== */

    function normalize(telemetry) {

        if (!telemetry) {

            return null;

        }


        return {

            ...telemetry,

            timestamp: getValue(
                telemetry,
                [
                    "timestamp",
                    "time",
                    "datetime",
                    "created_at"
                ],
                new Date().toISOString()
            ),

            engine_id: getValue(
                telemetry,
                [
                    "engine_id",
                    "engineId"
                ],
                "UAV-001"
            ),

            mission_id: getValue(
                telemetry,
                [
                    "mission_id",
                    "missionId"
                ],
                "MISSION-001"
            ),

            rpm: number(
                getValue(
                    telemetry,
                    ["rpm", "RPM"]
                )
            ),

            cht: number(
                getValue(
                    telemetry,
                    ["cht", "CHT"]
                )
            ),

            egt: number(
                getValue(
                    telemetry,
                    ["egt", "EGT"]
                )
            ),

            oil_pressure: number(
                getValue(
                    telemetry,
                    [
                        "oil_pressure",
                        "oilPressure",
                        "OilPressure"
                    ]
                )
            ),

            oil_temperature: number(
                getValue(
                    telemetry,
                    [
                        "oil_temperature",
                        "oilTemperature",
                        "OilTemperature"
                    ]
                )
            ),

            fuel_flow: number(
                getValue(
                    telemetry,
                    [
                        "fuel_flow",
                        "fuelFlow",
                        "FuelFlow"
                    ]
                )
            ),

            vibration: number(
                getValue(
                    telemetry,
                    [
                        "vibration",
                        "Vibration"
                    ]
                )
            ),

            battery_voltage: optionalNumber(
                getValue(
                    telemetry,
                    [
                        "battery_voltage",
                        "batteryVoltage",
                        "BatteryVoltage"
                    ],
                    null
                )
            ),

            alternator_voltage: optionalNumber(
                getValue(
                    telemetry,
                    [
                        "alternator_voltage",
                        "alternatorVoltage"
                    ],
                    null
                )
            ),

            alternator_current: optionalNumber(
                getValue(
                    telemetry,
                    [
                        "alternator_current",
                        "alternatorCurrent"
                    ],
                    null
                )
            ),

            injection_timing: number(
                getValue(
                    telemetry,
                    [
                        "injection_timing",
                        "injectionTiming"
                    ]
                )
            ),

            ambient_temperature: optionalNumber(
                getValue(
                    telemetry,
                    [
                        "ambient_temperature",
                        "ambientTemperature"
                    ],
                    null
                )
            ),

            ambient_pressure: optionalNumber(
                getValue(
                    telemetry,
                    ["ambient_pressure", "ambientPressure"],
                    null
                )
            ),

            humidity: optionalNumber(
                getValue(
                    telemetry,
                    ["humidity", "relative_humidity", "relativeHumidity"],
                    null
                )
            ),

            altitude: optionalNumber(
                getValue(
                    telemetry,
                    ["altitude"],
                    null
                )
            ),

            throttle_position: optionalNumber(
                getValue(
                    telemetry,
                    [
                        "throttle_position",
                        "throttlePosition"
                    ],
                    null
                )
            ),

            engine_load: optionalNumber(
                getValue(
                    telemetry,
                    ["engine_load", "engineLoad"],
                    null
                )
            ),

            mission_phase: getValue(
                telemetry,
                ["mission_phase", "missionPhase"],
                null
            ),

            operating_condition: getValue(
                telemetry,
                [
                    "operating_condition",
                    "operatingCondition"
                ],
                "normal"
            ),

            fault_label: getValue(
                telemetry,
                [
                    "fault_label",
                    "faultLabel"
                ],
                null
            )

        };

    }


    /* =====================================================
       FORMAT TIMESTAMP
    ====================================================== */

    function formatTimestamp(timestamp) {

        const date = new Date(timestamp);

        if (Number.isNaN(date.getTime())) {

            return "--";

        }


        return date.toLocaleString(
            [],
            {
                day: "2-digit",
                month: "short",
                year: "numeric",
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hour12: false
            }
        );

    }


    /* =====================================================
       TELEMETRY STATUS
    ====================================================== */

    function getStatus(telemetry) {

        if (!telemetry) {

            return "Unknown";

        }


        if (
            telemetry.vibration >= 5 ||
            telemetry.egt >= 900 ||
            telemetry.oil_pressure <= 20
        ) {

            return "Critical";

        }


        if (
            telemetry.vibration >= 3 ||
            telemetry.egt >= 800 ||
            telemetry.oil_pressure <= 30
        ) {

            return "Warning";

        }


        return "Normal";

    }


    /* =====================================================
       LOAD LATEST TELEMETRY
    ====================================================== */

    async function loadLatest() {

        if (state.loading) {

            return null;

        }


        state.loading = true;


        try {

            if (!api()) {

                throw new Error(
                    "FastAPI client is not loaded."
                );

            }


            console.log(
                "Fetching latest telemetry..."
            );


            const response =
                await api().getLatestTelemetry();


            console.log(
                "FastAPI telemetry response:",
                response
            );


            /*
             * Your FastAPI response is:
             *
             * {
             *     success: true,
             *     telemetry: {...}
             * }
             */

            let telemetry = null;


            if (response?.telemetry) {

                telemetry =
                    response.telemetry;

            } else if (response?.data) {

                telemetry =
                    response.data;

            } else {

                telemetry =
                    response;

            }


            telemetry =
                normalize(telemetry);


            if (!telemetry) {

                throw new Error(
                    "No telemetry data returned by FastAPI."
                );

            }


            state.telemetry =
                telemetry;


            state.error = null;


            /*
             * Add newest telemetry to history.
             */

            state.history.unshift(
                telemetry
            );


            /*
             * Keep only latest 50 records.
             */

            if (state.history.length > 50) {

                state.history =
                    state.history.slice(0, 50);

            }


            /*
             * Synchronize global application state.
             */

            const appState =
                globalState();


            appState.telemetry =
                telemetry;


            appState.lastUpdated =
                new Date();


            /*
             * Send telemetry to dashboard.
             */

            if (
                window.MALE_UAV_DASHBOARD
            ) {

                if (
                    typeof window
                        .MALE_UAV_DASHBOARD
                        .addTelemetryToHistory ===
                    "function"
                ) {

                    window
                        .MALE_UAV_DASHBOARD
                        .addTelemetryToHistory(
                            telemetry
                        );

                }


                /*
                 * Update dashboard immediately.
                 */

                if (
                    typeof window
                        .MALE_UAV_DASHBOARD
                        .updateFromBackend ===
                    "function"
                ) {

                    window
                        .MALE_UAV_DASHBOARD
                        .updateFromBackend(
                            telemetry
                        );

                }

            }


            updateUI();

            hideError();


            console.log(
                "Telemetry updated:",
                telemetry
            );


            return telemetry;

        } catch (error) {

            console.error(
                "Telemetry error:",
                error
            );


            state.error =
                error.message;


            showError(
                error.message
            );


            return null;

        } finally {

            state.loading = false;

        }

    }


    /* =====================================================
       LOAD ENGINE TELEMETRY
    ====================================================== */

    async function loadEngineTelemetry(
        engineId
    ) {

        try {

            const response =
                await api()
                    .getEngineTelemetry(
                        engineId
                    );


            const data =
                Array.isArray(response)
                    ? response
                    : (
                        response?.telemetry ||
                        response?.data ||
                        []
                    );


            state.history =
                data.map(normalize);


            if (state.history.length) {

                state.telemetry =
                    state.history[0];

            }


            updateUI();


            return state.history;

        } catch (error) {

            console.error(
                "Engine telemetry error:",
                error
            );


            showError(
                error.message
            );


            return [];

        }

    }


    /* =====================================================
       LOAD MISSION TELEMETRY
    ====================================================== */

    async function loadMissionTelemetry(
        missionId
    ) {

        try {

            const response =
                await api()
                    .getMissionTelemetry(
                        missionId
                    );


            const data =
                Array.isArray(response)
                    ? response
                    : (
                        response?.telemetry ||
                        response?.data ||
                        []
                    );


            state.history =
                data.map(normalize);


            if (state.history.length) {

                state.telemetry =
                    state.history[0];

            }


            updateUI();


            return state.history;

        } catch (error) {

            console.error(
                "Mission telemetry error:",
                error
            );


            showError(
                error.message
            );


            return [];

        }

    }


    /* =====================================================
       UPDATE UI
    ====================================================== */

    function updateUI() {

        const telemetry =
            state.telemetry ||
            normalize(
                globalState().telemetry
            );


        if (!telemetry) {

            return;

        }


        updateValue(
            "telemetry-rpm",
            fixed(
                telemetry.rpm,
                0
            )
        );


        updateValue(
            "telemetry-cht",
            fixed(
                telemetry.cht,
                1
            )
        );


        updateValue(
            "telemetry-egt",
            fixed(
                telemetry.egt,
                1
            )
        );


        updateValue(
            "telemetry-oil-pressure",
            fixed(
                telemetry.oil_pressure,
                1
            )
        );


        updateValue(
            "telemetry-oil-temperature",
            fixed(
                telemetry.oil_temperature,
                1
            )
        );


        updateValue(
            "telemetry-fuel-flow",
            fixed(
                telemetry.fuel_flow,
                2
            )
        );


        updateValue(
            "telemetry-vibration",
            fixed(
                telemetry.vibration,
                2
            )
        );


        updateValue(
            "telemetry-battery",
            fixed(
                telemetry.battery_voltage,
                2
            )
        );


        updateValue(
            "telemetry-engine-id",
            telemetry.engine_id
        );


        updateValue(
            "telemetry-mission-id",
            telemetry.mission_id
        );


        updateValue(
            "telemetry-timestamp",
            formatTimestamp(
                telemetry.timestamp
            )
        );


        updateValue(
            "telemetry-status",
            getStatus(telemetry)
        );


        updateStatusClass(
            getStatus(telemetry)
        );


        updateTable();

        updateLastUpdated();

    }


    /* =====================================================
       UPDATE VALUE
    ====================================================== */

    function updateValue(
        id,
        value
    ) {

        const element =
            document.getElementById(id);


        if (element) {

            element.textContent =
                value;

        }

    }


    /* =====================================================
       UPDATE STATUS CLASS
    ====================================================== */

    function updateStatusClass(status) {

        const elements =
            document.querySelectorAll(
                "[data-telemetry-status]"
            );


        elements.forEach(element => {

            element.classList.remove(
                "normal",
                "warning",
                "critical",
                "unknown"
            );


            element.classList.add(
                String(status).toLowerCase()
            );

        });

    }


    /* =====================================================
       UPDATE LAST UPDATED
    ====================================================== */

    function updateLastUpdated() {

        const timestamp =
            state.telemetry?.timestamp ||
            globalState().lastUpdated;


        if (!timestamp) {

            return;

        }


        updateValue(
            "telemetry-last-updated",
            formatTimestamp(timestamp)
        );

    }


    /* =====================================================
       UPDATE TELEMETRY TABLE
    ====================================================== */

    function updateTable() {

        const body =
            document.getElementById(
                "telemetryTableBody"
            );


        if (!body) {

            return;

        }


        const rows =
            state.history.length
                ? state.history
                : (
                    state.telemetry
                        ? [state.telemetry]
                        : []
                );


        if (!rows.length) {

            body.innerHTML = `

                <tr>

                    <td
                        colspan="10"
                        class="empty-state"
                    >
                        Waiting for telemetry data...
                    </td>

                </tr>

            `;

            return;

        }


        body.innerHTML =
            rows
                .slice(0, 10)
                .map(telemetry => {

                    const t =
                        normalize(telemetry);


                    const status =
                        getStatus(t);


                    return `

                        <tr>

                            <td>
                                ${escapeHTML(
                                    formatTimestamp(
                                        t.timestamp
                                    )
                                )}
                            </td>

                            <td>
                                ${fixed(
                                    t.rpm,
                                    0
                                )}
                            </td>

                            <td>
                                ${fixed(
                                    t.cht,
                                    1
                                )}
                            </td>

                            <td>
                                ${fixed(
                                    t.egt,
                                    1
                                )}
                            </td>

                            <td>
                                ${fixed(
                                    t.oil_pressure,
                                    1
                                )}
                            </td>

                            <td>
                                ${fixed(
                                    t.oil_temperature,
                                    1
                                )}
                            </td>

                            <td>
                                ${fixed(
                                    t.fuel_flow,
                                    2
                                )}
                            </td>

                            <td>
                                ${fixed(
                                    t.vibration,
                                    2
                                )}
                            </td>

                            <td>
                                ${fixed(
                                    t.battery_voltage,
                                    2
                                )}
                            </td>

                            <td>

                                <span
                                    class="
                                        table-status
                                        ${String(
                                            status
                                        ).toLowerCase()}
                                    "
                                >
                                    ${escapeHTML(
                                        status
                                    )}
                                </span>

                            </td>

                        </tr>

                    `;

                })
                .join("");

    }


    /* =====================================================
       SHOW ERROR
    ====================================================== */

    function showError(message) {

        const elements =
            document.querySelectorAll(
                "[data-telemetry-error]"
            );


        elements.forEach(element => {

            element.textContent =
                message;


            element.style.display =
                "block";

        });

    }


    /* =====================================================
       HIDE ERROR
    ====================================================== */

    function hideError() {

        const elements =
            document.querySelectorAll(
                "[data-telemetry-error]"
            );


        elements.forEach(element => {

            element.textContent =
                "";


            element.style.display =
                "none";

        });

    }


    /* =====================================================
       AUTO REFRESH
    ====================================================== */

    function startAutoRefresh() {

        stopAutoRefresh();


        state.autoRefresh = true;


        /*
         * First request immediately.
         */

        loadLatest();


        /*
         * Then every 5 seconds.
         */

        state.timer =
            setInterval(
                () => {

                    loadLatest();

                },
                state.refreshInterval
            );


        updateAutoRefreshButton();

    }


    function stopAutoRefresh() {

        if (state.timer) {

            clearInterval(
                state.timer
            );


            state.timer = null;

        }


        state.autoRefresh = false;


        updateAutoRefreshButton();

    }


    function toggleAutoRefresh() {

        if (state.autoRefresh) {

            stopAutoRefresh();

        } else {

            startAutoRefresh();

        }


        updateAutoRefreshButton();

    }


    function updateAutoRefreshButton() {

        const buttons =
            document.querySelectorAll(
                "[data-telemetry-auto-refresh]"
            );


        buttons.forEach(button => {

            button.classList.toggle(
                "active",
                state.autoRefresh
            );


            const label =
                button.querySelector(
                    "[data-refresh-label]"
                );


            if (label) {

                label.textContent =
                    state.autoRefresh
                        ? "Auto Refresh: ON"
                        : "Auto Refresh: OFF";

            } else {

                button.textContent =
                    state.autoRefresh
                        ? "Auto Refresh: ON"
                        : "Auto Refresh: OFF";

            }

        });

    }


    /* =====================================================
       TELEMETRY PAGE
    ====================================================== */

    function renderPage() {

        const container =
            document.getElementById(
                "pageContainer"
            );


        if (!container) {

            return;

        }


        const telemetry =
            state.telemetry ||
            normalize(
                globalState().telemetry
            );


        container.innerHTML = `

            <section
                class="module-page telemetry-page"
            >

                <div
                    class="module-header"
                >

                    <div
                        class="module-header-icon"
                    >
                        〽
                    </div>

                    <div>

                        <h2>
                            Live Telemetry
                        </h2>

                        <p>
                            Real-time telemetry received
                            from the MALE UAV engine Digital Twin.
                        </p>

                    </div>

                </div>


                <div
                    class="telemetry-controls"
                >

                    <button
                        type="button"
                        class="primary-button"
                        id="telemetryRefreshButton"
                    >
                        ↻ Refresh
                    </button>


                    <button
                        type="button"
                        class="secondary-button"
                        data-telemetry-auto-refresh
                    >

                        <span
                            data-refresh-label
                        >
                            Auto Refresh: ${
                                state.autoRefresh
                                    ? "ON"
                                    : "OFF"
                            }
                        </span>

                    </button>

                </div>


                <div
                    class="telemetry-live-status"
                >

                    <span
                        class="live-dot"
                    ></span>

                    <span>
                        FastAPI Live Data
                    </span>

                    <span
                        id="telemetry-status"
                    >
                        ${
                            telemetry
                                ? getStatus(telemetry)
                                : "Waiting"
                        }
                    </span>

                </div>


                <div
                    class="telemetry-card-grid"
                >

                    ${telemetryCard(
                        "RPM",
                        telemetry?.rpm ?? 0,
                        "RPM",
                        "telemetry-rpm"
                    )}

                    ${telemetryCard(
                        "Cylinder Head Temperature",
                        telemetry?.cht ?? 0,
                        "°C",
                        "telemetry-cht"
                    )}

                    ${telemetryCard(
                        "Exhaust Gas Temperature",
                        telemetry?.egt ?? 0,
                        "°C",
                        "telemetry-egt"
                    )}

                    ${telemetryCard(
                        "Oil Pressure",
                        telemetry?.oil_pressure ?? 0,
                        "psi",
                        "telemetry-oil-pressure"
                    )}

                    ${telemetryCard(
                        "Oil Temperature",
                        telemetry?.oil_temperature ?? 0,
                        "°C",
                        "telemetry-oil-temperature"
                    )}

                    ${telemetryCard(
                        "Fuel Flow",
                        telemetry?.fuel_flow ?? 0,
                        "L/h",
                        "telemetry-fuel-flow"
                    )}

                    ${telemetryCard(
                        "Vibration",
                        telemetry?.vibration ?? 0,
                        "mm/s",
                        "telemetry-vibration"
                    )}

                    ${telemetryCard(
                        "Battery Voltage",
                        telemetry?.battery_voltage ?? 0,
                        "V",
                        "telemetry-battery"
                    )}

                </div>


                <div
                    class="data-card"
                >

                    <div
                        class="data-card-header"
                    >

                        <div>

                            <strong>
                                Telemetry Information
                            </strong>

                            <div
                                class="telemetry-meta"
                            >

                                Engine:

                                <span
                                    id="telemetry-engine-id"
                                >
                                    ${
                                        telemetry?.engine_id ||
                                        "--"
                                    }
                                </span>

                                &nbsp; | &nbsp;

                                Mission:

                                <span
                                    id="telemetry-mission-id"
                                >
                                    ${
                                        telemetry?.mission_id ||
                                        "--"
                                    }
                                </span>

                            </div>

                        </div>


                        <div
                            class="telemetry-meta"
                        >

                            Last Updated:

                            <span
                                id="telemetry-last-updated"
                            >
                                ${
                                    telemetry
                                        ? formatTimestamp(
                                            telemetry.timestamp
                                        )
                                        : "--"
                                }
                            </span>

                        </div>

                    </div>


                    <div
                        class="data-card-content"
                    >

                        <div
                            class="telemetry-table-wrapper"
                        >

                            <table
                                class="telemetry-table"
                            >

                                <thead>

                                    <tr>

                                        ${TABLE_COLUMNS.map(column => `
                                            <th>${escapeHTML(column.label)}</th>
                                        `).join("")}

                                    </tr>

                                </thead>


                                <tbody
                                    id="telemetryTableBody"
                                >

                                    ${renderTableRows(
                                        state.history,
                                        telemetry
                                    )}

                                </tbody>

                            </table>

                        </div>

                    </div>

                </div>


                <div
                    data-telemetry-error
                    class="api-error"
                    style="display:none"
                ></div>


                <div
                    class="module-action-row"
                >

                    <button
                        type="button"
                        class="primary-button"
                        id="telemetryBackButton"
                    >
                        ← Dashboard
                    </button>

                </div>

            </section>

        `;


        bindPageEvents();

        updateAutoRefreshButton();

        updateUI();

    }


    /* =====================================================
       TELEMETRY CARD
    ====================================================== */

    function telemetryCard(
        title,
        value,
        unit,
        id
    ) {

        return `

            <div
                class="telemetry-value-card"
            >

                <span
                    class="telemetry-card-title"
                >
                    ${escapeHTML(title)}
                </span>


                <div
                    class="telemetry-card-value"
                >

                    <strong
                        id="${escapeHTML(id)}"
                    >
                        ${value === null || value === undefined ? "--" : fixed(value, 1)}
                    </strong>

                    <span>
                        ${escapeHTML(unit)}
                    </span>

                </div>

            </div>

        `;

    }


    /* =====================================================
       RENDER TABLE ROWS
    ====================================================== */

    function renderTableRows(
        history,
        current
    ) {

        const rows =
            history?.length
                ? history
                : current
                    ? [current]
                    : [];


        if (!rows.length) {

            return `

                <tr>

                    <td colspan="${TABLE_COLUMNS.length}">
                        Waiting for telemetry data...
                    </td>

                </tr>

            `;

        }


        return rows
            .slice(0, 10)
            .map(telemetry => {

                const t =
                    normalize(telemetry);


                const status =
                    getStatus(t);


                return `
                    <tr>
                        ${TABLE_COLUMNS.map(column => {
                            if (column.key === "status") {
                                return `
                                    <td>
                                        <span class="table-status ${String(status).toLowerCase()}">
                                            ${escapeHTML(status)}
                                        </span>
                                    </td>
                                `;
                            }

                            const value = t[column.key];
                            const formatted = value === null || value === undefined || value === ""
                                ? "--"
                                : column.key === "timestamp"
                                    ? formatTimestamp(value)
                                    : column.decimals !== undefined && Number.isFinite(Number(value))
                                        ? fixed(value, column.decimals)
                                        : String(value);

                            return `<td>${escapeHTML(formatted)}</td>`;
                        }).join("")}
                    </tr>
                `;

            })
            .join("");

    }


    /* =====================================================
       PAGE EVENTS
    ====================================================== */

    function bindPageEvents() {

        document
            .getElementById(
                "telemetryRefreshButton"
            )
            ?.addEventListener(
                "click",
                async () => {

                    await loadLatest();

                    renderPage();

                }
            );


        document
            .querySelector(
                "[data-telemetry-auto-refresh]"
            )
            ?.addEventListener(
                "click",
                () => {

                    toggleAutoRefresh();

                }
            );


        document
            .getElementById(
                "telemetryBackButton"
            )
            ?.addEventListener(
                "click",
                () => {

                    window
                        .MALE_UAV_NAV
                        ?.navigateTo(
                            "dashboard"
                        );

                }
            );

    }


    /* =====================================================
       NAVIGATION EVENT
    ====================================================== */

    document.addEventListener(
        "maleUavNavigation",
        event => {

            const page =
                event.detail?.page;


            if (page === "telemetry") {

                renderPage();


                if (!state.telemetry) {

                    loadLatest();

                }

            }

        }
    );


    /* =====================================================
       WINDOW RESIZE
    ====================================================== */

    window.addEventListener(
        "resize",
        () => {

            if (
                window
                    .MALE_UAV_NAV
                    ?.getCurrentPage() ===
                "telemetry"
            ) {

                renderPage();

            }

        }
    );


    /* =====================================================
       INITIALIZE
    ====================================================== */

    function initialize() {

        const existing =
            globalState().telemetry;


        if (existing) {

            state.telemetry =
                normalize(existing);


            state.history.unshift(
                state.telemetry
            );

        }


        startAutoRefresh();

    }


    /* =====================================================
       PUBLIC API
    ====================================================== */

    window.MALE_UAV_TELEMETRY = {

        initialize,

        loadLatest,

        loadEngineTelemetry,

        loadMissionTelemetry,

        startAutoRefresh,

        stopAutoRefresh,

        toggleAutoRefresh,

        renderPage,

        getState:
            () => ({
                ...state
            }),

        getLatest:
            () => state.telemetry

    };


})();