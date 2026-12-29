/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   CYBER SECURITY MODULE (sidebar: Cyber Security)

   Data: findings of the backend rule-based telemetry
   integrity monitor (category=cyber events) and its rule
   configuration (GET /config). A finding means "telemetry
   integrity suspicious", not a confirmed attack.

   The "simulate attack" control posts the latest real
   telemetry to POST /simulate/cyber, which applies one of the
   project's existing AttackScenarios. Such events are labelled
   "backend cyber-attack simulation".
========================================================= */

(function () {

    "use strict";

    const C = window.MALE_UAV_MODULE_CORE;


    C.createModule({

        name: "cyber",

        ui: { range: "all", status: "all", lastSimulation: null },

        async load(ui) {

            const start = C.rangeStart(ui.range);

            const [events, config, attacks] = await Promise.all([
                C.get("/events", { category: "cyber", status: ui.status, start, limit: 500 }),
                C.getConfig().catch(() => null),
                C.get("/simulate/cyber/attacks").catch(() => ({ attacks: [] }))
            ]);

            return {
                events: events.events,
                monitor: config ? config.integrity_monitor : null,
                attacks: attacks.attacks
            };

        },

        view(data, ui) {

            const open = data.events.filter(e => e.is_active);
            const unresolved = data.events.filter(e =>
                !["RESOLVED", "FALSE_POSITIVE"].includes(e.resolution_status));
            const last = data.events[0];

            const kpis = [
                C.kpi("Active findings", C.esc(open.length), "condition still observed"),
                C.kpi("Awaiting investigation", C.esc(unresolved.length), "not resolved / false positive"),
                C.kpi("Events in range", C.esc(data.events.length), ""),
                C.kpi("Last detection", last ? C.esc(C.fmtTime(last.start_time)) : "--",
                    last ? C.esc(C.fmtLabel(last.type)) : "no findings recorded")
            ].join("");

            const actions = event => {
                const buttons = [];
                if (event.resolution_status !== "INVESTIGATING") {
                    buttons.push(C.actionButton(event.event_id, "investigate", "Investigate"));
                }
                if (event.resolution_status !== "RESOLVED") {
                    buttons.push(C.actionButton(event.event_id, "resolve", "Resolve"));
                }
                if (event.resolution_status !== "FALSE_POSITIVE") {
                    buttons.push(C.actionButton(event.event_id, "false_positive", "False positive"));
                }
                return buttons.join(" ");
            };

            const table = C.eventTable(data.events, {
                typeLabel: "Event type",
                startLabel: "Detected at",
                endLabel: "Condition cleared",
                extraColumns: [
                    { label: "Affected component / sensor", render: e => `${C.esc((e.details || {}).affected_component || "--")}<br><span class="muted-text">${C.esc(C.fmtLabel((e.details || {}).sensor))}</span>` },
                    { label: "Source", render: e => C.esc((e.details || {}).detection_source || "--") },
                    { label: "Investigation", render: e => `${C.statusBadge(e.resolution_status || "OPEN")}${e.resolution_updated_at ? `<br><span class="muted-text">${C.esc(C.fmtTime(e.resolution_updated_at))}</span>` : ""}${e.note ? `<br><span class="muted-text">${C.esc(e.note)}</span>` : ""}` }
                ],
                actions,
                emptyText: "No integrity findings recorded."
            });

            const rules = data.monitor ? C.table([
                { label: "Sensor", render: r => C.esc(C.fmtLabel(r[0])) },
                { label: "Plausible min", render: r => C.fmtNum(r[1].min, 1) },
                { label: "Plausible max", render: r => C.fmtNum(r[1].max, 1) }
            ], Object.entries(data.monitor.implausible_limits || {})) : "";

            const simulation = ui.lastSimulation
                ? `<p class="mod-note">Last simulation (${C.esc(C.fmtTime(ui.lastSimulation.processed_at))}):
                   ${C.esc(C.fmtLabel(ui.lastSimulation.attack_type))} manipulated
                   ${C.esc((ui.lastSimulation.manipulated_fields || []).join(", ") || "no fields")}</p>`
                : "";

            return `
                <div class="mod-toolbar">
                    ${C.rangeSelect("cyRange", ui.range)}
                    <label class="mod-field"><span>Status</span>
                        <select id="cyStatus" class="trend-selector">
                            ${["all", "active", "closed"].map(s => `<option value="${s}" ${s === ui.status ? "selected" : ""}>${s}</option>`).join("")}
                        </select>
                    </label>
                </div>

                <div class="mod-kpis">${kpis}</div>

                ${C.section("Security event history", table, "",
                    "Detection, last-observed and cleared times are backend processing times. Investigation status is set by the operator; the time of each operator action is recorded.")}

                <div class="mod-grid-2">
                    ${C.section("Integrity monitor rules",
                        `<ul class="mod-list">
                            <li><strong>implausible value</strong>: sensor outside physical plausibility limits (table)</li>
                            <li><strong>stuck sensor</strong>: identical value for ${C.esc(data.monitor ? data.monitor.stuck_window_records : "N")} consecutive records</li>
                            <li><strong>timestamp regression / duplicate</strong>: record timestamp earlier than or equal to the previous one (replay or reordering)</li>
                            <li><strong>future timestamp</strong>: more than ${C.esc(data.monitor ? data.monitor.future_tolerance_seconds : "--")} s ahead of backend time</li>
                        </ul>${rules}`, "",
                        "Rule-based checks, not a trained model.")}
                    ${C.section("Attack simulation (testing)",
                        `<p class="mod-text">Applies an existing project attack scenario to the latest processed telemetry and runs it through the Digital Twin pipeline. The record is labelled as simulated.</p>
                         <div class="mod-toolbar">
                            <select id="cyAttack" class="trend-selector">
                                ${data.attacks.map(a => `<option value="${C.esc(a)}">${C.esc(C.fmtLabel(a))}</option>`).join("")}
                            </select>
                            <button type="button" class="primary-button" id="cySimulate">Run simulation</button>
                         </div>
                         ${simulation}`)}
                </div>
            `;

        },

        afterRender(body, data, ui, reload) {

            body.querySelector("#cyRange")?.addEventListener("change", event => {
                ui.range = event.target.value;
                reload(true);
            });

            body.querySelector("#cyStatus")?.addEventListener("change", event => {
                ui.status = event.target.value;
                reload(true);
            });

            body.querySelector("#cySimulate")?.addEventListener("click", async event => {

                const telemetry = C.state().telemetry;

                if (!telemetry) {
                    window.alert("No processed telemetry is available yet.");
                    return;
                }

                event.target.disabled = true;

                try {

                    const result = await C.post("/simulate/cyber", {
                        telemetry,
                        attack_type: body.querySelector("#cyAttack").value
                    });

                    ui.lastSimulation = result;
                    await reload(true);

                } catch (error) {

                    event.target.disabled = false;
                    window.alert(`Simulation failed: ${error.message}`);

                }

            });

            C.bindEventActions(body, reload);

        }

    });

})();
