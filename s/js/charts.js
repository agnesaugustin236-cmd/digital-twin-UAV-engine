/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   CHARTS (canvas, no external dependency)
========================================================= */

(function () {

    "use strict";


    function prepareCanvas(canvas) {

        if (!canvas) {
            return null;
        }

        const rect = canvas.getBoundingClientRect();
        const width = Math.max(rect.width, 1);
        const height = Math.max(rect.height, 1);
        const dpr = window.devicePixelRatio || 1;

        canvas.width = Math.round(width * dpr);
        canvas.height = Math.round(height * dpr);

        const ctx = canvas.getContext("2d");
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

        return { ctx, width, height };

    }


    /* =====================================================
       HEALTH & DEGRADATION TREND (line chart)
    ====================================================== */

    function drawHealthTrend(canvasId, historyValues, options = {}) {

        const canvas = document.getElementById(canvasId);

        if (!canvas) {
            return;
        }

        const setup = prepareCanvas(canvas);

        if (!setup) {
            return;
        }

        const { ctx, width, height } = setup;

        ctx.clearRect(0, 0, width, height);

        const values = (historyValues && historyValues.length)
            ? historyValues
            : [80, 79, 78, 77, 76, 75];

        const threshold = options.threshold !== undefined
            ? options.threshold
            : 25;

        const padding = { top: 14, right: 14, bottom: 26, left: 34 };
        const chartWidth = width - padding.left - padding.right;
        const chartHeight = height - padding.top - padding.bottom;
        const minY = 0;
        const maxY = 100;

        function xForIndex(index) {
            if (values.length <= 1) {
                return padding.left;
            }
            return padding.left + (index / (values.length - 1)) * chartWidth;
        }

        function yForValue(value) {
            const clamped = Math.max(minY, Math.min(maxY, value));
            return padding.top + chartHeight - ((clamped - minY) / (maxY - minY)) * chartHeight;
        }

        /* grid + y labels */
        ctx.strokeStyle = "#1c2536";
        ctx.lineWidth = 1;
        ctx.font = "10px Inter, Arial, sans-serif";
        ctx.fillStyle = "#66748e";
        ctx.textAlign = "right";
        ctx.textBaseline = "middle";

        [0, 25, 50, 75, 100].forEach(step => {
            const y = yForValue(step);
            ctx.beginPath();
            ctx.moveTo(padding.left, y);
            ctx.lineTo(width - padding.right, y);
            ctx.stroke();
            ctx.fillText(String(step), padding.left - 8, y);
        });

        /* x axis labels */
        ctx.textAlign = "center";
        ctx.textBaseline = "top";

        const labelCount = Math.min(6, values.length);

        for (let i = 0; i < labelCount; i++) {

            const dataIndex = Math.round(
                (i / (labelCount - 1 || 1)) * (values.length - 1)
            );

            const x = xForIndex(dataIndex);

            const label = (options.labels && options.labels[dataIndex])
                ? options.labels[dataIndex]
                : "";

            if (label) {
                ctx.fillText(label, x, height - padding.bottom + 8);
            }

        }

        /* degradation threshold (red dashed) */
        const thresholdY = yForValue(threshold);

        ctx.save();
        ctx.strokeStyle = "#ef4444";
        ctx.lineWidth = 1.5;
        ctx.setLineDash([5, 4]);
        ctx.beginPath();
        ctx.moveTo(padding.left, thresholdY);
        ctx.lineTo(width - padding.right, thresholdY);
        ctx.stroke();
        ctx.restore();

        /* health score line */
        ctx.beginPath();

        values.forEach((value, index) => {
            const x = xForIndex(index);
            const y = yForValue(value);
            if (index === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        });

        const gradient = ctx.createLinearGradient(0, padding.top, 0, height - padding.bottom);
        gradient.addColorStop(0, "rgba(34, 197, 94, 0.28)");
        gradient.addColorStop(1, "rgba(34, 197, 94, 0)");

        ctx.save();
        ctx.strokeStyle = "#22c55e";
        ctx.lineWidth = 2.2;
        ctx.lineJoin = "round";
        ctx.stroke();
        ctx.restore();

        /* fill under line */
        ctx.lineTo(xForIndex(values.length - 1), height - padding.bottom);
        ctx.lineTo(xForIndex(0), height - padding.bottom);
        ctx.closePath();
        ctx.fillStyle = gradient;
        ctx.fill();

        /* last point marker */
        const lastX = xForIndex(values.length - 1);
        const lastY = yForValue(values[values.length - 1]);

        ctx.beginPath();
        ctx.arc(lastX, lastY, 3.5, 0, Math.PI * 2);
        ctx.fillStyle = "#22c55e";
        ctx.fill();
        ctx.strokeStyle = "#0a0e16";
        ctx.lineWidth = 1.5;
        ctx.stroke();

    }


    /* =====================================================
       ANOMALY DONUT
    ====================================================== */

    function drawAnomalyDonut(canvasId, anomalyDetected, options = {}) {

        const canvas = document.getElementById(canvasId);

        if (!canvas) {
            return;
        }

        const setup = prepareCanvas(canvas);

        if (!setup) {
            return;
        }

        const { ctx, width, height } = setup;

        ctx.clearRect(0, 0, width, height);

        const anomalyPercent = options.anomalyPercent !== undefined
            ? options.anomalyPercent
            : (anomalyDetected ? 5 : 2);

        const normalPercent = 100 - anomalyPercent;

        const cx = width / 2;
        const cy = height / 2;
        const radius = Math.min(width, height) / 2 - 6;
        const lineWidth = Math.max(8, radius * 0.28);
        const startAngle = -Math.PI / 2;

        const anomalyAngle = startAngle + (normalPercent / 100) * Math.PI * 2;

        ctx.beginPath();
        ctx.arc(cx, cy, radius, 0, Math.PI * 2);
        ctx.strokeStyle = "#182437";
        ctx.lineWidth = lineWidth;
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(cx, cy, radius, startAngle, anomalyAngle);
        ctx.strokeStyle = "#22c55e";
        ctx.lineWidth = lineWidth;
        ctx.lineCap = "butt";
        ctx.stroke();

        if (anomalyPercent > 0) {
            ctx.beginPath();
            ctx.arc(cx, cy, radius, anomalyAngle, startAngle + Math.PI * 2);
            ctx.strokeStyle = "#ef4444";
            ctx.lineWidth = lineWidth;
            ctx.stroke();
        }

    }


    /* =====================================================
       RESIZE HANDLING
    ====================================================== */

    let lastDraw = null;

    function drawHealthTrendTracked(canvasId, values, options) {
        lastDraw = { type: "health", canvasId, values, options };
        drawHealthTrend(canvasId, values, options);
    }

    function drawAnomalyDonutTracked(canvasId, anomalyDetected, options) {
        lastDraw = { type: "anomaly", canvasId, anomalyDetected, options };
        drawAnomalyDonut(canvasId, anomalyDetected, options);
    }

    let resizeTimer = null;

    window.addEventListener("resize", () => {

        clearTimeout(resizeTimer);

        resizeTimer = setTimeout(() => {

            if (window.MALE_UAV_DASHBOARD &&
                window.MALE_UAV_DASHBOARD.redrawCharts) {

                window.MALE_UAV_DASHBOARD.redrawCharts();

            } else if (lastDraw) {

                if (lastDraw.type === "health") {
                    drawHealthTrend(lastDraw.canvasId, lastDraw.values, lastDraw.options);
                } else if (lastDraw.type === "anomaly") {
                    drawAnomalyDonut(lastDraw.canvasId, lastDraw.anomalyDetected, lastDraw.options);
                }

            }

        }, 150);

    });


    /* =====================================================
       PUBLIC API
    ====================================================== */

    window.MALE_UAV_CHARTS = {
        drawHealthTrend: drawHealthTrendTracked,
        drawAnomalyDonut: drawAnomalyDonutTracked
    };

})();
