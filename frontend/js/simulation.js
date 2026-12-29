
/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   REAL TRAINING DATA -> FASTAPI /api/engine/analyze

   IMPORTANT:
   - NO Math.random()
   - NO fabricated telemetry
   - NO frontend-generated sensor values
   - Data comes from the FastAPI runtime training dataset
========================================================= */

(function () {

    "use strict";

    /* =====================================================
       CONFIGURATION
    ====================================================== */

    const API_BASE_URL =
        "http://127.0.0.1:8000/api/engine";

    /*
     * Live update interval: Settings → "Live telemetry interval"
     * (localStorage), default 2000 ms.
     */
    const INTERVAL = (() => {
        try {
            const settings = JSON.parse(
                localStorage.getItem("maleUav.settings") || "{}"
            );
            const value = Number(settings.simulatorIntervalMs);
            return Number.isFinite(value) && value >= 500 ? value : 2000;
        } catch (error) {
            return 2000;
        }
    })();

    let timer = null;
    let running = false;
    let trainingRecords = [];
    let currentIndex = 0;

    /* =====================================================
       APPLICATION STATE
    ====================================================== */

    function getState() {

        window.MALE_UAV_STATE =
            window.MALE_UAV_STATE || {};

        return window.MALE_UAV_STATE;

    }

    /* =====================================================
       GET HEALTH HISTORY
    ====================================================== */

    
function getHistory() {
    const state = getState();

    if (!Array.isArray(state.telemetryHistory)) {
        state.telemetryHistory = [];
    }

    return state.telemetryHistory.slice(-50);
}


    /* =====================================================
       NORMALIZE ANALYSIS RESPONSE
    ====================================================== */

    function normalizeAnalysis(response) {

        if (!response || typeof response !== "object") {

            return {
                telemetry: null,
                digital_twin_state: null,
                health: null,
                anomaly: null,
                fault_prediction: null,
                degradation: null,
                rul: null,
                explanation: null,
                maintenance: null,
                pipeline_errors: []
            };

        }

        return {

            telemetry:
                response.telemetry || null,

            digital_twin_state:
                response.digital_twin_state || null,

            health:
                response.health || null,

            anomaly:
                response.anomaly || null,

            fault_prediction:
                response.fault_prediction || null,

            degradation:
                response.degradation || null,

            rul:
                response.rul || null,

            explanation:
                response.explanation || null,

            maintenance:
                response.maintenance || null,

            pipeline_errors:
                response.pipeline_errors || []

        };

    }

    /* =====================================================
       UPDATE HEALTH HISTORY
    ====================================================== */

    function pushHealth(analysis) {

        const health =
            Number(analysis?.health?.health_index);

        if (!Number.isFinite(health)) {
            return;
        }

        const state = getState();

        const history =
            Array.isArray(state.healthHistory)
                ? state.healthHistory
                : [];

        history.push(health);

        state.healthHistory =
            history.slice(-50);

    }

    /* =====================================================
       UPDATE ENGINE 3D VIEW
    ====================================================== */

    function updateEngine3D(data, analysis) {

        const viewer =
            window.MALE_UAV_ENGINE3D;

        if (!viewer) {
            return;
        }

        const rpm =
            Number(data?.rpm) || 0;

        const egt =
            Number(data?.egt) || 0;

        const oil =
            Number(data?.oil_pressure) || 0;

        const vibration =
            Number(data?.vibration) || 0;

        if (typeof viewer.setTelemetry === "function") {

            viewer.setTelemetry({

                rpm,

                egt,

                oil_pressure: oil,

                vibration

            });

        }

        if (typeof viewer.setPartStatus !== "function") {
            return;
        }

        /*
         * ROTAX 914 COMPONENT MAPPING
         *
         * EGT -> Turbocharger turbine node
         * Oil pressure -> Oil housing node
         */

        viewer.setPartStatus(

            "Turbina_1",

            egt >= 800
                ? "alert"
                : egt >= 700
                    ? "watch"
                    : "ok"

        );

        viewer.setPartStatus(

            "Korpus_maslo",

            oil <= 30
                ? "alert"
                : oil <= 35
                    ? "watch"
                    : "ok"

        );

        /*
         * Vibration mapping remains unchanged
         * until the correct physical component
         * is verified in the GLB model.
         */

        viewer.setPartStatus(

            "bearings",

            vibration >= 3
                ? "alert"
                : vibration >= 1.5
                    ? "watch"
                    : "ok"

        );

        const fault =
            String(
                analysis
                    ?.fault_prediction
                    ?.predicted_fault || "normal"
            ).toLowerCase();

        /*
         * Existing fault checks retained.
         * Physical component mapping will be
         * updated after model verification.
         */

        if (fault.includes("injector")) {

            viewer.setPartStatus(
                "fuel_system",
                "alert"
            );

        }

        if (
            fault.includes("misfire") ||
            fault.includes("combustion")
        ) {

            viewer.setPartStatus(
                "combustion_chamber",
                "alert"
            );

        }

    }

    /* =====================================================
       LOAD REAL TRAINING DATA FROM FASTAPI
    ====================================================== */

    async function loadTrainingData() {

        try {

            const response =
                await fetch(
                    `${API_BASE_URL}/training-data`,
                    {

                        method: "GET",

                        credentials: "include",

                        headers: {
                            "Accept": "application/json"
                        }

                    }
                );

            if (!response.ok) {

                throw new Error(
                    `Training data request failed: ${response.status}`
                );

            }

            const result =
                await response.json();

            const records =
                result.records ||
                result.data ||
                [];

            if (
                !Array.isArray(records) ||
                records.length === 0
            ) {

                throw new Error(
                    "FastAPI returned no training records."
                );

            }

            trainingRecords = records;

            currentIndex = 0;

            console.log(
                `[MALE UAV] Loaded ${trainingRecords.length} backend training records.`
            );

            const state = getState();

            state.trainingRecordCount =
                trainingRecords.length;

            state.trainingDataLoaded = true;

            state.connected = true;

            state.connectionStatus = "CONNECTED";

            state.error = null;

            return trainingRecords;

        }

        catch (error) {

            const state = getState();

            state.connected = false;

            state.connectionStatus = "ERROR";

            state.trainingDataLoaded = false;

            state.error = error.message;

            console.error(
                "[MALE UAV] Could not load backend training data:",
                error
            );

            return [];

        }

    }

    /* =====================================================
       GET NEXT REAL TRAINING RECORD
    ====================================================== */

    function getNextTrainingRecord() {

        if (!trainingRecords.length) {
            return null;
        }

        const record =
            trainingRecords[currentIndex];

        currentIndex =
            (currentIndex + 1) %
            trainingRecords.length;

        return {
            ...record
        };

    }

    /* =====================================================
       SEND REAL TRAINING RECORD TO DIGITAL TWIN
    ====================================================== */

    async function sendTelemetry() {

        if (
            !window.MALE_UAV_API ||
            typeof window.MALE_UAV_API.analyzeEngine !== "function"
        ) {

            console.error(
                "[MALE UAV] MALE_UAV_API.analyzeEngine is not available."
            );

            return null;

        }

        const data =
            getNextTrainingRecord();

        if (!data) {

            console.error(
                "[MALE UAV] No backend training record is available."
            );

            return null;

        }

        const history = getHistory();

        try {

            const response =
                await window
                    .MALE_UAV_API
                    .analyzeEngine(

                        data,

                        history,

                        "normal",

                        0,

                        false

                    );

            return applyResult(
                data,
                response,
                (response && response.processed_at) || null
            );

        }

        catch (error) {

            return failed(error, "/api/engine/analyze");

        }

    }


    /* =====================================================
       APPLY A PROCESSED RECORD TO THE DASHBOARD STATE
       (the /analyze response, or - in viewer mode - the
       latest cycle stored by the backend)
    ====================================================== */

    function applyResult(data, response, processedAt) {

            const analysis =
                normalizeAnalysis(response);

            const state = getState();

            /*
             * Use telemetry returned by FastAPI
             * when it exists.
             */

            state.telemetry =
                analysis.telemetry || data;
                

            state.analysis = analysis;

            state.pipeline = analysis;

            state.health =
                analysis.health || null;

            state.anomaly =
                analysis.anomaly || null;

            state.faultPrediction =
                analysis.fault_prediction || null;

            state.degradation =
                analysis.degradation || null;

            state.rul =
                analysis.rul || null;

            state.explanation =
                analysis.explanation || null;

            state.maintenance =
                analysis.maintenance || null;

            state.pipelineErrors =
                analysis.pipeline_errors || [];

            state.connected = true;

            state.connectionStatus = "CONNECTED";

            state.lastUpdated = new Date();

            /* Backend processing time of this record (UTC ISO). */
            state.processedAt =
                processedAt;

            state.error = null;

            /*
             * Store health only when the
             * backend actually returned it.
             */

            pushHealth(analysis);

            /*
             * Update the 3D engine.
             */

            updateEngine3D(
                state.telemetry,
                analysis
            );

            /*
             * Update dashboard.
             */

            if (
                window.MALE_UAV_DASHBOARD &&
                typeof window.MALE_UAV_DASHBOARD.updateFromBackend === "function"
            ) {

                window
                    .MALE_UAV_DASHBOARD
                    .updateFromBackend();

            }

            /*
             * Refresh header (Engine ID, Last Updated, status)
             * from the telemetry returned by the backend.
             */

            window.MALE_UAV_APP?.updateHeader?.();

            document
                .getElementById("connectionBanner")
                ?.classList.remove("visible");

            /*
             * Notify the dashboard.
             */

            window.dispatchEvent(

                new CustomEvent(
                    "male-uav-telemetry-update",
                    {

                        detail: {

                            telemetry:
                                state.telemetry,

                            pipeline:
                                analysis,

                            analysis:
                                analysis

                        }

                    }
                )

            );

            console.log(
                "[MALE UAV] Backend training record processed:",
                {

                    record:
                        currentIndex,

                    total:
                        trainingRecords.length,

                    health:
                        analysis.health,

                    anomaly:
                        analysis.anomaly,

                    fault:
                        analysis.fault_prediction,

                    degradation:
                        analysis.degradation,

                    rul:
                        analysis.rul

                }
            );

            return analysis;

    }


    function failed(error, label) {

        const state = getState();

        state.connected = false;

        state.connectionStatus = "ERROR";

        state.error = error.message;

        console.error(
            `[MALE UAV] ${label} failed:`,
            error
        );

        return null;

    }


    /* =====================================================
       VIEWER MODE (roles without telemetry.ingest)

       Only roles allowed to submit telemetry replay the dataset
       into /analyze. Every other role shows the latest record the
       backend has already processed - nothing is generated here.
       Technicians / operators see their assigned engine (auth.js
       adds engine_id). Operators read telemetry + health status
       only (no analytics payload).
    ====================================================== */

    let lastViewed = null;

    async function pullLatest() {

        const auth = window.MALE_UAV_AUTH;

        try {

            let telemetry;
            let response;
            let processedAt;
            let key;

            if (auth.can("analytics.read")) {

                const result =
                    await window.MALE_UAV_API.request(
                        "/history/cycles?limit=1&order=desc&include_analysis=true"
                    );

                const cycle = (result.cycles || [])[0];

                if (!cycle) {
                    return null;
                }

                key = cycle.id;
                telemetry = cycle.telemetry;
                response = cycle.analysis;
                processedAt = cycle.processed_at;

            } else {

                const result =
                    await window.MALE_UAV_API.request(
                        "/telemetry/history?limit=1&order=desc"
                    );

                const record = (result.records || [])[0];

                if (!record) {
                    return null;
                }

                key = record.processed_at;
                telemetry = record;
                processedAt = record.processed_at;
                response = {
                    health: record.health_status
                        ? { health_status: record.health_status }
                        : null
                };

            }

            if (key === lastViewed) {
                return null;
            }

            lastViewed = key;

            return applyResult(telemetry, response, processedAt);

        }

        catch (error) {

            return failed(error, "Latest processed record");

        }

    }


    async function startViewer() {

        running = true;

        await pullLatest();

        timer =
            setInterval(
                () => {
                    pullLatest();
                },
                INTERVAL
            );

    }

    /* =====================================================
       START
    ====================================================== */

    async function start() {

        if (running) {
            return;
        }

        /*
         * Role check (auth.js). The backend refuses /analyze and
         * /training-data to roles without telemetry.ingest anyway.
         */

        const auth = window.MALE_UAV_AUTH;

        if (auth) {

            await auth.ready;

            if (running) {
                return;
            }

            if (!auth.can("telemetry.read")) {
                return;
            }

            if (!auth.can("telemetry.ingest")) {
                return startViewer();
            }

        }

        running = true;

        /*
         * Load backend records first.
         */

        const records =
            await loadTrainingData();

        if (!records.length) {

            running = false;

            /*
             * Backend unreachable (e.g. CORS / not started).
             * Surface it through the app's existing connection
             * banner instead of silently showing zeros, and
             * retry until the backend becomes reachable.
             */

            window.MALE_UAV_APP?.loadInitialTelemetry?.();

            setTimeout(start, 5000);

            return;

        }

        /*
         * Process first record immediately.
         */

        await sendTelemetry();

        /*
         * Continue using backend records.
         */

        timer =
            setInterval(
                () => {
                    sendTelemetry();
                },
                INTERVAL
            );

    }

    /* =====================================================
       STOP
    ====================================================== */

    function stop() {

        running = false;

        if (timer) {

            clearInterval(timer);

        }

        timer = null;

    }

    /* =====================================================
       PUBLIC API
    ====================================================== */

    window.MALE_UAV_SIMULATION = {

        start,

        stop,

        sendTelemetry,

        loadTrainingData,

        getNextTrainingRecord,

        isRunning:
            () => running

    };

    /* =====================================================
       START AFTER DOM LOAD
    ====================================================== */

    document.addEventListener(

        "DOMContentLoaded",

        () => {

            start();

        }

    );

})();
