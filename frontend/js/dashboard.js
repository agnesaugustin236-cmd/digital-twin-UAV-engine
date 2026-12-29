/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   DASHBOARD
========================================================= */

(function () {

    "use strict";


    /* =====================================================
       STATE
    ====================================================== */

    const state = {

        telemetry: null,

        analysis: null,

        healthHistory: [],

        telemetryHistory: [],

        alerts: [],

        currentPage: "dashboard"

    };


    /*
     * FIX (Bug 2): dashboard table now shows ONLY the
     * requested 10 columns. All other telemetry fields
     * (alternator, injection timing, ambient conditions,
     * humidity, altitude, throttle, engine load, mission
     * phase, operating condition, fault label) remain
     * available on the normalized telemetry object and in
     * the backend/ML pipeline - they are simply not shown
     * in this table. Also added the missing "status" column
     * definition (renderTelemetryRows() already special-cases
     * column.key === "status", but no such column previously
     * existed in this array, so Status never rendered).
     */
    const DASHBOARD_TELEMETRY_COLUMNS = [
        { label: "Timestamp", key: "timestamp" },
        { label: "RPM", key: "rpm", decimals: 0 },
        { label: "CHT (°C)", key: "cht", decimals: 1 },
        { label: "EGT (°C)", key: "egt", decimals: 1 },
        { label: "Oil Pressure (psi)", key: "oil_pressure", decimals: 1 },
        { label: "Oil Temperature (°C)", key: "oil_temperature", decimals: 1 },
        { label: "Fuel Flow (L/h)", key: "fuel_flow", decimals: 2 },
        { label: "Vibration (mm/s)", key: "vibration", decimals: 2 },
        { label: "Battery Voltage (V)", key: "battery_voltage", decimals: 2 },
        { label: "Status", key: "status" }
    ];


    /* Module page headers (same titles / icons as before). */
    const MODULE_TITLES = {
        telemetry: "Live Telemetry",
        health: "Engine Health",
        anomaly: "Anomaly Detection",
        fault: "Fault Prediction",
        rul: "RUL Estimation",
        degradation: "Degradation Tracking",
        cyber: "Cyber Security",
        maintenance: "Maintenance Advisory",
        alerts: "Alerts",
        reports: "Reports",
        settings: "Settings",
        workspace: "My Workspace",
        tasks: "Maintenance Tasks",
        operations: "Observations & Escalations",
        notifications: "Notifications",
        assets: "Fleet & Assignments",
        users: "Users & Roles",
        audit: "Audit Log",
        "server-settings": "Server Settings",
        profile: "My Account"
    };

    const MODULE_ICONS = {
        telemetry: "〽", health: "♥", anomaly: "!", fault: "⚙",
        rul: "◷", degradation: "↗", cyber: "◇", maintenance: "♢",
        alerts: "♧", reports: "▤", settings: "⚙",
        workspace: "★", tasks: "☑", operations: "✎", notifications: "✉",
        assets: "✈", users: "☺", audit: "⛬", "server-settings": "⚒", profile: "◉"
    };

    const MODULE_DESCRIPTIONS = {
        telemetry: "Processed engine telemetry, trends and statistics from the backend history.",
        health: "HealthMonitor health index, status history and recovery / deterioration events.",
        anomaly: "Isolation Forest anomalies with first / last observed time, duration and status.",
        fault: "Random Forest fault predictions, their history and comparison with labelled faults.",
        rul: "Remaining Useful Life estimates (pipeline steps) and their history.",
        degradation: "Degradation level, trend and timestamped level changes.",
        cyber: "Rule-based telemetry integrity findings and their investigation status.",
        maintenance: "Maintenance recommendations, pending work and completion history.",
        alerts: "Engine alert history with trigger, resolution and acknowledgement times.",
        reports: "Daily, weekly and monthly summaries with CSV and PDF export.",
        settings: "Display preferences and read-only backend configuration.",
        workspace: "Your role, assignments, open work and recent activity.",
        tasks: "Maintenance work orders: assignment, inspection, evidence, review and approval history.",
        operations: "Operational observations and escalations to administrators.",
        notifications: "Workflow notifications and active monitoring alerts in your scope.",
        assets: "Registered UAVs, engines and missions, and who is assigned to them.",
        users: "User accounts, roles, sessions and role history.",
        audit: "Tamper-evident record of sign-ins, account, workflow and configuration actions.",
        "server-settings": "Security and operational settings stored on the server, with change history.",
        profile: "Your account details, password and permissions."
    };


    /*
     * Backend history for the Dashboard page (alerts, summary,
     * health trend, recent activity). Fetched at most every
     * Settings.moduleRefreshSeconds. null = not loaded yet.
     */
    const backend = {
        alerts: null,
        summary: null,
        cycles: null,
        activity: null,
        fetchedAt: 0
    };


    function refreshDashboardData(force = false) {

        const core = window.MALE_UAV_MODULE_CORE;

        if (!core || !window.MALE_UAV_API) {
            return;
        }

        const interval =
            Math.max(2, Number(core.getSettings().moduleRefreshSeconds) || 5) * 1000;

        if (!force && Date.now() - backend.fetchedAt < interval) {
            return;
        }

        backend.fetchedAt = Date.now();

        Promise.all([
            core.get("/events", { category: "alert", status: "active", limit: 20 }),
            core.get("/events/summary"),
            core.get("/history/cycles", { limit: 50, order: "desc" }),
            core.get("/events", { limit: 10 })
        ]).then(([alerts, summary, cycles, activity]) => {

            backend.alerts = alerts.events;
            backend.summary = summary;
            backend.cycles = cycles.cycles.slice().reverse();
            backend.activity = activity.events;

            updateNotificationBadge();

            if (state.currentPage === "dashboard") {
                render();
            }

        }).catch(error => {

            console.warn("[MALE UAV] Dashboard history unavailable:", error.message);

        });

    }


    function updateNotificationBadge() {

        const badge =
            document.querySelector(".notification-badge");

        /* With sign-in, auth.js shows the user's own notification count. */
        if (window.MALE_UAV_AUTH && window.MALE_UAV_AUTH.ownsBadge) {
            return;
        }

        if (!badge || !backend.summary) {
            return;
        }

        const alertSummary =
            backend.summary.categories.alert || {};

        const count =
            Number(alertSummary.unacknowledged) || 0;

        badge.textContent =
            String(count);

        badge.style.display =
            count ? "" : "none";

    }


    /* =====================================================
       HELPERS
    ====================================================== */

    function getState() {

        return window.MALE_UAV_STATE || {};

    }


    function getTelemetry() {

        const globalState =
            getState();

        return (
            globalState.telemetry ||
            state.telemetry ||
            null
        );

    }


    function getAnalysis() {

        const globalState =
            getState();

        return (
            globalState.analysis ||
            state.analysis ||
            null
        );

    }


    function number(
        value,
        fallback = 0
    ) {

        const parsed =
            Number(value);

        return Number.isFinite(parsed)
            ? parsed
            : fallback;

    }


    function fixed(
        value,
        digits = 1
    ) {

        return number(
            value
        ).toFixed(
            digits
        );

    }


    function escapeHTML(
        value
    ) {

        if (
            value === null ||
            value === undefined
        ) {

            return "";

        }


        return String(value)
            .replace(
                /&/g,
                "&amp;"
            )
            .replace(
                /</g,
                "&lt;"
            )
            .replace(
                />/g,
                "&gt;"
            )
            .replace(
                /"/g,
                "&quot;"
            )
            .replace(
                /'/g,
                "&#039;"
            );

    }


    /*
     * FIX (Bug 4 helper): formats a metric for display,
     * showing an explicit "unavailable" state instead of
     * silently coercing null/undefined into "0" via fixed().
     */
    function formatMetric(
        value,
        digits = 1,
        suffix = "",
        unavailableText = "Unavailable"
    ) {

        if (
            value === null ||
            value === undefined
        ) {

            return unavailableText;

        }

        const numeric =
            Number(value);

        if (
            !Number.isFinite(numeric)
        ) {

            return unavailableText;

        }

        return `${fixed(numeric, digits)}${suffix}`;

    }


    /*
     * FIX (Bug 4 helper): text-value equivalent of
     * formatMetric() for non-numeric fields (degradation
     * level, predicted fault label, etc).
     */
    function formatText(
        value,
        unavailableText = "Unavailable"
    ) {

        if (
            value === null ||
            value === undefined ||
            value === ""
        ) {

            return unavailableText;

        }

        return escapeHTML(String(value));

    }


    function firstValue(
        object,
        keys,
        fallback = null
    ) {

        if (
            !object
        ) {

            return fallback;

        }


        for (
            const key of keys
        ) {

            if (
                object[key] !==
                undefined &&
                object[key] !== null
            ) {

                return object[key];

            }

        }


        return fallback;

    }


    function getTimestamp(
        telemetry
    ) {

        return firstValue(
            telemetry,
            [
                "timestamp",
                "time",
                "datetime",
                "created_at"
            ],
            new Date()
                .toISOString()
        );

    }


    function formatTime(
        timestamp
    ) {

        const date =
            new Date(
                timestamp
            );


        if (
            Number.isNaN(
                date.getTime()
            )
        ) {

            return "--:--:--";

        }


        return date.toLocaleTimeString(
            [],
            {
                hour:
                    "2-digit",

                minute:
                    "2-digit",

                second:
                    "2-digit",

                hour12:
                    false
            }
        );

    }


    function formatDateTime(
        timestamp
    ) {

        const date =
            new Date(
                timestamp
            );


        if (
            Number.isNaN(
                date.getTime()
            )
        ) {

            return "Waiting for data";

        }


        return date.toLocaleString(
            [],
            {
                day:
                    "2-digit",

                month:
                    "short",

                year:
                    "numeric",

                hour:
                    "2-digit",

                minute:
                    "2-digit",

                second:
                    "2-digit",

                hour12:
                    true
            }
        );

    }


    /* =====================================================
       TELEMETRY NORMALIZATION
    ====================================================== */

    function normalizeTelemetry(
        telemetry
    ) {

        if (
            !telemetry
        ) {

            return {

                engine_id:
                    "ENG-AP-001",

                mission_id:
                    "MISSION-001",

                timestamp:
                    new Date()
                        .toISOString(),

                rpm:
                    0,

                cht:
                    0,

                egt:
                    0,

                oil_pressure:
                    0,

                oil_temperature:
                    0,

                fuel_flow:
                    0,

                vibration:
                    0,

                battery_voltage:
                    0

            };

        }


        return {

            ...telemetry,

            rpm:
                number(
                    firstValue(
                        telemetry,
                        [
                            "rpm",
                            "RPM"
                        ]
                    )
                ),

            cht:
                number(
                    firstValue(
                        telemetry,
                        [
                            "cht",
                            "CHT"
                        ]
                    )
                ),

            egt:
                number(
                    firstValue(
                        telemetry,
                        [
                            "egt",
                            "EGT"
                        ]
                    )
                ),

            oil_pressure:
                number(
                    firstValue(
                        telemetry,
                        [
                            "oil_pressure",
                            "oilPressure",
                            "OilPressure"
                        ]
                    )
                ),

            oil_temperature:
                number(
                    firstValue(
                        telemetry,
                        [
                            "oil_temperature",
                            "oilTemperature",
                            "OilTemperature"
                        ]
                    )
                ),

            fuel_flow:
                number(
                    firstValue(
                        telemetry,
                        [
                            "fuel_flow",
                            "fuelFlow",
                            "FuelFlow"
                        ]
                    )
                ),

            vibration:
                number(
                    firstValue(
                        telemetry,
                        [
                            "vibration",
                            "Vibration"
                        ]
                    )
                ),

            battery_voltage:
                number(
                    firstValue(
                        telemetry,
                        [
                            "battery_voltage",
                            "batteryVoltage",
                            "BatteryVoltage"
                        ]
                    )
                ),

            alternator_voltage:
                firstValue(telemetry, ["alternator_voltage", "alternatorVoltage"]),

            alternator_current:
                firstValue(telemetry, ["alternator_current", "alternatorCurrent"]),

            injection_timing:
                firstValue(telemetry, ["injection_timing", "injectionTiming"]),

            ambient_temperature:
                firstValue(telemetry, ["ambient_temperature", "ambientTemperature"]),

            ambient_pressure:
                firstValue(telemetry, ["ambient_pressure", "ambientPressure"]),

            humidity:
                firstValue(telemetry, ["humidity", "relative_humidity", "relativeHumidity"]),

            altitude:
                firstValue(telemetry, ["altitude"]),

            throttle_position:
                firstValue(telemetry, ["throttle_position", "throttlePosition"]),

            engine_load:
                firstValue(telemetry, ["engine_load", "engineLoad"]),

            mission_phase:
                firstValue(telemetry, ["mission_phase", "missionPhase"]),

            operating_condition:
                firstValue(telemetry, ["operating_condition", "operatingCondition"]),

            fault_label:
                firstValue(telemetry, ["fault_label", "faultLabel"])

        };

    }


    /* =====================================================
       ANALYSIS EXTRACTION
    ====================================================== */

    function getHealthScore(
        analysis,
        telemetry
    ) {

        const keys = [
            "health_index",
            "health_score",
            "healthScore",
            "overall_health",
            "overallHealth",
            "score"
        ];

        let value =
            firstValue(
                analysis,
                keys,
                null
            );

        if (
            value === null &&
            analysis &&
            analysis.health
        ) {

            value =
                firstValue(
                    analysis.health,
                    keys,
                    null
                );

        }


        if (
            value !== null
        ) {

            return number(
                value
            );

        }


        /*
         * FIX (Bug 4): only fall back to the telemetry-derived
         * heuristic when real backend telemetry has actually
         * been received (getTelemetry() is non-null). Without
         * this guard, the heuristic silently ran on the zeroed
         * default telemetry object before any data arrived and
         * produced a fabricated-looking score.
         */

        const hasRealTelemetry =
            Boolean(
                getTelemetry()
            );


        if (
            telemetry &&
            hasRealTelemetry
        ) {

            const vibration =
                number(
                    telemetry.vibration
                );

            const egt =
                number(
                    telemetry.egt
                );

            const oilPressure =
                number(
                    telemetry.oil_pressure
                );


            let score = 100;


            if (
                vibration > 2
            ) {

                score -= 25;

            } else if (
                vibration > 1
            ) {

                score -= 12;

            }


            if (
                egt > 800
            ) {

                score -= 20;

            } else if (
                egt > 700
            ) {

                score -= 10;

            }


            if (
                oilPressure < 30
            ) {

                score -= 20;

            } else if (
                oilPressure < 40
            ) {

                score -= 10;

            }


            return Math.max(
                0,
                Math.min(
                    100,
                    score
                )
            );

        }


        /*
         * FIX (Bug 4): no fake fallback number. Signal
         * "unavailable" explicitly instead of inventing 87.
         */
        return null;

    }


    function nestedFirstValue(
        analysis,
        nestedKey,
        keys,
        fallback
    ) {

        let value =
            firstValue(
                analysis,
                keys,
                null
            );

        /*
         * A top-level key such as "rul" can match the nested
         * result object itself; that is not a value, so look
         * inside the nested object instead.
         */

        if (
            value !== null &&
            typeof value === "object"
        ) {

            value = null;

        }

        if (
            value === null &&
            analysis &&
            analysis[nestedKey] &&
            typeof analysis[nestedKey] === "object"
        ) {

            value =
                firstValue(
                    analysis[nestedKey],
                    keys,
                    null
                );

        }

        return value === null
            ? fallback
            : value;

    }


    function getRUL(
        analysis
    ) {

        /*
         * FIX (Bug 4): removed fake fallback value (63.7).
         * Returns null (unavailable) when the backend has
         * not supplied a real RUL estimate.
         */
        const value =
            nestedFirstValue(
                analysis,
                "rul",
                [
                    "rul",
                    "rul_steps",
                    "rul_cycles",
                    "rul_estimate",
                    "remaining_useful_life",
                    "remainingUsefulLife",
                    "value"
                ],
                null
            );

        return value === null
            ? null
            : number(value);

    }


    function getRULConfidence(
        analysis
    ) {

        /*
         * FIX (Bug 4): removed fake fallback value (92).
         */
        const value =
            nestedFirstValue(
                analysis,
                "rul",
                [
                    "rul_confidence",
                    "rulConfidence",
                    "confidence"
                ],
                null
            );

        return value === null
            ? null
            : number(value);

    }


    function getDegradation(
        analysis
    ) {

        /*
         * FIX (Bug 4): removed fake fallback value ("Low").
         */
        return nestedFirstValue(
            analysis,
            "degradation",
            [
                "degradation_level",
                "degradationLevel",
                "degradation_category",
                "degradationCategory",
                "level",
                "category"
            ],
            null
        );

    }


    /*
     * Progress-bar width for the backend degradation level
     * (replaces the previous fixed 45%).
     */
    function degradationWidth(
        level
    ) {

        const widths = {
            NONE: 0,
            LOW: 25,
            MODERATE: 50,
            HIGH: 75,
            CRITICAL: 100
        };

        return widths[String(level || "").toUpperCase()] ?? 0;

    }


    function getPredictedFault(
        analysis
    ) {

        /*
         * FIX (Bug 4): removed fake fallback value ("None").
         * "None" is a legitimate backend result meaning "no
         * fault predicted" - it must only be shown when the
         * backend actually says so, not as a placeholder for
         * missing data.
         */
        return nestedFirstValue(
            analysis,
            "fault_prediction",
            [
                "predicted_fault",
                "predictedFault",
                "fault",
                "fault_label",
                "fault_type",
                "prediction"
            ],
            null
        );

    }


    function getAnomaly(
        analysis
    ) {

        let result =
            firstValue(
                analysis,
                [
                    "anomaly_detected",
                    "anomalyDetected",
                    "is_anomaly"
                ],
                null
            );

        if (
            result === null &&
            analysis &&
            analysis.anomaly &&
            typeof analysis.anomaly === "object"
        ) {

            result =
                firstValue(
                    analysis.anomaly,
                    [
                        "anomaly_detected",
                        "anomalyDetected",
                        "is_anomaly",
                        "detected"
                    ],
                    null
                );

        } else if (
            result === null &&
            analysis
        ) {

            result =
                analysis.anomaly;

        }

        if (
            result === null ||
            result === undefined
        ) {

            result = false;

        }


        if (
            typeof result ===
            "string"
        ) {

            return (
                result.toLowerCase() ===
                "true" ||
                result.toLowerCase() ===
                "anomaly"
            );

        }

        if (
            typeof result === "object"
        ) {

            return false;

        }


        return Boolean(
            result
        );

    }


    /* =====================================================
       ANOMALY STATISTICS
    ====================================================== */

    function getAnomalyStats(
        analysis
    ) {

        const anomalyObject =
            (analysis && analysis.anomaly && typeof analysis.anomaly === "object")
                ? analysis.anomaly
                : {};

        const rawTotal =
            firstValue(
                anomalyObject,
                [
                    "total_samples",
                    "totalSamples",
                    "sample_count",
                    "n_samples"
                ],
                null
            );

        const total =
            rawTotal === null
                ? null
                : number(rawTotal, null);

        let anomalyPercent =
            firstValue(
                anomalyObject,
                [
                    "anomaly_percentage",
                    "anomalyPercentage",
                    "anomaly_ratio",
                    "anomaly_rate"
                ],
                null
            );

        if (
            anomalyPercent !== null &&
            anomalyPercent <= 1
        ) {

            anomalyPercent =
                anomalyPercent * 100;

        }

        /*
         * Real share of anomalous records processed by the
         * backend (history summary). The previous 5% / 2%
         * fallback was not data and has been removed.
         */

        let recordedTotal =
            total;

        if (
            backend.summary &&
            backend.summary.cycles
        ) {

            recordedTotal =
                backend.summary.cycles.total;

            if (
                anomalyPercent === null &&
                recordedTotal > 0
            ) {

                anomalyPercent =
                    (backend.summary.cycles.anomalies /
                        recordedTotal) * 100;

            }

        }

        if (
            anomalyPercent !== null
        ) {

            anomalyPercent =
                Math.max(
                    0,
                    Math.min(
                        100,
                        number(anomalyPercent)
                    )
                );

        }

        return {

            /*
             * FIX (Bug 4): removed fake fallback sample count
             * (20631). null means "unavailable" and is handled
             * explicitly at every display site.
             */
            total:
                Number.isFinite(recordedTotal) && recordedTotal !== null
                    ? Math.round(recordedTotal)
                    : null,

            anomalyPercent,

            normalPercent:
                anomalyPercent === null
                    ? null
                    : Math.max(
                        0,
                        100 - anomalyPercent
                    )

        };

    }


    /* =====================================================
       GAUGE SVG

       Verified against the requested behaviour: 0% must sit
       at the lower-left, 50% at top/center, 100% at the
       lower-right, with the needle moving consistently as
       the value increases. startAngle=-135 / endAngle=135,
       point()/needle both use the same
       (angle - 90) -> cos/sin conversion, which maps 0% to
       lower-left, 50% (angle=0) to top, and 100% to
       lower-right - this already matches the spec exactly, so
       the formula itself is left unchanged (no duplicate
       gauge implementation was introduced, and no CSS
       transform is applied on top of it).
    ====================================================== */

    function createGauge(
        value,
        max,
        label,
        unit,
        id
    ) {

        const percentage =
            Math.max(
                0,
                Math.min(
                    100,
                    (
                        value /
                        max
                    ) * 100
                )
            );


        const startAngle =
            -135;


        const endAngle =
            135;


        const angle =
            startAngle +
            (
                percentage /
                100
            ) *
            (
                endAngle -
                startAngle
            );


        const radius =
            45;


        const cx = 60;
        const cy = 57;


        function point(
            angleDegrees
        ) {

            const radians =
                (
                    angleDegrees -
                    90
                ) *
                Math.PI /
                180;


            return {

                x:
                    cx +
                    radius *
                    Math.cos(
                        radians
                    ),

                y:
                    cy +
                    radius *
                    Math.sin(
                        radians
                    )

            };

        }


        const start =
            point(
                startAngle
            );


        const end =
            point(
                endAngle
            );


        const progressEnd =
            point(
                angle
            );


        /*
         * Fixed colour zones (green / yellow / red)
         * drawn as three background arc segments,
         * matching the reference dashboard gauges.
         */

        const zoneStops = [
            { from: 0,  to: 60,  color: "#22c55e" },
            { from: 60, to: 85,  color: "#f4b93f" },
            { from: 85, to: 100, color: "#ef4444" }
        ];

        const zoneArcs =
            zoneStops
                .map(zone => {

                    const zoneStartAngle =
                        startAngle +
                        (zone.from / 100) *
                        (endAngle - startAngle);

                    const zoneEndAngle =
                        startAngle +
                        (zone.to / 100) *
                        (endAngle - startAngle);

                    const zoneStart =
                        point(zoneStartAngle);

                    const zoneEnd =
                        point(zoneEndAngle);

                    const zoneLargeArc =
                        (zoneEndAngle - zoneStartAngle) > 180
                            ? 1
                            : 0;

                    return `
                        <path
                            d="
                                M ${zoneStart.x}
                                ${zoneStart.y}

                                A ${radius}
                                ${radius}
                                0
                                ${zoneLargeArc}
                                1
                                ${zoneEnd.x}
                                ${zoneEnd.y}
                            "
                            fill="none"
                            stroke="${zone.color}"
                            stroke-width="7"
                            stroke-linecap="butt"
                            opacity="0.9"
                        ></path>
                    `;

                })
                .join("");


        const needleLength =
            radius - 6;

        const needleAngleRad =
            (angle - 90) * Math.PI / 180;

        const needleX =
            cx + needleLength * Math.cos(needleAngleRad);

        const needleY =
            cy + needleLength * Math.sin(needleAngleRad);


        return `

            <div
                class="gauge"
                data-gauge="${escapeHTML(id)}"
            >

                <svg
                    class="gauge-svg"
                    viewBox="0 0 120 105"
                >

                    <path
                        d="
                            M ${start.x}
                            ${start.y}

                            A ${radius + 5}
                            ${radius + 5}
                            0
                            1
                            1
                            ${end.x}
                            ${end.y}
                        "
                        fill="none"
                        stroke="#182437"
                        stroke-width="1"
                    ></path>

                    ${zoneArcs}


                    <line
                        class="gauge-needle"
                        data-angle="${angle}"
                        data-length="${needleLength}"
                        x1="60"
                        y1="57"
                        x2="${needleX}"
                        y2="${needleY}"
                        style="transition:none;animation:none;"
                        stroke="#eef2f7"
                        stroke-width="2.4"
                        stroke-linecap="round"
                    ></line>


                    <circle
                        cx="60"
                        cy="57"
                        r="4"
                        fill="#eef2f7"
                        stroke="#0a0e16"
                        stroke-width="1"
                    ></circle>

                </svg>


                <div
                    class="gauge-value"
                >
                    ${escapeHTML(
                        fixed(
                            value,
                            value % 1 === 0
                                ? 0
                                : 1
                        )
                    )}
                    ${unit}
                </div>


                <div
                    class="gauge-range"
                >
                    <span>0</span>
                    <span>${escapeHTML(
                        String(max)
                    )}</span>
                </div>


                <div
                    class="gauge-label"
                >
                    ${escapeHTML(label)}
                </div>

            </div>

        `;

    }


    /* =====================================================
       DASHBOARD HTML
    ====================================================== */

    function dashboardHTML() {

        const telemetry =
            normalizeTelemetry(
                getTelemetry()
            );


        const analysis =
            getAnalysis();


        const health =
            getHealthScore(
                analysis,
                telemetry
            );


        const rul =
            getRUL(
                analysis
            );


        const degradation =
            getDegradation(
                analysis
            );


        const predictedFault =
            getPredictedFault(
                analysis
            );


        const anomaly =
            getAnomaly(
                analysis
            );


        const anomalyStats =
            getAnomalyStats(
                analysis
            );


        const confidence =
            getRULConfidence(
                analysis
            );


        const timestamp =
            getTimestamp(
                telemetry
            );


        /*
         * "normal" is the backend's no-fault label (pipeline
         * consistency rule); "none" kept for compatibility.
         */
        const faultIsNone =
            predictedFault !== null &&
            ["none", "normal"].includes(
                String(predictedFault).toLowerCase()
            );


        const anomalyEvents =
            backend.summary
                ? backend.summary.categories.anomaly
                : null;


        return `

        <section
            class="dashboard-page"
        >


            <!-- =========================================
                 PAGE HEADER
            ========================================== -->

            <div
                class="dashboard-heading"
            >

                <div
                    class="dashboard-heading-left"
                >

                    <span
                        class="dashboard-heading-icon"
                    >
                        ∿
                    </span>

                    <h1>
                        Dashboard Overview
                    </h1>

                </div>


                <div
                    class="dashboard-heading-actions"
                >

                    <button
                        type="button"
                        id="dashboardRefreshButton"
                        class="dashboard-refresh"
                    >

                        ↻

                        <span>
                            Refresh
                        </span>

                    </button>

                </div>

            </div>


            <!-- =========================================
                 STAT CARDS
            ========================================== -->

            <div
                class="dashboard-stat-grid"
            >


                <!-- HEALTH -->

                <button
                    type="button"
                    class="stat-card health"
                    data-dashboard-action="health"
                >

                    <div
                        class="stat-card-content"
                    >

                        <div
                            class="stat-icon"
                        >
                            ♥
                        </div>

                        <div
                            class="stat-info"
                        >

                            <div
                                class="stat-title"
                            >
                                Overall Health
                            </div>

                            <div
                                class="stat-value"
                            >
                                ${formatMetric(health, 0, "%")}
                            </div>

                            <div
                                class="stat-subtitle"
                            >
                                ${
                                    health === null
                                        ? "Awaiting data"
                                        : health >= 75
                                            ? "Healthy"
                                            : health >= 50
                                                ? "Moderate"
                                                : "Critical"
                                }
                            </div>

                        </div>

                    </div>


                    <div
                        class="stat-progress"
                    >

                        <span
                            style="
                                width:
                                ${
                                    health === null
                                        ? 0
                                        : Math.max(
                                            0,
                                            Math.min(
                                                100,
                                                health
                                            )
                                        )
                                }%
                            "
                        ></span>

                    </div>

                </button>


                <!-- RUL -->

                <button
                    type="button"
                    class="stat-card rul"
                    data-dashboard-action="rul"
                >

                    <div
                        class="stat-card-content"
                    >

                        <div
                            class="stat-icon"
                        >
                            ◷
                        </div>

                        <div
                            class="stat-info"
                        >

                            <div
                                class="stat-title"
                            >
                                RUL Estimate
                            </div>

                            <div
                                class="stat-value"
                            >
                                ${formatMetric(rul, 1, "", "--")}
                            </div>

                            <div
                                class="stat-subtitle"
                            >
                                ${
                                    rul === null
                                        ? (analysis && analysis.rul ? "Not estimable (no decline)" : "Awaiting data")
                                        : `${escapeHTML(String(analysis?.rul?.rul_category || "").replace(/_/g, " "))} · steps`
                                }
                            </div>

                        </div>

                    </div>


                    <div
                        class="stat-progress"
                    >

                        <span
                            style="
                                width:
                                ${
                                    rul === null
                                        ? 0
                                        : Math.min(
                                            100,
                                            (
                                                rul /
                                                150
                                            ) * 100
                                        )
                                }%
                            "
                        ></span>

                    </div>

                </button>


                <!-- DEGRADATION -->

                <button
                    type="button"
                    class="stat-card degradation"
                    data-dashboard-action="degradation"
                >

                    <div
                        class="stat-card-content"
                    >

                        <div
                            class="stat-icon"
                        >
                            ↗
                        </div>

                        <div
                            class="stat-info"
                        >

                            <div
                                class="stat-title"
                            >
                                Degradation Level
                            </div>

                            <div
                                class="stat-value"
                            >
                                ${formatText(degradation)}
                            </div>

                            <div
                                class="stat-subtitle"
                            >
                                ${
                                    degradation === null
                                        ? "Awaiting data"
                                        : String(degradation).toLowerCase() === "low"
                                            ? "Degrading"
                                            : "Monitoring"
                                }
                            </div>

                        </div>

                    </div>


                    <div
                        class="stat-progress"
                    >

                        <span
                            style="width:${degradationWidth(degradation)}%"
                        ></span>

                    </div>

                </button>


                <!-- ANOMALY -->

                <button
                    type="button"
                    class="stat-card anomaly"
                    data-dashboard-action="anomaly"
                >

                    <div
                        class="stat-card-content"
                    >

                        <div
                            class="stat-icon"
                        >
                            !
                        </div>

                        <div
                            class="stat-info"
                        >

                            <div
                                class="stat-title"
                            >
                                Anomalies Detected
                            </div>

                            <div
                                class="stat-value"
                            >
                                ${
                                    anomalyEvents === null
                                        ? (anomaly ? "1" : "0")
                                        : escapeHTML(String(anomalyEvents.total))
                                }
                            </div>

                            <div
                                class="stat-subtitle"
                            >
                                ${
                                    anomalyEvents === null
                                        ? (anomaly ? "View Details" : "No anomaly")
                                        : anomalyEvents.active
                                            ? `${escapeHTML(String(anomalyEvents.active))} active · View Details`
                                            : anomaly ? "View Details" : "None active"
                                }
                            </div>

                        </div>

                    </div>


                    <div
                        class="stat-progress"
                    >

                        <span
                            style="
                                width:
                                ${anomaly ? 40 : 5}%
                            "
                        ></span>

                    </div>

                </button>


                <!-- FAULT -->

                <button
                    type="button"
                    class="stat-card fault"
                    data-dashboard-action="fault"
                >

                    <div
                        class="stat-card-content"
                    >

                        <div
                            class="stat-icon"
                        >
                            ⚙
                        </div>

                        <div
                            class="stat-info"
                        >

                            <div
                                class="stat-title"
                            >
                                Predicted Fault
                            </div>

                            <div
                                class="stat-value"
                            >
                                ${formatText(predictedFault)}
                            </div>

                            <div
                                class="stat-subtitle"
                            >
                                ${
                                    predictedFault === null
                                        ? "Awaiting data"
                                        : faultIsNone
                                            ? "No immediate risk"
                                            : "Attention required"
                                }
                            </div>

                        </div>

                    </div>


                    <div
                        class="stat-progress"
                    >

                        <span
                            style="
                                width:
                                ${
                                    predictedFault === null
                                        ? 0
                                        : faultIsNone
                                            ? 5
                                            : 60
                                }%
                            "
                        ></span>

                    </div>

                </button>

            </div>


            <!-- =========================================
                 TELEMETRY + TREND
            ========================================== -->

            <div
                class="dashboard-main-grid"
            >


                <!-- LIVE TELEMETRY -->

                <section
                    class="dashboard-panel telemetry-panel"
                >

                    <div
                        class="panel-header"
                    >

                        <div
                            class="panel-header-title"
                        >

                            <span
                                class="live-dot"
                            ></span>

                            <span>
                                Live Telemetry
                            </span>

                            <span
                                class="green-text"
                            >
                                (Real-time)
                            </span>

                        </div>


                        <button
                            type="button"
                            class="panel-arrow"
                            data-panel-action="telemetry"
                            title="Open telemetry"
                        >
                            →
                        </button>

                    </div>


                    <div
                        class="telemetry-gauge-grid"
                    >

                        ${createGauge(
                            telemetry.rpm,
                            5000,
                            "RPM",
                            "",
                            "rpm"
                        )}


                        ${createGauge(
                            telemetry.cht,
                            400,
                            "CHT (°C)",
                            "°C",
                            "cht"
                        )}


                        ${createGauge(
                            telemetry.egt,
                            1000,
                            "EGT (°C)",
                            "°C",
                            "egt"
                        )}


                        ${createGauge(
                            telemetry.oil_pressure,
                            150,
                            "Oil Pressure (psi)",
                            "",
                            "oil-pressure"
                        )}


                        ${createGauge(
                            telemetry.oil_temperature,
                            150,
                            "Oil Temp (°C)",
                            "°C",
                            "oil-temperature"
                        )}


                        ${createGauge(
                            telemetry.fuel_flow,
                            100,
                            "Fuel Flow (L/h)",
                            "",
                            "fuel-flow"
                        )}


                        ${createGauge(
                            telemetry.vibration,
                            10,
                            "Vibration (mm/s)",
                            "",
                            "vibration"
                        )}


                        ${createGauge(
                            telemetry.battery_voltage,
                            32,
                            "Battery Volt (V)",
                            "",
                            "battery"
                        )}

                    </div>

                </section>


                <!-- HEALTH TREND -->

                <section
                    class="dashboard-panel trend-panel"
                >

                    <div
                        class="panel-header"
                    >

                        <div
                            class="panel-header-title"
                        >

                            <span>
                                〽
                            </span>

                            <span>
                                Health &amp; Degradation Trend
                            </span>

                        </div>


                        <select
                            id="trendRangeSelector"
                            class="trend-selector"
                        >

                            ${[
                                ["live", "Live"],
                                ["1h", "1 Hour"],
                                ["6h", "6 Hours"],
                                ["24h", "24 Hours"]
                            ].map(([value, label]) => `
                                <option value="${value}" ${(state.trendRange || "live") === value ? "selected" : ""}>
                                    ${label}
                                </option>
                            `).join("")}

                        </select>

                    </div>


                    <div
                        class="chart-legend"
                    >

                        <div
                            class="legend-item"
                        >

                            <span
                                class="legend-line green"
                            ></span>

                            Health Score (%)

                        </div>


                        <div
                            class="legend-item"
                        >

                            <span
                                class="legend-line red"
                            ></span>

                            Degradation Threshold

                        </div>

                    </div>


                    <div
                        class="chart-container"
                    >

                        <canvas
                            id="healthTrendChart"
                        ></canvas>

                    </div>

                </section>

            </div>


            <!-- =========================================
                 LOWER CARDS
            ========================================== -->

            <div
                class="dashboard-lower-grid"
            >


                <!-- RUL -->

                <button
                    type="button"
                    class="lower-card"
                    data-dashboard-action="rul"
                >

                    <div
                        class="lower-card-title"
                    >
                        RUL Prediction
                    </div>


                    <div
                        class="rul-description"
                    >
                        RUL (Remaining Useful Life)
                    </div>


                    <div
                        class="rul-value"
                    >

                        ${formatMetric(rul, 1, "", "--")}

                        <span>
                            Steps
                        </span>

                    </div>


                    <div
                        class="rul-slider"
                    >

                        <span>
                            0
                        </span>

                        <div
                            class="rul-track"
                        >

                            <div
                                class="rul-track-fill"
                                style="
                                    width:
                                    ${
                                        rul === null
                                            ? 0
                                            : Math.min(
                                                100,
                                                (
                                                    rul /
                                                    150
                                                ) *
                                                100
                                            )
                                    }%
                                "
                            ></div>


                            <div
                                class="rul-marker"
                                style="
                                    left:
                                    ${
                                        rul === null
                                            ? 0
                                            : Math.min(
                                                100,
                                                (
                                                    rul /
                                                    150
                                                ) *
                                                100
                                            )
                                    }%
                                "
                            ></div>

                        </div>


                        <span>
                            150
                        </span>

                    </div>


                    <div
                        class="rul-meta"
                    >

                        <div
                            class="rul-meta-item"
                        >

                            <span>
                                Confidence
                            </span>

                            <strong>
                                ${formatMetric(confidence, 0, "%", "--")}
                            </strong>

                        </div>


                        <div
                            class="rul-meta-item"
                        >

                            <span>
                                RUL Category
                            </span>

                            <strong>
                                ${
                                    rul === null
                                        ? "N/A"
                                        : rul > 100
                                            ? "High"
                                            : rul > 50
                                                ? "Moderate"
                                                : "Low"
                                }
                            </strong>

                        </div>

                    </div>

                </button>


                <!-- FAULT -->

                <button
                    type="button"
                    class="lower-card"
                    data-dashboard-action="fault"
                >

                    <div
                        class="lower-card-title"
                    >
                        Fault Prediction
                    </div>


                    <div
                        class="fault-status"
                    >

                        <div
                            class="fault-icon"
                        >
                            ✓
                        </div>


                        <div>

                            <strong
                                class="${
                                    predictedFault === null || faultIsNone
                                        ? ""
                                        : "red-text"
                                }"
                            >

                                ${
                                    predictedFault === null
                                        ? "Unavailable"
                                        : faultIsNone
                                            ? "No Fault Predicted"
                                            : escapeHTML(
                                                predictedFault
                                            )
                                }

                            </strong>


                            <span>
                                ${
                                    predictedFault === null
                                        ? "Awaiting backend analysis"
                                        : faultIsNone
                                            ? "System is operating normally"
                                            : "Potential fault detected"
                                }
                            </span>

                        </div>

                    </div>


                    <div
                        class="details-button"
                    >
                        View Details
                    </div>

                </button>


                <!-- ANOMALY -->

                <button
                    type="button"
                    class="lower-card"
                    data-dashboard-action="anomaly"
                >

                    <div
                        class="lower-card-title"
                    >
                        Anomaly Detection
                    </div>


                    <div
                        class="anomaly-content"
                    >

                        <div
                            class="anomaly-donut"
                        >

                            <canvas
                                id="anomalyChart"
                            ></canvas>


                            <div
                                class="anomaly-donut-center"
                            >

                                <span
                                    class="anomaly-total"
                                    id="anomalyTotal"
                                >
                                    ${
                                        anomalyStats.total === null
                                            ? "--"
                                            : escapeHTML(
                                                String(
                                                    anomalyStats.total
                                                )
                                            )
                                    }
                                </span>

                                <span
                                    class="anomaly-total-label"
                                >
                                    Total Samples
                                </span>

                            </div>

                        </div>


                        <div
                            class="anomaly-legend"
                        >

                            <div
                                class="anomaly-legend-row"
                            >

                                <span
                                    class="anomaly-legend-dot normal"
                                ></span>

                                <span>
                                    Normal
                                </span>

                                <strong>
                                    ${formatMetric(
                                        anomalyStats.normalPercent,
                                        1,
                                        "%",
                                        "--"
                                    )}
                                </strong>

                            </div>


                            <div
                                class="anomaly-legend-row"
                            >

                                <span
                                    class="anomaly-legend-dot anomaly"
                                ></span>

                                <span>
                                    Anomaly
                                </span>

                                <strong>
                                    ${formatMetric(
                                        anomalyStats.anomalyPercent,
                                        1,
                                        "%",
                                        "--"
                                    )}
                                </strong>

                            </div>

                        </div>

                    </div>

                </button>


                <!-- ALERTS -->

                <section
                    class="lower-card"
                    id="recentAlertsCard"
                >

                    <div
                        class="lower-card-title alert-title"
                    >

                        <span>
                            Recent Alerts
                        </span>

                        <button
                            type="button"
                            class="view-all"
                            id="viewAllAlerts"
                        >
                            View All
                        </button>

                    </div>


                    <div
                        class="alert-list"
                        id="recentAlertsList"
                    >

                        ${renderAlerts()}

                    </div>

                </section>

            </div>


            <!-- =========================================
                 LIVE TELEMETRY STREAM
            ========================================== -->

            <section
                class="telemetry-stream"
            >

                <div
                    class="panel-header"
                >

                    <div
                        class="panel-header-title"
                    >

                        <span>
                            Live Telemetry Stream
                        </span>

                        <span
                            class="green-text"
                        >
                            (Real-time Data Feed)
                        </span>

                    </div>


                    <button
                        type="button"
                        class="panel-arrow"
                        id="telemetryStreamButton"
                        title="Open telemetry"
                    >
                        →
                    </button>

                </div>


                <div
                    class="telemetry-table-wrapper"
                >

                    <table
                        class="telemetry-table"
                    >

                        <thead>

                            <tr>

                                ${DASHBOARD_TELEMETRY_COLUMNS.map(column => `
                                    <th>${escapeHTML(column.label)}</th>
                                `).join("")}

                            </tr>

                        </thead>


                        <tbody
                            id="telemetryTableBody"
                        >

                            ${renderTelemetryRows()}

                        </tbody>

                    </table>

                </div>

            </section>


            <!-- =========================================
                 RECENT ACTIVITY TIMELINE (backend events)
            ========================================== -->

            <section
                class="telemetry-stream activity-panel"
            >

                <div
                    class="panel-header"
                >

                    <div
                        class="panel-header-title"
                    >
                        <span>
                            Recent Activity
                        </span>
                        <span
                            class="green-text"
                        >
                            (Event timeline)
                        </span>
                    </div>

                    <button
                        type="button"
                        class="panel-arrow"
                        data-panel-action="alerts"
                        title="Open alerts"
                    >
                        →
                    </button>

                </div>

                <div
                    class="activity-list"
                >
                    ${renderActivity()}
                </div>

            </section>

        </section>

        `;

    }


    /* =====================================================
       ALERTS
    ====================================================== */

    function renderAlerts() {

        /*
         * Active alert events recorded by the backend. The three
         * previous placeholder alerts were not real data and were
         * removed; if history is unavailable the frontend
         * telemetry-derived alerts (state.alerts) are shown.
         */

        let alerts =
            state.alerts;

        if (
            backend.alerts !== null
        ) {

            alerts =
                backend.alerts.map(event => {

                    const severity =
                        String(event.severity || "").toUpperCase();

                    return {
                        type:
                            severity === "CRITICAL" || severity === "HIGH"
                                ? "red"
                                : severity === "MODERATE"
                                    ? "yellow"
                                    : "blue",

                        icon:
                            severity === "LOW" ? "ⓘ" : "△",

                        message:
                            (event.details && event.details.message) ||
                            event.type,

                        time:
                            `since ${formatTime(event.start_time)}`
                    };

                });

        }


        if (
            !alerts.length
        ) {

            return `
                <div class="alert-row">
                    <span class="alert-icon blue">ⓘ</span>
                    <span>${backend.alerts === null ? "Loading alert history…" : "No active alerts"}</span>
                    <time></time>
                </div>
            `;

        }


        return alerts
            .slice(
                0,
                3
            )
            .map(
                alert => `

                    <div
                        class="alert-row"
                    >

                        <span
                            class="alert-icon ${escapeHTML(
                                alert.type
                            )}"
                        >
                            ${escapeHTML(
                                alert.icon
                            )}
                        </span>


                        <span>
                            ${escapeHTML(
                                alert.message
                            )}
                        </span>


                        <time>
                            ${escapeHTML(
                                alert.time
                            )}
                        </time>

                    </div>

                `
            )
            .join("");

    }


    /* =====================================================
       RECENT ACTIVITY (backend lifecycle events)
    ====================================================== */

    function renderActivity() {

        const core =
            window.MALE_UAV_MODULE_CORE;

        if (
            backend.activity === null ||
            !core
        ) {

            return `<div class="activity-row"><span>Loading event history…</span></div>`;

        }

        if (
            !backend.activity.length
        ) {

            return `<div class="activity-row"><span>No events recorded yet.</span></div>`;

        }

        return backend.activity
            .map(event => `
                <div class="activity-row">
                    <span>${escapeHTML(core.fmtTime(event.start_time))}</span>
                    <span>${escapeHTML(core.fmtLabel(event.category))}</span>
                    <strong>
                        ${escapeHTML(core.fmtLabel(event.type))}
                        ${event.end_time
                            ? `<span class="muted-text">· ended ${escapeHTML(core.fmtTime(event.end_time))} (${escapeHTML(core.fmtDuration(event.duration_seconds))})</span>`
                            : event.is_active
                                ? `<span class="muted-text">· last observed ${escapeHTML(core.fmtTime(event.last_observed_time))}</span>`
                                : ""}
                    </strong>
                    <span>${core.statusBadge(event.status)}</span>
                </div>
            `)
            .join("");

    }


    /* =====================================================
       TELEMETRY TABLE
    ====================================================== */

    function renderTelemetryRows() {

        let history =
            state.telemetryHistory;


        if (
            !history.length
        ) {

            const telemetry =
                normalizeTelemetry(
                    getTelemetry()
                );


            history = [
                telemetry
            ];

        }


        return history
            .slice(
                0,
                8
            )
            .map(
                telemetry => {

                    const t =
                        normalizeTelemetry(
                            telemetry
                        );


                    const status =
                        getTelemetryStatus(
                            t
                        );


                    return `
                        <tr>
                            ${DASHBOARD_TELEMETRY_COLUMNS.map(column => {
                                if (column.key === "status") {
                                    return `
                                        <td>
                                            <span class="table-status" data-status="${escapeHTML(status)}">
                                                ${escapeHTML(status)}
                                            </span>
                                        </td>
                                    `;
                                }

                                const value = column.key === "timestamp"
                                    ? getTimestamp(t)
                                    : t[column.key];
                                const formatted = value === null || value === undefined || value === ""
                                    ? "--"
                                    : column.key === "timestamp"
                                        ? formatDateTime(value)
                                        : column.decimals !== undefined && Number.isFinite(Number(value))
                                            ? fixed(value, column.decimals)
                                            : String(value);

                                return `<td>${escapeHTML(formatted)}</td>`;
                            }).join("")}
                        </tr>
                    `;

                }
            )
            .join("");

    }


    /* =====================================================
       TELEMETRY STATUS
    ====================================================== */

    function getTelemetryStatus(
        telemetry
    ) {

        const vibration =
            number(
                telemetry.vibration
            );


        const egt =
            number(
                telemetry.egt
            );


        const oilPressure =
            number(
                telemetry.oil_pressure
            );


        if (
            vibration >= 5 ||
            egt >= 900 ||
            oilPressure <= 20
        ) {

            return "Critical";

        }


        if (
            vibration >= 3 ||
            egt >= 800 ||
            oilPressure <= 30
        ) {

            return "Warning";

        }


        return "Normal";

    }


    /* =====================================================
       STORE TELEMETRY
    ====================================================== */

    function addTelemetryToHistory(
        telemetry
    ) {

        if (
            !telemetry
        ) {

            return;

        }


        state.telemetryHistory.unshift(
            telemetry
        );


        if (
            state.telemetryHistory.length >
            30
        ) {

            state.telemetryHistory =
                state.telemetryHistory
                    .slice(
                        0,
                        30
                    );

        }

    }


    /* =====================================================
       RENDER
    ====================================================== */

    function render() {

        const container =
            document.getElementById(
                "pageContainer"
            );


        if (
            !container
        ) {

            return;

        }


        /*
         * FIX (gauge needle): render() replaces the whole page
         * container, which destroyed and recreated every gauge
         * (and its needle) on each telemetry update. A brand new
         * element can never animate from its old position, so the
         * needle jumped / flashed / appeared doubled. Existing
         * gauge elements are now kept across renders and only their
         * needle angle and value text are updated.
         */
        const previousGauges = {};

        container
            .querySelectorAll(
                ".gauge[data-gauge]"
            )
            .forEach(
                gauge => {

                    previousGauges[
                        gauge.dataset.gauge
                    ] = gauge;

                }
            );


        state.mountedModule =
            null;


        refreshDashboardData();


        container.innerHTML =
            dashboardHTML();


        syncGauges(
            container,
            previousGauges
        );


        bindDashboardEvents();


        drawCharts();

    }


    /* =====================================================
       GAUGE NEEDLE ANIMATION

       One needle element per gauge, one active tween per
       needle. A new target cancels the running tween and
       restarts from the angle currently on screen, so rapid
       telemetry updates never jump or move backwards.
    ====================================================== */

    const NEEDLE_ANIMATION_MS = 450;


    function setNeedleAngle(
        needle,
        angle
    ) {

        /* Same formula as createGauge(): pivot fixed at
           (60, 57), only the end point moves. */

        const length =
            parseFloat(
                needle.dataset.length
            );

        const radians =
            (angle - 90) * Math.PI / 180;

        needle.setAttribute(
            "x2",
            60 + length * Math.cos(radians)
        );

        needle.setAttribute(
            "y2",
            57 + length * Math.sin(radians)
        );

    }


    function animateNeedle(
        needle,
        target
    ) {

        /*
         * Already heading to exactly this value: leave the running
         * animation alone. A re-render with the same telemetry must
         * not restart the movement (that caused a speed jump).
         */

        if (
            needle._needleRaf &&
            needle._needleTarget === target
        ) {

            return;

        }


        /* Only one animation per needle: replace any running one. */

        if (needle._needleRaf) {

            cancelAnimationFrame(
                needle._needleRaf
            );

            needle._needleRaf = 0;

        }


        /* Always start from where the needle is drawn right now. */

        const from =
            typeof needle._needleAngle === "number"
                ? needle._needleAngle
                : target;


        needle._needleTarget =
            target;


        if (
            Math.abs(target - from) < 0.01
        ) {

            needle._needleAngle = target;

            setNeedleAngle(
                needle,
                target
            );

            return;

        }


        const low =
            Math.min(from, target);

        const high =
            Math.max(from, target);


        /*
         * FIX: the start time is taken from the first animation-frame
         * timestamp, not from performance.now(). The frame timestamp
         * can be slightly EARLIER than performance.now(), which made
         * the first frame's progress negative and pushed the needle
         * backwards before it moved forward.
         */

        let startTime = null;


        function step(now) {

            if (startTime === null) {

                startTime = now;

            }


            const progress =
                Math.min(
                    1,
                    Math.max(
                        0,
                        (now - startTime) /
                        NEEDLE_ANIMATION_MS
                    )
                );


            /* Ease-in-out: gentle start, steady middle, gentle stop. */

            const eased =
                progress < 0.5
                    ? 4 * progress * progress * progress
                    : 1 - Math.pow(
                        -2 * progress + 2,
                        3
                    ) / 2;


            /* Never leave the range between start and target. */

            const angle =
                progress >= 1
                    ? target
                    : Math.min(
                        high,
                        Math.max(
                            low,
                            from +
                            (target - from) * eased
                        )
                    );


            needle._needleAngle = angle;

            setNeedleAngle(
                needle,
                angle
            );


            needle._needleRaf =
                progress < 1
                    ? requestAnimationFrame(step)
                    : 0;

        }


        needle._needleRaf =
            requestAnimationFrame(step);

    }


    function syncGauges(
        container,
        previousGauges
    ) {

        container
            .querySelectorAll(
                ".gauge[data-gauge]"
            )
            .forEach(
                freshGauge => {

                    const freshNeedle =
                        freshGauge.querySelector(
                            ".gauge-needle"
                        );

                    if (!freshNeedle) {

                        return;

                    }


                    const target =
                        parseFloat(
                            freshNeedle.dataset.angle
                        );

                    const oldGauge =
                        previousGauges[
                            freshGauge.dataset.gauge
                        ];

                    const oldNeedle =
                        oldGauge
                            ? oldGauge.querySelector(
                                ".gauge-needle"
                            )
                            : null;


                    /* First render of this gauge: keep the
                       freshly built one, remember its angle. */

                    if (!oldNeedle) {

                        freshNeedle._needleAngle =
                            target;

                        return;

                    }


                    /* Update value text on the kept gauge. */

                    const oldValue =
                        oldGauge.querySelector(
                            ".gauge-value"
                        );

                    const freshValue =
                        freshGauge.querySelector(
                            ".gauge-value"
                        );

                    if (
                        oldValue &&
                        freshValue &&
                        oldValue.innerHTML !==
                        freshValue.innerHTML
                    ) {

                        oldValue.innerHTML =
                            freshValue.innerHTML;

                    }


                    /* Put the original gauge back in place and
                       glide its needle to the new value. */

                    freshGauge.replaceWith(
                        oldGauge
                    );

                    animateNeedle(
                        oldNeedle,
                        target
                    );

                }
            );

    }


    /* =====================================================
       CHARTS
    ====================================================== */

    function drawCharts() {

        const telemetry =
            normalizeTelemetry(
                getTelemetry()
            );


        const health =
            getHealthScore(
                getAnalysis(),
                telemetry
            );


        /*
         * charts.js will provide the drawing
         * functions. If it has not loaded,
         * the dashboard still remains functional.
         */

        if (
            window.MALE_UAV_CHARTS
        ) {

            const history =
                trendValues(
                    health
                );


            window.MALE_UAV_CHARTS
                .drawHealthTrend(
                    "healthTrendChart",
                    history,
                    {
                        threshold: 25
                    }
                );


            const anomalyStats =
                getAnomalyStats(
                    getAnalysis()
                );


            window.MALE_UAV_CHARTS
                .drawAnomalyDonut(
                    "anomalyChart",
                    getAnomaly(
                        getAnalysis()
                    ),
                    {
                        anomalyPercent:
                            anomalyStats.anomalyPercent
                    }
                );

        }

    }


    /* =====================================================
       HEALTH HISTORY
    ====================================================== */

    function buildHealthHistory(
        currentHealth
    ) {

        /*
         * FIX (Bug 4): guard against null health (no real
         * backend data yet) instead of feeding null into
         * arithmetic below, which previously relied on the
         * fabricated 87 fallback to stay numeric.
         */
        /*
         * Real recorded health only. The previous synthetic
         * 25-point decline (drawn when no history existed) was
         * not data and has been removed.
         */

        if (
            backend.cycles &&
            backend.cycles.length
        ) {

            return backend.cycles
                .map(cycle => cycle.health_index)
                .filter(value => value !== null && value !== undefined)
                .slice(-25);

        }


        const history =
            state.healthHistory.slice(-25);


        if (
            currentHealth !== null &&
            !history.length
        ) {

            history.push(
                currentHealth
            );

        }


        return history;

    }


    /* =====================================================
       EVENT BINDING
    ====================================================== */

    function bindDashboardEvents() {


        /* -----------------------------------------------
           REFRESH
        ------------------------------------------------ */

        const refreshButton =
            document.getElementById(
                "dashboardRefreshButton"
            );


        refreshButton?.addEventListener(
            "click",
            async () => {

                refreshButton
                    .classList.add(
                        "spin"
                    );


                try {

                    await window
                        .MALE_UAV_APP
                        ?.refresh();


                } finally {

                    setTimeout(
                        () => {

                            refreshButton
                                .classList.remove(
                                    "spin"
                                );

                        },
                        500
                    );

                }

            }
        );


        /* -----------------------------------------------
           STAT CARDS
        ------------------------------------------------ */

        document
            .querySelectorAll(
                "[data-dashboard-action]"
            )
            .forEach(
                button => {

                    button.addEventListener(
                        "click",
                        () => {

                            const page =
                                button.dataset
                                    .dashboardAction;


                            if (
                                window
                                    .MALE_UAV_NAV
                            ) {

                                window
                                    .MALE_UAV_NAV
                                    .navigateTo(
                                        page
                                    );

                            }

                        }
                    );

                }
            );


        /* -----------------------------------------------
           TELEMETRY ARROWS
        ------------------------------------------------ */

        document
            .querySelectorAll(
                "[data-panel-action]"
            )
            .forEach(
                button => {

                    button.addEventListener(
                        "click",
                        () => {

                            const page =
                                button.dataset
                                    .panelAction;


                            window
                                .MALE_UAV_NAV
                                ?.navigateTo(
                                    page
                                );

                        }
                    );

                }
            );


        /* -----------------------------------------------
           STREAM ARROW
        ------------------------------------------------ */

        document
            .getElementById(
                "telemetryStreamButton"
            )
            ?.addEventListener(
                "click",
                () => {

                    window
                        .MALE_UAV_NAV
                        ?.navigateTo(
                            "telemetry"
                        );

                }
            );


        /* -----------------------------------------------
           TREND RANGE
        ------------------------------------------------ */

        document
            .getElementById(
                "trendRangeSelector"
            )
            ?.addEventListener(
                "change",
                event => {

                    const range =
                        event.target.value;


                    updateTrendRange(
                        range
                    );

                }
            );


        /* -----------------------------------------------
           VIEW ALL ALERTS
        ------------------------------------------------ */

        document
            .getElementById(
                "viewAllAlerts"
            )
            ?.addEventListener(
                "click",
                event => {

                    event.stopPropagation();


                    window
                        .MALE_UAV_NAV
                        ?.navigateTo(
                            "alerts"
                        );

                }
            );

    }


    /* =====================================================
       TREND RANGE
    ====================================================== */

    /*
     * Plots recorded health_index values for the selected range
     * from GET /history/cycles. The previous implementation drew
     * a synthetic straight-line decline for 1h / 6h / 24h.
     */
    const trendCache = {
        range: null,
        values: null,
        fetchedAt: 0
    };


    function updateTrendRange(
        range
    ) {

        state.trendRange =
            range;

        const core =
            window.MALE_UAV_MODULE_CORE;

        if (
            range === "live" ||
            !core
        ) {

            drawCharts();
            return;

        }

        core.get("/history/cycles", {
            start: core.rangeStart(range),
            limit: 2000,
            order: "desc"
        }).then(result => {

            trendCache.range = range;
            trendCache.values = result.cycles
                .slice()
                .reverse()
                .map(cycle => cycle.health_index)
                .filter(value => value !== null && value !== undefined);
            trendCache.fetchedAt = Date.now();

            drawCharts();

        }).catch(error => {

            console.warn("[MALE UAV] Trend history unavailable:", error.message);

        });

    }


    function trendValues(
        health
    ) {

        const range =
            state.trendRange || "live";

        if (
            range !== "live" &&
            trendCache.range === range &&
            trendCache.values
        ) {

            if (Date.now() - trendCache.fetchedAt > 15000) {
                updateTrendRange(range);
            }

            return trendCache.values;

        }

        return buildHealthHistory(
            health
        );

    }


    /* =====================================================
       UPDATE FROM BACKEND
    ====================================================== */

    function updateFromBackend() {

        const globalState =
            getState();


        if (
            globalState.telemetry
        ) {

            state.telemetry =
                globalState.telemetry;


            addTelemetryToHistory(
                globalState.telemetry
            );

        }


        if (
            globalState.analysis
        ) {

            state.analysis =
                globalState.analysis;

        }


        const telemetry =
            normalizeTelemetry(
                getTelemetry()
            );


        const health =
            getHealthScore(
                getAnalysis(),
                telemetry
            );


        /* Only real values; no 0 placeholder when unavailable. */
        if (
            health !== null
        ) {

            state.healthHistory.push(
                health
            );

        }


        if (
            state.healthHistory.length >
            50
        ) {

            state.healthHistory =
                state.healthHistory
                    .slice(
                        -50
                    );

        }


        updateAlerts(
            telemetry
        );


        /*
         * FIX (Bug 3): this previously called render()
         * unconditionally, which always redrew the Dashboard
         * and forced navigation away from whatever module
         * page the user had open. Now it re-renders whichever
         * page is actually selected, so live telemetry updates
         * refresh the Dashboard when the Dashboard is open, or
         * update the current module in place when a module
         * page is open - it never forces navigation back to
         * Dashboard, and does not rely on a timeout/delay.
         */

        if (
            state.currentPage === "dashboard"
        ) {

            render();

        } else {

            renderModulePage(
                state.currentPage
            );

        }

    }


    /* =====================================================
       ALERT GENERATION
    ====================================================== */

    function updateAlerts(
        telemetry
    ) {

        const alerts = [];


        if (
            telemetry.vibration >= 3
        ) {

            alerts.push({

                type:
                    "red",

                icon:
                    "△",

                message:
                    "High Vibration Detected",

                time:
                    formatTime(
                        getTimestamp(
                            telemetry
                        )
                    )

            });

        }


        if (
            telemetry.egt >= 750
        ) {

            alerts.push({

                type:
                    "yellow",

                icon:
                    "△",

                message:
                    "EGT Rising Trend",

                time:
                    formatTime(
                        getTimestamp(
                            telemetry
                        )
                    )

            });

        }


        if (
            telemetry.oil_pressure >= 40
        ) {

            alerts.push({

                type:
                    "blue",

                icon:
                    "ⓘ",

                message:
                    "Oil Pressure Normalized",

                time:
                    formatTime(
                        getTimestamp(
                            telemetry
                        )
                    )

            });

        }


        if (
            alerts.length
        ) {

            state.alerts =
                alerts;

        }

    }


    /* =====================================================
       PAGE RENDERING
    ====================================================== */

    function renderPage(
        page
    ) {

        state.currentPage =
            page;


        if (
            page ===
            "dashboard"
        ) {

            render();

            return;

        }


        renderModulePage(
            page
        );

    }


    /* =====================================================
       MODULE PAGE
    ====================================================== */

    function renderModulePage(
        page
    ) {

        const container =
            document.getElementById(
                "pageContainer"
            );


        if (
            !container
        ) {

            return;

        }


        /*
         * FIX (Bug 3): keep the tracked current page in sync
         * even when renderModulePage() is called directly
         * (e.g. from updateFromBackend()'s re-render), so
         * state.currentPage always reflects what is actually
         * on screen.
         */
        state.currentPage =
            page;


        /*
         * Data-driven module pages (module-core.js + one file per
         * module). A mounted module is only updated on live
         * telemetry, not rebuilt, so filters and scroll persist.
         * Pages without a module keep the original content below.
         */

        const module =
            window.MALE_UAV_MODULES &&
            window.MALE_UAV_MODULES[page];

        if (module) {

            const existingBody =
                container.querySelector(
                    `#moduleBody[data-module="${page}"]`
                );

            if (
                state.mountedModule === page &&
                existingBody
            ) {

                module.update(existingBody);

                return;

            }

            container.innerHTML = `
                <section class="module-page">
                    <div class="module-header">
                        <div class="module-header-icon">${escapeHTML(MODULE_ICONS[page] || "◆")}</div>
                        <div>
                            <h2>${escapeHTML(MODULE_TITLES[page] || page)}</h2>
                            <p>${escapeHTML(MODULE_DESCRIPTIONS[page] || "")}</p>
                        </div>
                    </div>
                    <div id="moduleBody" class="mod-body" data-module="${escapeHTML(page)}"></div>
                    <div class="module-action-row">
                        <button type="button" class="primary-button" id="backToDashboard">← Dashboard</button>
                    </div>
                </section>
            `;

            state.mountedModule =
                page;

            document
                .getElementById("backToDashboard")
                ?.addEventListener("click", () => {
                    window.MALE_UAV_NAV?.navigateTo("dashboard");
                });

            module.mount(
                container.querySelector("#moduleBody")
            );

            return;

        }


        state.mountedModule =
            null;


        const pages = {

            telemetry: {
                title:
                    "Live Telemetry",

                description:
                    "Real-time engine telemetry from the Digital Twin.",

                icon:
                    "〽"
            },

            health: {
                title:
                    "Engine Health",

                description:
                    "Current engine health condition and health monitoring.",

                icon:
                    "♥"
            },

            anomaly: {
                title:
                    "Anomaly Detection",

                description:
                    "Isolation Forest based engine anomaly detection.",

                icon:
                    "!"
            },

            fault: {
                title:
                    "Fault Prediction",

                description:
                    "Machine-learning based engine fault prediction.",

                icon:
                    "⚙"
            },

            rul: {
                title:
                    "RUL Estimation",

                description:
                    "Remaining Useful Life estimation for the engine.",

                icon:
                    "◷"
            },

            degradation: {
                title:
                    "Degradation Tracking",

                description:
                    "Engine degradation progression and health trend.",

                icon:
                    "↗"
            },

            cyber: {
                title:
                    "Cyber Security",

                description:
                    "Digital Twin security and telemetry protection monitoring.",

                icon:
                    "◇"
            },

            maintenance: {
                title:
                    "Maintenance Advisory",

                description:
                    "AI-assisted maintenance recommendations.",

                icon:
                    "♢"
            },

            alerts: {
                title:
                    "Alerts",

                description:
                    "Engine alerts and abnormal operating events.",

                icon:
                    "♧"
            },

            reports: {
                title:
                    "Reports",

                description:
                    "Digital Twin engine reports and analysis.",

                icon:
                    "▤"
            },

            settings: {
                title:
                    "Settings",

                description:
                    "Digital Twin dashboard configuration.",

                icon:
                    "⚙"
            }

        };


        const pageData =
            pages[page] ||
            pages.dashboard;


        const telemetry =
            normalizeTelemetry(
                getTelemetry()
            );


        const analysis =
            getAnalysis();


        const health =
            getHealthScore(
                analysis,
                telemetry
            );


        const rul =
            getRUL(
                analysis
            );


        const fault =
            getPredictedFault(
                analysis
            );


        container.innerHTML = `

            <section
                class="module-page"
            >

                <div
                    class="module-header"
                >

                    <div
                        class="module-header-icon"
                    >
                        ${escapeHTML(
                            pageData.icon
                        )}
                    </div>


                    <div>

                        <h2>
                            ${escapeHTML(
                                pageData.title
                            )}
                        </h2>

                        <p>
                            ${escapeHTML(
                                pageData.description
                            )}
                        </p>

                    </div>

                </div>


                <div
                    class="module-grid"
                >

                    <div
                        class="module-data-card"
                    >

                        <span>
                            Overall Health
                        </span>

                        <strong>
                            ${formatMetric(health, 0, "%")}
                        </strong>

                    </div>


                    <div
                        class="module-data-card"
                    >

                        <span>
                            RUL
                        </span>

                        <strong>
                            ${
                                rul === null
                                    ? "--"
                                    : `${fixed(rul, 1)} Cycles`
                            }
                        </strong>

                    </div>


                    <div
                        class="module-data-card"
                    >

                        <span>
                            RPM
                        </span>

                        <strong>
                            ${fixed(
                                telemetry.rpm,
                                0
                            )}
                        </strong>

                    </div>


                    <div
                        class="module-data-card"
                    >

                        <span>
                            Predicted Fault
                        </span>

                        <strong>
                            ${formatText(fault)}
                        </strong>

                    </div>

                </div>


                <div
                    class="data-card"
                >

                    <div
                        class="data-card-header"
                    >

                        <strong>
                            ${escapeHTML(
                                pageData.title
                            )} Details
                        </strong>


                        <button
                            type="button"
                            class="primary-button"
                            id="moduleRefreshButton"
                        >
                            Refresh
                        </button>

                    </div>


                    <div
                        class="data-card-content"
                    >

                        ${renderModuleContent(
                            page
                        )}

                    </div>

                </div>


                <div
                    class="module-action-row"
                >

                    <button
                        type="button"
                        class="primary-button"
                        id="backToDashboard"
                    >
                        ← Dashboard
                    </button>

                </div>

            </section>

        `;


        document
            .getElementById(
                "backToDashboard"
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


        document
            .getElementById(
                "moduleRefreshButton"
            )
            ?.addEventListener(
                "click",
                async () => {

                    await window
                        .MALE_UAV_APP
                        ?.refresh();

                    renderModulePage(
                        page
                    );

                }
            );

    }


    /* =====================================================
       MODULE CONTENT
    ====================================================== */

    function renderModuleContent(
        page
    ) {

        const telemetry =
            normalizeTelemetry(
                getTelemetry()
            );


        switch (
            page
        ) {

            case "telemetry":

                return `

                    <div
                        class="telemetry-table-wrapper"
                    >

                        <table
                            class="telemetry-table"
                        >

                            <thead>

                                <tr>

                                    <th>
                                        Parameter
                                    </th>

                                    <th>
                                        Value
                                    </th>

                                    <th>
                                        Unit
                                    </th>

                                </tr>

                            </thead>


                            <tbody>

                                ${moduleTelemetryRow(
                                    "RPM",
                                    telemetry.rpm,
                                    "RPM"
                                )}

                                ${moduleTelemetryRow(
                                    "Cylinder Head Temperature",
                                    telemetry.cht,
                                    "°C"
                                )}

                                ${moduleTelemetryRow(
                                    "Exhaust Gas Temperature",
                                    telemetry.egt,
                                    "°C"
                                )}

                                ${moduleTelemetryRow(
                                    "Oil Pressure",
                                    telemetry.oil_pressure,
                                    "psi"
                                )}

                                ${moduleTelemetryRow(
                                    "Oil Temperature",
                                    telemetry.oil_temperature,
                                    "°C"
                                )}

                                ${moduleTelemetryRow(
                                    "Fuel Flow",
                                    telemetry.fuel_flow,
                                    "L/h"
                                )}

                                ${moduleTelemetryRow(
                                    "Vibration",
                                    telemetry.vibration,
                                    "mm/s"
                                )}

                                ${moduleTelemetryRow(
                                    "Battery Voltage",
                                    telemetry.battery_voltage,
                                    "V"
                                )}

                            </tbody>

                        </table>

                    </div>

                `;


            case "health": {

                const health =
                    getHealthScore(
                        getAnalysis(),
                        telemetry
                    );

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Engine Health Analysis
                        </strong>

                        <span>
                            ${
                                health === null
                                    ? "Awaiting backend analysis - no health score available yet."
                                    : `Current health score is ${fixed(health, 0)}%.`
                            }
                        </span>

                    </div>

                `;

            }


            case "anomaly":

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Anomaly Detection
                        </strong>

                        <span>
                            ${
                                getAnomaly(
                                    getAnalysis()
                                )
                                    ? "Anomaly detected in current telemetry."
                                    : "No anomaly detected in current telemetry."
                            }
                        </span>

                    </div>

                `;


            case "fault": {

                const fault =
                    getPredictedFault(
                        getAnalysis()
                    );

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Fault Prediction
                        </strong>

                        <span>
                            ${
                                fault === null
                                    ? "Awaiting backend analysis - no fault prediction available yet."
                                    : `Predicted fault: ${escapeHTML(String(fault))}`
                            }
                        </span>

                    </div>

                `;

            }


            case "rul": {

                const rul =
                    getRUL(
                        getAnalysis()
                    );

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Remaining Useful Life
                        </strong>

                        <span>
                            ${
                                rul === null
                                    ? "Awaiting backend analysis - no RUL estimate available yet."
                                    : `Estimated RUL: ${fixed(rul, 1)} cycles`
                            }
                        </span>

                    </div>

                `;

            }


            case "degradation": {

                const degradation =
                    getDegradation(
                        getAnalysis()
                    );

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Degradation Tracking
                        </strong>

                        <span>
                            ${
                                degradation === null
                                    ? "Awaiting backend analysis - no degradation level available yet."
                                    : `Current degradation level: ${escapeHTML(String(degradation))}`
                            }
                        </span>

                    </div>

                `;

            }


            case "maintenance":

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Maintenance Advisory
                        </strong>

                        <span>
                            Maintenance recommendations
                            will be generated from the
                            current Digital Twin analysis.
                        </span>

                    </div>

                `;


            case "alerts":

                return `

                    <div
                        class="alert-list"
                    >

                        ${
                            state.alerts.length
                                ? renderAlerts()
                                : `
                                    <div
                                        class="empty-state"
                                    >

                                        <strong>
                                            No active alerts
                                        </strong>

                                        <span>
                                            The engine is currently operating normally.
                                        </span>

                                    </div>
                                `
                        }

                    </div>

                `;


            case "reports":

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Digital Twin Reports
                        </strong>

                        <span>
                            Reports are based on
                            real telemetry and
                            model analysis.
                        </span>

                    </div>

                `;


            case "cyber":

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Cyber Security
                        </strong>

                        <span>
                            Telemetry and Digital Twin
                            security monitoring.
                        </span>

                    </div>

                `;


            case "settings":

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Dashboard Settings
                        </strong>

                        <span>
                            Use the settings control
                            in the top navigation to
                            configure refresh behaviour.
                        </span>

                    </div>

                `;


            default:

                return `

                    <div
                        class="empty-state"
                    >

                        <strong>
                            Digital Twin
                        </strong>

                        <span>
                            Select a module from the sidebar.
                        </span>

                    </div>

                `;

        }

    }


    function moduleTelemetryRow(
        name,
        value,
        unit
    ) {

        return `

            <tr>

                <td>
                    ${escapeHTML(
                        name
                    )}
                </td>

                <td>
                    ${escapeHTML(
                        fixed(
                            value,
                            2
                        )
                    )}
                </td>

                <td>
                    ${escapeHTML(
                        unit
                    )}
                </td>

            </tr>

        `;

    }


    /* =====================================================
       PUBLIC API
    ====================================================== */

    window.MALE_UAV_DASHBOARD = {

        render,

        renderPage,

        updateFromBackend,

        addTelemetryToHistory,

        getTelemetry,

        getAnalysis,

        getHealthScore,

        getRUL,

        getDegradation,

        getPredictedFault,

        getAnomaly,

        redrawCharts:
            drawCharts

    };


})();