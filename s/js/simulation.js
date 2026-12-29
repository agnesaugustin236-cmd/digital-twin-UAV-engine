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

    const INTERVAL =
        2000;


    let timer =
        null;

    let running =
        false;

    let trainingRecords =
        [];

    let currentIndex =
        0;


    /* =====================================================
       APPLICATION STATE
    ====================================================== */

    function getState() {

        window.MALE_UAV_STATE =
            window.MALE_UAV_STATE ||
            {};

        return window.MALE_UAV_STATE;

    }


    /* =====================================================
       GET HEALTH HISTORY
    ====================================================== */

    function getHistory() {

        const state =
            getState();

        if (
            !Array.isArray(
                state.healthHistory
            )
        ) {

            state.healthHistory =
                [];

        }

        return state.healthHistory.slice(
            -50
        );

    }


    /* =====================================================
       NORMALIZE ANALYSIS RESPONSE
    ====================================================== */

    function normalizeAnalysis(
        response
    ) {

        if (
            !response ||
            typeof response !== "object"
        ) {

            return {

                telemetry:
                    null,

                digital_twin_state:
                    null,

                health:
                    null,

                anomaly:
                    null,

                fault_prediction:
                    null,

                degradation:
                    null,

                rul:
                    null,

                explanation:
                    null,

                maintenance:
                    null,

                pipeline_errors:
                    []

            };

        }


        return {

            telemetry:
                response.telemetry ||
                null,

            digital_twin_state:
                response.digital_twin_state ||
                null,

            health:
                response.health ||
                null,

            anomaly:
                response.anomaly ||
                null,

            fault_prediction:
                response.fault_prediction ||
                null,

            degradation:
                response.degradation ||
                null,

            rul:
                response.rul ||
                null,

            explanation:
                response.explanation ||
                null,

            maintenance:
                response.maintenance ||
                null,

            pipeline_errors:
                response.pipeline_errors ||
                []

        };

    }


    /* =====================================================
       UPDATE HEALTH HISTORY
    ====================================================== */

    function pushHealth(
        analysis
    ) {

        const health =
            Number(
                analysis?.health?.health_index
            );

        if (
            !Number.isFinite(
                health
            )
        ) {

            return;

        }


        const state =
            getState();

        const history =
            Array.isArray(
                state.healthHistory
            )
                ? state.healthHistory
                : [];


        history.push(
            health
        );


        state.healthHistory =
            history.slice(
                -50
            );

    }


    /* =====================================================
       UPDATE ENGINE 3D VIEW
    ====================================================== */

    function updateEngine3D(
        data,
        analysis
    ) {

        const viewer =
            window.MALE_UAV_ENGINE3D;

        if (
            !viewer
        ) {

            return;

        }


        const rpm =
            Number(
                data?.rpm
            ) || 0;

        const egt =
            Number(
                data?.egt
            ) || 0;

        const oil =
            Number(
                data?.oil_pressure
            ) || 0;

        const vibration =
            Number(
                data?.vibration
            ) || 0;


        if (
            typeof viewer.setTelemetry ===
            "function"
        ) {

            viewer.setTelemetry({

                rpm,

                egt,

                oil_pressure:
                    oil,

                vibration

            });

        }


        if (
            typeof viewer.setPartStatus !==
            "function"
        ) {

            return;

        }


        viewer.setPartStatus(

            "hp_turbine",

            egt >= 800
                ? "alert"
                : egt >= 700
                    ? "watch"
                    : "ok"

        );


        viewer.setPartStatus(

            "lubrication_system",

            oil <= 30
                ? "alert"
                : oil <= 35
                    ? "watch"
                    : "ok"

        );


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
                    ?.predicted_fault ||
                "normal"
            ).toLowerCase();


        if (
            fault.includes(
                "injector"
            )
        ) {

            viewer.setPartStatus(
                "fuel_system",
                "alert"
            );

        }


        if (
            fault.includes(
                "misfire"
            ) ||
            fault.includes(
                "combustion"
            )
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

                        method:
                            "GET",

                        headers: {

                            "Accept":
                                "application/json"

                        }

                    }
                );


            if (
                !response.ok
            ) {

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
                !Array.isArray(
                    records
                ) ||
                records.length === 0
            ) {

                throw new Error(
                    "FastAPI returned no training records."
                );

            }


            trainingRecords =
                records;


            currentIndex =
                0;


            console.log(

                `[MALE UAV] Loaded ${trainingRecords.length} backend training records.`

            );


            const state =
                getState();


            state.trainingRecordCount =
                trainingRecords.length;


            state.trainingDataLoaded =
                true;


            state.connected =
                true;


            state.connectionStatus =
                "CONNECTED";


            state.error =
                null;


            return trainingRecords;

        }

        catch (
            error
        ) {

            const state =
                getState();


            state.connected =
                false;


            state.connectionStatus =
                "ERROR";


            state.trainingDataLoaded =
                false;


            state.error =
                error.message;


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

        if (
            !trainingRecords.length
        ) {

            return null;

        }


        const record =
            trainingRecords[
                currentIndex
            ];


        currentIndex =
            (
                currentIndex + 1
            ) %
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
            typeof
                window.MALE_UAV_API.analyzeEngine !==
                "function"
        ) {

            console.error(

                "[MALE UAV] MALE_UAV_API.analyzeEngine is not available."

            );

            return null;

        }


        const data =
            getNextTrainingRecord();


        if (
            !data
        ) {

            console.error(

                "[MALE UAV] No backend training record is available."

            );

            return null;

        }


        const history =
            getHistory();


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


            const analysis =
                normalizeAnalysis(
                    response
                );


            const state =
                getState();


            /*
             * IMPORTANT:
             * Use the telemetry returned by FastAPI
             * when it exists.
             */

            state.telemetry =
                analysis.telemetry ||
                data;


            state.analysis =
                analysis;


            state.pipeline =
                analysis;


            state.health =
                analysis.health ||
                null;


            state.anomaly =
                analysis.anomaly ||
                null;


            state.faultPrediction =
                analysis.fault_prediction ||
                null;


            state.degradation =
                analysis.degradation ||
                null;


            state.rul =
                analysis.rul ||
                null;


            state.explanation =
                analysis.explanation ||
                null;


            state.maintenance =
                analysis.maintenance ||
                null;


            state.pipelineErrors =
                analysis.pipeline_errors ||
                [];


            state.connected =
                true;


            state.connectionStatus =
                "CONNECTED";


            state.lastUpdated =
                new Date();


            state.error =
                null;


            /*
             * Store health only when the
             * backend actually returned it.
             */

            pushHealth(
                analysis
            );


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
                typeof
                    window.MALE_UAV_DASHBOARD
                        .updateFromBackend ===
                    "function"
            ) {

                window
                    .MALE_UAV_DASHBOARD
                    .updateFromBackend();

            }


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

        catch (
            error
        ) {

            const state =
                getState();


            state.connected =
                false;


            state.connectionStatus =
                "ERROR";


            state.error =
                error.message;


            console.error(

                "[MALE UAV] /api/engine/analyze failed:",

                error

            );


            return null;

        }

    }


    /* =====================================================
       START
    ====================================================== */

    async function start() {

        if (
            running
        ) {

            return;

        }


        running =
            true;


        /*
         * Load backend records first.
         */

        const records =
            await loadTrainingData();


        if (
            !records.length
        ) {

            running =
                false;

            return;

        }


        /*
         * Process first record immediately.
         */

        await sendTelemetry();


        /*
         * Continue using the backend records.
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

        running =
            false;


        if (
            timer
        ) {

            clearInterval(
                timer
            );

        }


        timer =
            null;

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