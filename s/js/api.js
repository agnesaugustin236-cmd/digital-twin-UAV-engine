/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   FASTAPI CLIENT
========================================================= */

(function () {

    "use strict";


    /* =====================================================
       CONFIGURATION
    ====================================================== */

    const API_BASE_URL =
        "http://127.0.0.1:8000/api/engine";


    const REQUEST_TIMEOUT =
        15000;


    /* =====================================================
       REQUEST HELPER
    ====================================================== */

    async function request(
        endpoint,
        options = {}
    ) {

        const controller =
            new AbortController();


        const timeout =
            setTimeout(
                () => {
                    controller.abort();
                },
                REQUEST_TIMEOUT
            );


        try {

            const response =
                await fetch(
                    `${API_BASE_URL}${endpoint}`,
                    {
                        ...options,

                        signal:
                            controller.signal,

                        headers: {
                            "Content-Type":
                                "application/json",

                            ...(options.headers || {})
                        }
                    }
                );


            const contentType =
                response.headers.get(
                    "content-type"
                ) || "";


            let data;


            if (
                contentType.includes(
                    "application/json"
                )
            ) {

                data =
                    await response.json();

            } else {

                data =
                    await response.text();

            }


            if (
                !response.ok
            ) {

                const message =
                    typeof data === "object"
                        ? (
                            data.detail ||
                            data.message ||
                            `API request failed: ${response.status}`
                        )
                        : `API request failed: ${response.status}`;


                const httpError =
                    new Error(
                        message
                    );

                httpError.status =
                    response.status;

                throw httpError;

            }


            return data;

        } catch (
            error
        ) {

            if (
                error.name ===
                "AbortError"
            ) {

                throw new Error(
                    "FastAPI request timed out."
                );

            }


            throw error;

        } finally {

            clearTimeout(
                timeout
            );

        }

    }


    /* =====================================================
       ENGINE API INFORMATION
    ====================================================== */

    async function getEngineInfo() {

        return request(
            "/"
        );

    }


    /* =====================================================
       GET ALL TELEMETRY
    ====================================================== */

    async function getAllTelemetry() {

        return request(
            "/telemetry"
        );

    }


    /* =====================================================
       GET LATEST TELEMETRY
    ====================================================== */

    async function getLatestTelemetry(
        engineId = null
    ) {

        let endpoint =
            "/telemetry/latest";


        if (
            engineId
        ) {

            endpoint +=
                `?engine_id=${encodeURIComponent(
                    engineId
                )}`;

        }


        return request(
            endpoint
        );

    }


    /* =====================================================
       GET ENGINE TELEMETRY
    ====================================================== */

    async function getEngineTelemetry(
        engineId
    ) {

        if (
            !engineId
        ) {

            throw new Error(
                "Engine ID is required."
            );

        }


        return request(
            `/telemetry/engine/${encodeURIComponent(
                engineId
            )}`
        );

    }


    /* =====================================================
       GET MISSION TELEMETRY
    ====================================================== */

    async function getMissionTelemetry(
        missionId
    ) {

        if (
            !missionId
        ) {

            throw new Error(
                "Mission ID is required."
            );

        }


        return request(
            `/telemetry/mission/${encodeURIComponent(
                missionId
            )}`
        );

    }


    /* =====================================================
       SAVE TELEMETRY
    ====================================================== */

    async function saveTelemetry(
        telemetry
    ) {

        return request(
            "/telemetry",
            {
                method:
                    "POST",

                body:
                    JSON.stringify(
                        telemetry
                    )
            }
        );

    }


    /* =====================================================
       HEALTH ANALYSIS
    ====================================================== */

    async function analyzeHealth(
        telemetry
    ) {

        return request(
            "/health",
            {
                method:
                    "POST",

                body:
                    JSON.stringify(
                        telemetry
                    )
            }
        );

    }


    /* =====================================================
       COMPLETE DIGITAL TWIN ANALYSIS
    ====================================================== */

    async function analyzeEngine(
        telemetry,
        healthHistory = [],
        predictedFault = "normal",
        faultConfidence = 0,
        anomalyDetected = false
    ) {

        const payload = {

            telemetry:
                telemetry,

            health_history:
                healthHistory.length
                    ? healthHistory
                    : [
                        95,
                        94,
                        93,
                        92,
                        91
                    ],

            predicted_fault:
                predictedFault,

            fault_confidence:
                faultConfidence,

            anomaly_detected:
                anomalyDetected

        };


        return request(
            "/analyze",
            {
                method:
                    "POST",

                body:
                    JSON.stringify(
                        payload
                    )
            }
        );

    }


    /* =====================================================
       DEGRADATION ANALYSIS
    ====================================================== */

    async function analyzeDegradation(
        telemetry,
        healthHistory
    ) {

        return request(
            "/degradation",
            {
                method:
                    "POST",

                body:
                    JSON.stringify({

                        telemetry:
                            telemetry,

                        health_history:
                            healthHistory || [],

                        predicted_fault:
                            "normal",

                        fault_confidence:
                            0,

                        anomaly_detected:
                            false

                    })
            }
        );

    }


    /* =====================================================
       RUL ANALYSIS
    ====================================================== */

    async function analyzeRUL(
        telemetry,
        healthHistory
    ) {

        return request(
            "/rul",
            {
                method:
                    "POST",

                body:
                    JSON.stringify({

                        telemetry:
                            telemetry,

                        health_history:
                            healthHistory || [],

                        predicted_fault:
                            "normal",

                        fault_confidence:
                            0,

                        anomaly_detected:
                            false

                    })
            }
        );

    }


    /* =====================================================
       FAULT EXPLANATION
    ====================================================== */

    async function explainFault(
        telemetry,
        healthHistory = [],
        predictedFault = "normal",
        faultConfidence = 0,
        anomalyDetected = false
    ) {

        return request(
            "/explain",
            {
                method:
                    "POST",

                body:
                    JSON.stringify({

                        telemetry:
                            telemetry,

                        health_history:
                            healthHistory,

                        predicted_fault:
                            predictedFault,

                        fault_confidence:
                            faultConfidence,

                        anomaly_detected:
                            anomalyDetected

                    })
            }
        );

    }


    /* =====================================================
       MAINTENANCE ANALYSIS
    ====================================================== */

    async function getMaintenanceAdvice(
        telemetry,
        healthHistory = [],
        predictedFault = "normal",
        faultConfidence = 0,
        anomalyDetected = false
    ) {

        return request(
            "/maintenance",
            {
                method:
                    "POST",

                body:
                    JSON.stringify({

                        telemetry:
                            telemetry,

                        health_history:
                            healthHistory,

                        predicted_fault:
                            predictedFault,

                        fault_confidence:
                            faultConfidence,

                        anomaly_detected:
                            anomalyDetected

                    })
            }
        );

    }


    /* =====================================================
       NORMALIZE API RESPONSE
    ====================================================== */

    function normalizeAnalysis(
        response
    ) {

        if (
            !response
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
       API CONNECTION TEST
    ====================================================== */

    async function testConnection() {

        try {

            const response =
                await getEngineInfo();


            return {

                connected:
                    true,

                data:
                    response

            };

        } catch (
            error
        ) {

            return {

                connected:
                    false,

                error:
                    error.message

            };

        }

    }


    /* =====================================================
       PUBLIC API
    ====================================================== */

    window.MALE_UAV_API = {

        API_BASE_URL,

        request,

        getEngineInfo,

        getAllTelemetry,

        getLatestTelemetry,

        getEngineTelemetry,

        getMissionTelemetry,

        saveTelemetry,

        analyzeHealth,

        analyzeEngine,

        analyzeDegradation,

        analyzeRUL,

        explainFault,

        getMaintenanceAdvice,

        normalizeAnalysis,

        testConnection

    };


})();