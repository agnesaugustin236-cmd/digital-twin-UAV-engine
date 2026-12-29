
(() => {
  const API_BASE = "http://127.0.0.1:8000";
  const TELEMETRY_URL = `${API_BASE}/api/engine/telemetry/latest`;
  const REFRESH_INTERVAL = 2000;

  const FAULT_HISTORY_KEY = "male_uav_ar_fault_history";
  const MAX_HISTORY_EVENTS = 100;

  const el = (id) => document.getElementById(id);

  let pollingTimer = null;
  let isFetching = false;

  // --------------------------------------------------
  // TELEMETRY DISPLAY
  // --------------------------------------------------

  function show(id, value) {
    const node = el(id);

    if (!node) return;

    node.textContent =
      value === undefined || value === null || value === ""
        ? "--"
        : String(value);
  }

  function setStatus(message, isConnected) {
    const node = el("telemetry-status");

    if (!node) return;

    node.textContent = message;
    node.classList.toggle("muted", !isConnected);
  }

  // --------------------------------------------------
  // FAULT HISTORY STORAGE
  // --------------------------------------------------

  function getFaultHistory() {
    try {
      const saved = JSON.parse(
        localStorage.getItem(FAULT_HISTORY_KEY) || "[]"
      );

      if (!Array.isArray(saved)) return [];

      const history = [];
      const eventMap = new Map();

      saved.forEach((event) => {
        const startTime = event.start_time || event.timestamp;
        const endTime = event.end_time || event.timestamp;

        if (
          !event.fault ||
          !startTime ||
          !endTime ||
          Number.isNaN(Date.parse(startTime)) ||
          Number.isNaN(Date.parse(endTime))
        ) {
          return;
        }

        const normalized = {
          engine_id: event.engine_id || "Unknown",
          mission_id: event.mission_id || "Unknown",
          fault: event.fault,
          start_time: startTime,
          end_time: endTime,
          last_timestamp: event.last_timestamp || endTime,
          is_active: event.is_active === true
        };

        // Merge only duplicate records with the same start timestamp.
        // Separate occurrences of the same fault remain separate.
        const key = [
          normalized.engine_id,
          normalized.mission_id,
          normalized.fault,
          normalized.start_time
        ].join("|");

        const existing = eventMap.get(key);

        if (!existing) {
          eventMap.set(key, normalized);
          history.push(normalized);
        } else {
          if (
            Date.parse(normalized.end_time) >
            Date.parse(existing.end_time)
          ) {
            existing.end_time = normalized.end_time;
          }

          if (
            Date.parse(normalized.last_timestamp) >
            Date.parse(existing.last_timestamp)
          ) {
            existing.last_timestamp = normalized.last_timestamp;
          }

          if (normalized.is_active) {
            existing.is_active = true;
          }
        }
      });

      return history;
    } catch (error) {
      console.error("[MALE UAV AR] History read error:", error);
      return [];
    }
  }

  function saveFaultHistory(history) {
    try {
      localStorage.setItem(
        FAULT_HISTORY_KEY,
        JSON.stringify(history.slice(0, MAX_HISTORY_EVENTS))
      );
    } catch (error) {
      console.error("[MALE UAV AR] History save error:", error);
    }
  }

  // --------------------------------------------------
  // FAULT RECORDING AND RECOVERY
  // --------------------------------------------------

  function recordFaultEvent(telemetry, fault) {
    const timestamp = telemetry.timestamp;

    // Use only timestamps received from the backend.
    if (
      !timestamp ||
      Number.isNaN(Date.parse(timestamp))
    ) {
      return;
    }

    const engineId = telemetry.engine_id || "Unknown";
    const missionId = telemetry.mission_id || "Unknown";

    const history = getFaultHistory();

    const activeIndex = history.findIndex((event) =>
      event.engine_id === engineId &&
      event.mission_id === missionId &&
      event.is_active === true
    );

    const activeEvent =
      activeIndex >= 0 ? history[activeIndex] : null;

    const isNormal =
      !fault ||
      String(fault).trim().toLowerCase() === "normal";

    // STEP 1: Backend confirms recovery.
    if (isNormal) {
      if (activeEvent) {
        // Do not close an event using an older timestamp.
        if (
          Date.parse(timestamp) >=
          Date.parse(activeEvent.start_time)
        ) {
          activeEvent.end_time = timestamp;
          activeEvent.last_timestamp = timestamp;
          activeEvent.is_active = false;

          saveFaultHistory(history);
          renderFaultHistory();
        }
      }

      return;
    }

    const faultName = String(fault).trim();

    // Ignore repeated polling of the same telemetry record.
    if (
      activeEvent &&
      activeEvent.fault === faultName &&
      activeEvent.last_timestamp === timestamp
    ) {
      return;
    }

    // STEP 2: Same fault continues.
    if (activeEvent && activeEvent.fault === faultName) {
      if (
        Date.parse(timestamp) >
        Date.parse(activeEvent.end_time)
      ) {
        activeEvent.end_time = timestamp;
      }

      activeEvent.last_timestamp = timestamp;

      saveFaultHistory(history);
      renderFaultHistory();

      return;
    }

    // STEP 3: A different fault starts.
    // Close the previous fault using the new fault's timestamp.
    if (activeEvent) {
      if (
        Date.parse(timestamp) >=
        Date.parse(activeEvent.start_time)
      ) {
        activeEvent.end_time = timestamp;
      }

      activeEvent.last_timestamp = timestamp;
      activeEvent.is_active = false;
    }

    // Create a new event.
    history.unshift({
      engine_id: engineId,
      mission_id: missionId,
      fault: faultName,
      start_time: timestamp,
      end_time: timestamp,
      last_timestamp: timestamp,
      is_active: true
    });

    saveFaultHistory(history);
    renderFaultHistory();
  }

  // --------------------------------------------------
  // DATE AND TIME FORMATTING
  // --------------------------------------------------

  function formatTime(timestamp) {
    return new Date(timestamp).toLocaleTimeString("en-IN", {
      timeZone: "Asia/Kolkata",
      hour: "2-digit",
      minute: "2-digit",
      hour12: true
    });
  }

  function formatDate(timestamp) {
    return new Date(timestamp).toLocaleDateString("en-IN", {
      timeZone: "Asia/Kolkata",
      day: "2-digit",
      month: "short",
      year: "numeric"
    });
  }

  // --------------------------------------------------
  // RENDER FAULT HISTORY
  // --------------------------------------------------

  function renderFaultHistory() {
    const list = el("fault-history-list");
    const count = el("fault-history-count");

    if (!list || !count) return;

    const history = getFaultHistory();

    count.textContent = `${history.length} EVENTS`;
    list.replaceChildren();

    if (history.length === 0) {
      const empty = document.createElement("div");

      empty.className = "alert-message neutral";
      empty.textContent =
        "No fault events have been recorded yet.";

      list.appendChild(empty);
      return;
    }

    history.forEach((event) => {
      const card = document.createElement("div");
      card.className = "fault-history-item";

      const details = document.createElement("div");
      details.className = "fault-history-details";

      const faultName = document.createElement("strong");
      faultName.textContent = `Fault: ${event.fault}`;

      const engineInfo = document.createElement("p");
      engineInfo.textContent =
        `Engine ID: ${event.engine_id}`;

      const missionInfo = document.createElement("p");
      missionInfo.textContent =
        `Mission ID: ${event.mission_id}`;

      const timeInfo = document.createElement("p");

      if (event.is_active) {
        timeInfo.textContent =
          `Started: ${formatDate(event.start_time)}, ${formatTime(event.start_time)} – Ongoing`;
      } else if (
        Date.parse(event.start_time) ===
        Date.parse(event.end_time)
      ) {
        timeInfo.textContent =
          `Detected: ${formatDate(event.start_time)}, ${formatTime(event.start_time)} (recovery time unavailable)`;
      } else {
        const startDate = formatDate(event.start_time);
        const endDate = formatDate(event.end_time);

        if (startDate === endDate) {
          timeInfo.textContent =
            `Duration: ${formatTime(event.start_time)} – ${formatTime(event.end_time)} (${startDate})`;
        } else {
          timeInfo.textContent =
            `Duration: ${startDate}, ${formatTime(event.start_time)} – ${endDate}, ${formatTime(event.end_time)}`;
        }
      }

      details.append(
        faultName,
        engineInfo,
        missionInfo,
        timeInfo
      );

      card.appendChild(details);
      list.appendChild(card);
    });
  }

  // --------------------------------------------------
  // DETERMINE BACKEND FAULT STATUS
  // --------------------------------------------------

  function getReportedFault(telemetry, analysis) {
    const candidates = [
      analysis.predicted_fault,
      analysis.fault,
      telemetry.fault_label,
      telemetry.operating_condition
    ];

    for (const candidate of candidates) {
      if (
        candidate !== undefined &&
        candidate !== null &&
        String(candidate).trim() !== ""
      ) {
        return String(candidate).trim();
      }
    }

    return null;
  }

  // --------------------------------------------------
  // UPDATE TELEMETRY AND ALERTS
  // --------------------------------------------------

  function update(telemetry = {}, analysis = {}) {
    show("rpm-value", telemetry.rpm);
    show("egt-value", telemetry.egt);
    show("oil-value", telemetry.oil_pressure);
    show("vibration-value", telemetry.vibration);

    setStatus("BACKEND DATA RECEIVED", true);

    const fault = getReportedFault(telemetry, analysis);

    const anomaly =
      analysis.is_anomaly === true ||
      analysis.anomaly === true;

    const hasFault =
      fault &&
      fault.toLowerCase() !== "normal";

    recordFaultEvent(
      telemetry,
      hasFault ? fault : "normal"
    );

    const box = el("alert-message");
    const label = el("alert-status");

    if (box) {
      if (anomaly || hasFault) {
        box.textContent = anomaly
          ? `Anomaly detected${hasFault ? ": " + fault : "."}`
          : `Fault reported: ${fault}`;

        box.className = "alert-message error";

        if (label) {
          label.textContent = "ALERT";
        }
      } else {
        box.textContent =
          "No fault indicated by the received telemetry.";

        box.className = "alert-message ok";

        if (label) {
          label.textContent = "NO FAULT REPORTED";
        }
      }
    }

    window.MALE_UAV_AR_ENGINE3D?.setTelemetry(telemetry);
  }

  // --------------------------------------------------
  // FETCH LATEST BACKEND TELEMETRY
  // --------------------------------------------------

  async function fetchLatestTelemetry() {
    if (isFetching) return;

    isFetching = true;

    try {
      const response = await fetch(TELEMETRY_URL, {
        method: "GET",
        headers: {
          Accept: "application/json"
        },
        cache: "no-store",
        /* Send the dashboard sign-in session (HttpOnly cookie). */
        credentials: "include"
      });

      if (response.status === 404) {
        setStatus("NO TELEMETRY RECORD", false);
        return;
      }

      if (response.status === 401 || response.status === 403) {
        setStatus(response.status === 401 ? "SIGN IN ON THE DASHBOARD" : "NOT PERMITTED FOR YOUR ROLE", false);
        return;
      }

      if (!response.ok) {
        throw new Error(`Backend HTTP error: ${response.status}`);
      }

      const result = await response.json();

      if (!result.success || !result.telemetry) {
        setStatus("NO TELEMETRY DATA", false);
        return;
      }

      update(result.telemetry);

    } catch (error) {
      console.error(
        "[MALE UAV AR] Telemetry fetch failed:",
        error
      );

      setStatus("BACKEND CONNECTION ERROR", false);

    } finally {
      isFetching = false;
    }
  }

  // --------------------------------------------------
  // START AND STOP POLLING
  // --------------------------------------------------

  function startPolling() {
    if (pollingTimer !== null) return;

    renderFaultHistory();

    fetchLatestTelemetry();

    pollingTimer = window.setInterval(
      fetchLatestTelemetry,
      REFRESH_INTERVAL
    );
  }

  function stopPolling() {
    if (pollingTimer !== null) {
      window.clearInterval(pollingTimer);
      pollingTimer = null;
    }
  }

  // --------------------------------------------------
  // PUBLIC AR TELEMETRY INTERFACE
  // --------------------------------------------------

  window.MALE_UAV_AR_TELEMETRY = {
    update,
    fetchLatestTelemetry,
    startPolling,
    stopPolling,
    renderFaultHistory
  };

  window.addEventListener(
    "male-uav-telemetry-update",
    (event) => {
      const data = event.detail || {};

      update(
        data.telemetry || {},
        data.analysis || {}
      );
    }
  );

  window.addEventListener(
    "male-uav-ar-telemetry",
    (event) => {
      const telemetry = event.detail?.telemetry || {};

      if (Object.keys(telemetry).length) {
        update(telemetry);
      }
    }
  );

  // --------------------------------------------------
  // INITIALIZE
  // --------------------------------------------------

  if (document.readyState === "loading") {
    document.addEventListener(
      "DOMContentLoaded",
      startPolling,
      { once: true }
    );
  } else {
    startPolling();
  }

  window.addEventListener("beforeunload", stopPolling);

})();
