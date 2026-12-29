/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   APPLICATION CONTROLLER
========================================================= */

(function () {

    "use strict";


    /* =====================================================
       GLOBAL STATE
    ====================================================== */

    window.MALE_UAV_STATE = {

        telemetry: null,

        analysis: null,

        healthHistory: [],

        connected: false,

        loading: false,

        lastUpdated: null,

        error: null

    };


    /* =====================================================
       CONFIGURATION
    ====================================================== */

    const REFRESH_INTERVAL =
        5000;


    let refreshTimer =
        null;


    /* =====================================================
       DOM HELPERS
    ====================================================== */

    function getElement(
        id
    ) {

        return document.getElementById(
            id
        );

    }


    function setText(
        id,
        value
    ) {

        const element =
            getElement(id);


        if (
            element
        ) {

            element.textContent =
                value;

        }

    }


    /* =====================================================
       CONNECTION STATUS
    ====================================================== */

    function updateConnectionStatus(
        connected
    ) {

        window.MALE_UAV_STATE.connected =
            connected;


        const statusElements =
            document.querySelectorAll(
                "[data-connection-status]"
            );


        statusElements.forEach(
            element => {

                if (
                    connected
                ) {

                    element.textContent =
                        "Connected";

                    element.classList.add(
                        "connected"
                    );

                    element.classList.remove(
                        "disconnected"
                    );

                } else {

                    element.textContent =
                        "Disconnected";

                    element.classList.add(
                        "disconnected"
                    );

                    element.classList.remove(
                        "connected"
                    );

                }

            }
        );


        const dot =
            document.querySelector(
                ".connection-dot"
            );


        if (
            dot
        ) {

            dot.classList.toggle(
                "connected",
                connected
            );

            dot.classList.toggle(
                "disconnected",
                !connected
            );

        }

    }


    /* =====================================================
       CONNECTION BANNER VISIBILITY
    ====================================================== */

    function showConnectionBanner() {

        const banner =
            document.getElementById(
                "connectionBanner"
            );

        if (
            banner
        ) {

            banner.classList.add(
                "visible"
            );

        }

    }


    function hideConnectionBanner() {

        const banner =
            document.getElementById(
                "connectionBanner"
            );

        if (
            banner
        ) {

            banner.classList.remove(
                "visible"
            );

        }

    }


    /* =====================================================
       LOADING STATE
    ====================================================== */

    function setLoading(
        loading
    ) {

        window.MALE_UAV_STATE.loading =
            loading;


        document.body.classList.toggle(
            "api-loading",
            loading
        );

    }


    /* =====================================================
       ERROR HANDLING
    ====================================================== */

    function handleError(
        error
    ) {

        console.error(
            "MALE UAV Digital Twin:",
            error
        );


        window.MALE_UAV_STATE.error =
            error?.message ||
            String(error);


        /*
         * A 404 with "no telemetry" means the
         * HTTP round-trip to FastAPI succeeded —
         * the backend is reachable, it simply has
         * no data yet. That is not a connection
         * failure, so the header status should not
         * say "Disconnected" for this case.
         */

        const reachedBackend =
            typeof error?.status ===
            "number";


        updateConnectionStatus(
            reachedBackend
        );


        showConnectionBanner();


        /*
         * A generic "Failed to fetch" almost
         * always means CORS or a file:// origin
         * blocked the request, not a bad endpoint.
         */

        const detailElement =
            document.getElementById(
                "connectionBannerDetail"
            );

        const titleElement =
            document.getElementById(
                "connectionBannerTitle"
            );

        if (
            detailElement
        ) {

            const looksLikeCors =
                window.location.protocol ===
                "file:" ||
                /failed to fetch/i.test(
                    window.MALE_UAV_STATE.error
                ) ||
                /networkerror/i.test(
                    window.MALE_UAV_STATE.error
                );

            const looksLikeNoData =
                /no telemetry/i.test(
                    window.MALE_UAV_STATE.error
                );

            if (
                looksLikeCors
            ) {

                if (titleElement) {

                    titleElement.textContent =
                        "Can't reach the backend.";

                }

                detailElement.innerHTML =
                    "Live telemetry can't load. " +
                    "This page is running from " +
                    "<code>" +
                    window.location.protocol +
                    "</code> " +
                    "which your backend's CORS " +
                    "settings likely block. Start " +
                    "a local server instead — e.g. " +
                    "<code>python -m http.server 5500" +
                    "</code> — and open it at " +
                    "<code>http://127.0.0.1:5500/" +
                    "dashboard.html</code>.";

                document.getElementById(
                    "connectionBanner"
                )?.classList.remove(
                    "info-state"
                );

            } else if (
                looksLikeNoData
            ) {

                if (titleElement) {

                    titleElement.textContent =
                        "Backend connected — no telemetry yet.";

                }

                detailElement.innerHTML =
                    "The connection to FastAPI is working. " +
                    "The backend simply has no telemetry " +
                    "stored yet — nothing has been sent to " +
                    "<code>POST /api/engine/telemetry</code> " +
                    "(or <code>/telemetry/process</code>) so far. " +
                    "Start your telemetry simulator/generator, " +
                    "or send one sample manually, then press Retry.";

                document.getElementById(
                    "connectionBanner"
                )?.classList.add(
                    "info-state"
                );

            } else {

                if (titleElement) {

                    titleElement.textContent =
                        "Backend request failed.";

                }

                detailElement.textContent =
                    window.MALE_UAV_STATE.error;

                document.getElementById(
                    "connectionBanner"
                )?.classList.remove(
                    "info-state"
                );

            }

        }


        const errorElements =
            document.querySelectorAll(
                "[data-api-error]"
            );


        errorElements.forEach(
            element => {

                element.textContent =
                    window.MALE_UAV_STATE.error;

                element.style.display =
                    "block";

            }
        );

    }


    /* =====================================================
       CLEAR ERROR
    ====================================================== */

    function clearError() {

        window.MALE_UAV_STATE.error =
            null;


        hideConnectionBanner();


        const errorElements =
            document.querySelectorAll(
                "[data-api-error]"
            );


        errorElements.forEach(
            element => {

                element.textContent =
                    "";

                element.style.display =
                    "none";

            }
        );

    }


    /* =====================================================
       NORMALIZE TELEMETRY
    ====================================================== */

    function normalizeTelemetry(
        telemetry
    ) {

        if (
            !telemetry
        ) {

            return null;

        }


        return {

            ...telemetry,

            rpm:
                Number(
                    telemetry.rpm ??
                    telemetry.RPM ??
                    0
                ),

            cht:
                Number(
                    telemetry.cht ??
                    telemetry.CHT ??
                    0
                ),

            egt:
                Number(
                    telemetry.egt ??
                    telemetry.EGT ??
                    0
                ),

            oil_pressure:
                Number(
                    telemetry.oil_pressure ??
                    telemetry.oilPressure ??
                    telemetry.OilPressure ??
                    0
                ),

            oil_temperature:
                Number(
                    telemetry.oil_temperature ??
                    telemetry.oilTemperature ??
                    telemetry.OilTemperature ??
                    0
                ),

            fuel_flow:
                Number(
                    telemetry.fuel_flow ??
                    telemetry.fuelFlow ??
                    telemetry.FuelFlow ??
                    0
                ),

            vibration:
                Number(
                    telemetry.vibration ??
                    telemetry.Vibration ??
                    0
                ),

            battery_voltage:
                Number(
                    telemetry.battery_voltage ??
                    telemetry.batteryVoltage ??
                    telemetry.BatteryVoltage ??
                    0
                )

        };

    }


    /* =====================================================
       HEALTH HISTORY
    ====================================================== */

    function updateHealthHistory(
        analysis
    ) {

        if (
            !analysis
        ) {

            return;

        }


        const health =
            analysis.health;


        if (
            !health
        ) {

            return;

        }


        const value =
            Number(
                health.health_index ??
                health.health_score ??
                health.healthScore ??
                health.overall_health ??
                health.overallHealth
            );


        if (
            !Number.isFinite(value)
        ) {

            return;

        }


        window.MALE_UAV_STATE
            .healthHistory
            .push(
                value
            );


        if (
            window.MALE_UAV_STATE
                .healthHistory
                .length > 50
        ) {

            window.MALE_UAV_STATE
                .healthHistory =
                window.MALE_UAV_STATE
                    .healthHistory
                    .slice(
                        -50
                    );

        }

    }


    /* =====================================================
       INITIAL TELEMETRY
    ====================================================== */

    async function loadInitialTelemetry() {

        setLoading(
            true
        );


        clearError();


        try {

            /*
             * First verify that FastAPI is reachable.
             */

            const connection =
                await window
                    .MALE_UAV_API
                    .testConnection();


            if (
                !connection.connected
            ) {

                throw new Error(
                    connection.error ||
                    "Unable to connect to FastAPI."
                );

            }


            updateConnectionStatus(
                true
            );


            /*
             * Load the latest real telemetry.
             */

            const response =
                await window
                    .MALE_UAV_API
                    .getLatestTelemetry();


            let telemetry =
                response;


            /*
             * Some FastAPI responses may wrap
             * telemetry inside a property.
             */

            if (
                response &&
                response.telemetry
            ) {

                telemetry =
                    response.telemetry;

            }


            if (
                response &&
                response.data
            ) {

                telemetry =
                    response.data;

            }


            telemetry =
                normalizeTelemetry(
                    telemetry
                );


            window.MALE_UAV_STATE
                .telemetry =
                telemetry;


            window.MALE_UAV_STATE
                .lastUpdated =
                new Date();


            /*
             * Keep telemetry history for
             * the dashboard.
             */

            if (
                telemetry &&
                window.MALE_UAV_DASHBOARD
            ) {

                window.MALE_UAV_DASHBOARD
                    .addTelemetryToHistory(
                        telemetry
                    );

            }


            /*
             * Run the complete Digital Twin
             * analysis using the real telemetry.
             */

            if (
                telemetry
            ) {

                await runDigitalTwinAnalysis(
                    telemetry
                );

            }


            return telemetry;

        } catch (
            error
        ) {

            handleError(
                error
            );


            /*
             * Still render the dashboard so
             * the user can see the interface.
             */

            return null;

        } finally {

            setLoading(
                false
            );

        }

    }


    /* =====================================================
       COMPLETE DIGITAL TWIN ANALYSIS
    ====================================================== */

    async function runDigitalTwinAnalysis(
        telemetry
    ) {

        if (
            !telemetry
        ) {

            return null;

        }


        try {

            /*
             * Existing health history is sent
             * to the backend pipeline.
             */

            const healthHistory =
                window
                    .MALE_UAV_STATE
                    .healthHistory;


            /*
             * First request the health result.
             */

            let healthResponse =
                null;


            try {

                healthResponse =
                    await window
                        .MALE_UAV_API
                        .analyzeHealth(
                            telemetry
                        );

            } catch (
                healthError
            ) {

                console.warn(
                    "Health endpoint:",
                    healthError
                );

            }


            /*
             * The complete /analyze endpoint
             * executes the Digital Twin pipeline.
             */

            const analysisResponse =
                await window
                    .MALE_UAV_API
                    .analyzeEngine(

                        telemetry,

                        healthHistory,

                        "normal",

                        0,

                        false

                    );


            const normalized =
                window
                    .MALE_UAV_API
                    .normalizeAnalysis(
                        analysisResponse
                    );


            /*
             * If /health succeeded but the
             * complete analysis did not include
             * health, preserve the health result.
             */

            if (
                !normalized.health &&
                healthResponse
            ) {

                normalized.health =
                    healthResponse;

            }


            window.MALE_UAV_STATE
                .analysis =
                normalized;


            updateHealthHistory(
                normalized
            );


            window.MALE_UAV_STATE
                .lastUpdated =
                new Date();


            clearError();


            updateConnectionStatus(
                true
            );


            return normalized;

        } catch (
            error
        ) {

            console.error(
                "Digital Twin analysis failed:",
                error
            );


            /*
             * Do not mark the complete application
             * as disconnected if telemetry itself
             * was successfully retrieved.
             */

            window.MALE_UAV_STATE
                .analysis =
                null;


            return null;

        }

    }


    /* =====================================================
       REFRESH TELEMETRY + ANALYSIS
    ====================================================== */

    async function refresh() {

        if (
            window.MALE_UAV_STATE.loading
        ) {

            return;

        }


        setLoading(
            true
        );


        clearError();


        try {

            /*
             * Get latest real telemetry.
             */

            const response =
                await window
                    .MALE_UAV_API
                    .getLatestTelemetry();


            let telemetry =
                response;


            if (
                response &&
                response.telemetry
            ) {

                telemetry =
                    response.telemetry;

            }


            if (
                response &&
                response.data
            ) {

                telemetry =
                    response.data;

            }


            telemetry =
                normalizeTelemetry(
                    telemetry
                );


            if (
                !telemetry
            ) {

                throw new Error(
                    "FastAPI returned no telemetry data."
                );

            }


            /*
             * Save the new telemetry.
             */

            window.MALE_UAV_STATE
                .telemetry =
                telemetry;


            window.MALE_UAV_STATE
                .lastUpdated =
                new Date();


            /*
             * Add it to dashboard history.
             */

            if (
                window.MALE_UAV_DASHBOARD
            ) {

                window.MALE_UAV_DASHBOARD
                    .addTelemetryToHistory(
                        telemetry
                    );

            }


            /*
             * Run complete Digital Twin pipeline.
             */

            await runDigitalTwinAnalysis(
                telemetry
            );


            /*
             * Update the visible dashboard.
             */

            if (
                window.MALE_UAV_DASHBOARD
            ) {

                window.MALE_UAV_DASHBOARD
                    .updateFromBackend();

            }


            /*
             * Refresh header values (engine id,
             * UAV id, last updated, system status)
             * on every polling cycle.
             */

            updateHeader();


            updateConnectionStatus(
                true
            );


            return telemetry;

        } catch (
            error
        ) {

            handleError(
                error
            );


            return null;

        } finally {

            setLoading(
                false
            );

        }

    }


    /* =====================================================
       AUTO REFRESH
    ====================================================== */

    function startAutoRefresh() {

        stopAutoRefresh();


        /*
         * FIX (stale gauge value): when the simulator is loaded it
         * is the single source of live telemetry (see
         * initializeDashboard()). Polling /telemetry/latest here
         * as well pushed an old stored value into the dashboard
         * between simulator records, so the gauge jumped to a
         * stale value and then back. The visibilitychange handler
         * calls this function unconditionally, which is how the
         * poll got started anyway.
         */

        if (
            window.MALE_UAV_SIMULATION
        ) {

            return;

        }


        refreshTimer =
            setInterval(
                () => {

                    refresh();

                },
                REFRESH_INTERVAL
            );

    }


    function stopAutoRefresh() {

        if (
            refreshTimer
        ) {

            clearInterval(
                refreshTimer
            );


            refreshTimer =
                null;

        }

    }


    /* =====================================================
       UPDATE HEADER
    ====================================================== */

    function updateHeader() {

        const telemetry =
            window
                .MALE_UAV_STATE
                .telemetry;


        if (
            !telemetry
        ) {

            return;

        }


        const engineId =
            telemetry.engine_id ??
            telemetry.engineId ??
            "ENG-AP-001";


        const missionId =
            telemetry.mission_id ??
            telemetry.missionId ??
            "MISSION-001";


        /*
         * The backend provides no UAV ID; the label comes from
         * Settings (local preference, default "UAV-001").
         */
        const uavId =
            telemetry.uav_id ??
            telemetry.uavId ??
            window.MALE_UAV_MODULE_CORE?.getSettings().uavLabel ??
            "UAV-001";


        /*
         * Last Updated shows when the backend processed the
         * latest record (processed_at, returned by /analyze).
         * The replayed dataset records all carry timestamps from
         * backend start-up, so their own timestamp is shown as a
         * tooltip only. Falls back to the record timestamp, then
         * to receipt time, if processed_at is unavailable.
         */

        const processedAt =
            window.MALE_UAV_STATE.processedAt;

        let telemetryTime =
            new Date(
                processedAt || telemetry.timestamp
            );

        if (
            !(processedAt || telemetry.timestamp) ||
            Number.isNaN(
                telemetryTime.getTime()
            )
        ) {

            telemetryTime =
                window.MALE_UAV_STATE.lastUpdated ||
                new Date();

        }

        const lastUpdatedElement =
            getElement("headerLastUpdated");

        if (
            lastUpdatedElement &&
            telemetry.timestamp
        ) {

            lastUpdatedElement.title =
                `Processed by backend: ${processedAt || "n/a"}\n` +
                `Record timestamp: ${telemetry.timestamp}`;

        }


        /*
         * dashboard.html defines these header
         * element ids explicitly.
         */

        setText(
            "headerEngineId",
            engineId
        );


        setText(
            "headerUavId",
            uavId
        );


        setText(
            "headerLastUpdated",
            telemetryTime
                .toLocaleString(
                    undefined,
                    {
                        day: "2-digit",
                        month: "short",
                        year: "numeric",
                        hour: "2-digit",
                        minute: "2-digit",
                        second: "2-digit"
                    }
                )
        );


        /*
         * Backwards compatible ids, kept in
         * case other markup references them.
         */

        setText(
            "engineId",
            engineId
        );


        setText(
            "missionId",
            missionId
        );


        setText(
            "uavId",
            uavId
        );


        setText(
            "lastUpdated",
            telemetryTime
                .toLocaleTimeString()
        );


        /*
         * Derive a system status from the
         * latest telemetry thresholds and
         * reflect it in the header badge.
         */

        const vibration =
            Number(telemetry.vibration) || 0;

        const egt =
            Number(telemetry.egt) || 0;

        const oilPressure =
            Number(telemetry.oil_pressure) || 0;


        let statusLabel = "Healthy";
        let statusClass = "healthy";

        /*
         * Prefer the backend HealthMonitor status. The frontend
         * thresholds below remain only as a fallback when no
         * backend analysis is available.
         */

        const backendStatus =
            window.MALE_UAV_STATE.analysis?.health?.health_status;

        if (
            backendStatus
        ) {

            const statusMap = {
                HEALTHY: ["Healthy", "healthy"],
                DEGRADED: ["Degraded", "warning"],
                WARNING: ["Warning", "warning"],
                CRITICAL: ["Critical", "critical"]
            };

            [statusLabel, statusClass] =
                statusMap[backendStatus] ||
                [backendStatus, "warning"];

        } else if (
            vibration >= 5 ||
            egt >= 900 ||
            oilPressure <= 20
        ) {

            statusLabel = "Critical";
            statusClass = "critical";

        } else if (
            vibration >= 3 ||
            egt >= 800 ||
            oilPressure <= 30
        ) {

            statusLabel = "Warning";
            statusClass = "warning";

        }


        const statusElement =
            document.getElementById(
                "systemStatus"
            );

        if (
            statusElement
        ) {

            statusElement.textContent =
                `● ${statusLabel}`;

            statusElement.classList.remove(
                "healthy",
                "warning",
                "critical"
            );

            statusElement.classList.add(
                statusClass
            );

        }

    }


    /* =====================================================
       NAVIGATION EVENTS
    ====================================================== */

    function initializeNavigation() {

        /*
         * The dedicated navigation.js module
         * handles sidebar navigation.
         */

        if (
            window.MALE_UAV_NAV
        ) {

            window.MALE_UAV_NAV
                .initialize();

        }

    }


    /* =====================================================
       DASHBOARD INITIALIZATION
    ====================================================== */

    async function initializeDashboard() {

        /*
         * Make sure the API client exists.
         */

        if (
            !window.MALE_UAV_API
        ) {

            console.error(
                "MALE_UAV_API is not loaded."
            );


            return;

        }


        /*
         * The live simulator posts each generated telemetry
         * sample directly to POST /api/engine/analyze.
         * Do not poll /telemetry/latest here because the
         * runtime backend keeps telemetry in memory and may
         * not have a stored record yet.
         */

        if (window.MALE_UAV_SIMULATION) {

            if (window.MALE_UAV_DASHBOARD) {
                window.MALE_UAV_DASHBOARD.render();
            }

            updateHeader();

            return;
        }

        await loadInitialTelemetry();

        if (window.MALE_UAV_DASHBOARD) {
            window.MALE_UAV_DASHBOARD.render();
        }

        updateHeader();
        startAutoRefresh();

    }


    /* =====================================================
       GLOBAL REFRESH EVENT
    ====================================================== */

    function initializeGlobalEvents() {

        /*
         * Manual retry button inside the
         * connection banner.
         */

        const retryButton =
            document.getElementById(
                "connectionBannerRetry"
            );

        if (
            retryButton
        ) {

            retryButton.addEventListener(
                "click",
                () => {

                    refresh();

                }
            );

        }


        /*
         * Any element with:
         *
         * data-refresh-dashboard
         *
         * can trigger a backend refresh.
         */

        document
            .addEventListener(
                "click",
                event => {

                    const target =
                        event.target
                            .closest(
                                "[data-refresh-dashboard]"
                            );


                    if (
                        target
                    ) {

                        event.preventDefault();

                        refresh();

                    }

                }
            );


        /*
         * Allow pressing Ctrl + R / normal browser
         * refresh without interfering.
         */

        document
            .addEventListener(
                "visibilitychange",
                () => {

                    if (
                        document.hidden
                    ) {

                        stopAutoRefresh();

                    } else {

                        startAutoRefresh();

                    }

                }
            );

    }


    /* =====================================================
       APPLICATION START
    ====================================================== */

    document.addEventListener(
        "DOMContentLoaded",
        () => {

            /*
             * Wait for the signed-in user (auth.js) so navigation
             * only offers the role's pages and every request carries
             * the session. Without auth.js the app starts directly.
             */
            const ready =
                window.MALE_UAV_AUTH
                    ? window.MALE_UAV_AUTH.ready
                    : Promise.resolve();

            ready.then(() => {

                initializeNavigation();

                initializeGlobalEvents();

                initializeDashboard();

            });

        }
    );


    /* =====================================================
       PUBLIC APPLICATION API
    ====================================================== */

    window.MALE_UAV_APP = {

        initializeDashboard,

        loadInitialTelemetry,

        runDigitalTwinAnalysis,

        refresh,

        startAutoRefresh,

        stopAutoRefresh,

        updateHeader,

        getState:
            () =>
                window.MALE_UAV_STATE

    };


})();