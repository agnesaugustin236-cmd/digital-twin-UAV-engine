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

        /*
         * No history yet: say so instead of drawing a placeholder
         * line (the previous [80..75] fallback was not real data).
         */
        if (!historyValues || !historyValues.length) {
            drawEmpty(ctx, width, height, options.emptyText || "No health history recorded yet");
            return;
        }

        const values = historyValues;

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

        const cx = width / 2;
        const cy = height / 2;
        const radius = Math.min(width, height) / 2 - 6;
        const lineWidth = Math.max(8, radius * 0.28);
        const startAngle = -Math.PI / 2;

        /*
         * Unknown share (no recorded cycles yet): draw only the
         * empty track instead of an invented 5% / 2% split.
         */
        if (options.anomalyPercent === null || options.anomalyPercent === undefined) {
            ctx.beginPath();
            ctx.arc(cx, cy, radius, 0, Math.PI * 2);
            ctx.strokeStyle = "#182437";
            ctx.lineWidth = lineWidth;
            ctx.stroke();
            return;
        }

        const anomalyPercent = options.anomalyPercent;

        const normalPercent = 100 - anomalyPercent;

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
       EMPTY STATE
    ====================================================== */

    function drawEmpty(ctx, width, height, text) {

        ctx.fillStyle = "#66748e";
        ctx.font = "12px Inter, Arial, sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(text, width / 2, height / 2);

    }


    /* =====================================================
       TIME SERIES (real time axis, gaps for missing values)

       series:  [{ label, color, points: [{ t: ms, v: number|null }] }]
       options: { yMin, yMax, lines: [{ value, label, color }],
                  formatTime(ms) -> string, emptyText, unit }
    ====================================================== */

    const timeSeriesDraws = {};

    function drawTimeSeries(canvasId, seriesList, options = {}) {

        timeSeriesDraws[canvasId] = { seriesList, options };

        const canvas = document.getElementById(canvasId);
        const setup = prepareCanvas(canvas);

        if (!setup) {
            return;
        }

        const { ctx, width, height } = setup;

        ctx.clearRect(0, 0, width, height);

        const all = [];

        (seriesList || []).forEach(s => {
            (s.points || []).forEach(p => {
                if (p.v !== null && Number.isFinite(p.v) && Number.isFinite(p.t)) {
                    all.push(p);
                }
            });
        });

        if (!all.length) {
            drawEmpty(ctx, width, height, options.emptyText || "No data in the selected range");
            return;
        }

        const padding = { top: 16, right: 16, bottom: 26, left: 52 };
        const chartWidth = width - padding.left - padding.right;
        const chartHeight = height - padding.top - padding.bottom;

        let tMin = Math.min(...all.map(p => p.t));
        let tMax = Math.max(...all.map(p => p.t));

        if (tMax === tMin) {
            tMin -= 1000;
            tMax += 1000;
        }

        const lineValues = (options.lines || []).map(l => l.value).filter(Number.isFinite);
        let yMin = options.yMin !== undefined ? options.yMin : Math.min(...all.map(p => p.v), ...lineValues);
        let yMax = options.yMax !== undefined ? options.yMax : Math.max(...all.map(p => p.v), ...lineValues);

        if (yMax === yMin) {
            yMax += 1;
            yMin -= 1;
        }

        if (options.yMin === undefined || options.yMax === undefined) {
            const pad = (yMax - yMin) * 0.08;
            if (options.yMin === undefined) yMin -= pad;
            if (options.yMax === undefined) yMax += pad;
        }

        const x = t => padding.left + ((t - tMin) / (tMax - tMin)) * chartWidth;
        const y = v => padding.top + chartHeight - ((v - yMin) / (yMax - yMin)) * chartHeight;

        /* grid + y labels */
        ctx.strokeStyle = "#1c2536";
        ctx.lineWidth = 1;
        ctx.font = "10px Inter, Arial, sans-serif";
        ctx.fillStyle = "#66748e";
        ctx.textAlign = "right";
        ctx.textBaseline = "middle";

        for (let i = 0; i <= 4; i++) {
            const value = yMin + (i / 4) * (yMax - yMin);
            const yy = y(value);
            ctx.beginPath();
            ctx.moveTo(padding.left, yy);
            ctx.lineTo(width - padding.right, yy);
            ctx.stroke();
            ctx.fillText(
                Math.abs(value) >= 100 ? value.toFixed(0) : value.toFixed(2),
                padding.left - 6,
                yy
            );
        }

        /* x labels (real timestamps) */
        ctx.textAlign = "center";
        ctx.textBaseline = "top";

        const format = options.formatTime || (t => new Date(t).toLocaleTimeString());

        for (let i = 0; i <= 4; i++) {
            const t = tMin + (i / 4) * (tMax - tMin);
            ctx.fillText(format(t), x(t), height - padding.bottom + 8);
        }

        /* reference lines */
        (options.lines || []).forEach(line => {
            if (!Number.isFinite(line.value) || line.value < yMin || line.value > yMax) {
                return;
            }
            const yy = y(line.value);
            ctx.save();
            ctx.strokeStyle = line.color || "#ef4444";
            ctx.setLineDash([5, 4]);
            ctx.beginPath();
            ctx.moveTo(padding.left, yy);
            ctx.lineTo(width - padding.right, yy);
            ctx.stroke();
            ctx.restore();
            if (line.label) {
                ctx.fillStyle = line.color || "#ef4444";
                ctx.textAlign = "left";
                ctx.textBaseline = "bottom";
                ctx.fillText(line.label, padding.left + 4, yy - 2);
            }
        });

        /* series (break line at missing values) */
        (seriesList || []).forEach(s => {

            const points = (s.points || [])
                .filter(p => Number.isFinite(p.t))
                .sort((a, b) => a.t - b.t);

            ctx.save();
            ctx.strokeStyle = s.color || "#22c55e";
            ctx.lineWidth = 2;
            ctx.lineJoin = "round";
            ctx.beginPath();

            let drawing = false;
            let last = null;

            points.forEach(p => {
                if (p.v === null || !Number.isFinite(p.v)) {
                    drawing = false;
                    return;
                }
                const px = x(p.t);
                const py = y(p.v);
                if (drawing) {
                    ctx.lineTo(px, py);
                } else {
                    ctx.moveTo(px, py);
                    drawing = true;
                }
                last = { px, py };
            });

            ctx.stroke();

            if (last) {
                ctx.beginPath();
                ctx.arc(last.px, last.py, 3, 0, Math.PI * 2);
                ctx.fillStyle = s.color || "#22c55e";
                ctx.fill();
            }

            ctx.restore();

        });

        /* legend */
        if ((seriesList || []).length > 1) {
            let lx = padding.left + 4;
            ctx.textAlign = "left";
            ctx.textBaseline = "top";
            seriesList.forEach(s => {
                ctx.fillStyle = s.color || "#22c55e";
                ctx.fillRect(lx, padding.top - 12, 10, 3);
                ctx.fillStyle = "#93a1b8";
                ctx.fillText(s.label || "", lx + 14, padding.top - 16);
                lx += 24 + ctx.measureText(s.label || "").width;
            });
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

            Object.keys(timeSeriesDraws).forEach(id => {
                if (document.getElementById(id)) {
                    const draw = timeSeriesDraws[id];
                    drawTimeSeries(id, draw.seriesList, draw.options);
                } else {
                    delete timeSeriesDraws[id];
                }
            });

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
        drawAnomalyDonut: drawAnomalyDonutTracked,
        drawTimeSeries
    };

})();
