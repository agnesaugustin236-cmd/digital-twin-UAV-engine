/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   SESSION GATE + ROLE-AWARE SHELL

   Loaded before every other script on dashboard.html.

   - Resolves the signed-in user from GET /api/auth/me (HttpOnly
     session cookie). No session -> login.html.
   - Shows only the sidebar pages the backend lists for the role
     (me.pages). Hiding is a convenience: every endpoint is
     authorised again by the backend.
   - Supplies the CSRF token and, for Technicians / UAV Operators,
     the selected assigned engine to api.js.
   - Header: profile menu (sign out, change password), engine
     selector for scoped roles, notification badge.
========================================================= */

(function () {

    "use strict";

    const API_ROOT = "http://127.0.0.1:8000";
    const AUTH_URL = `${API_ROOT}/api/auth`;
    const ENGINE_KEY = "maleUav.selectedEngine";

    /*
     * The session cookie is SameSite=Strict for 127.0.0.1. A page
     * opened as "localhost" is a different site and would never send
     * it, so move to the matching 127.0.0.1 address first.
     */
    if (window.location.hostname === "localhost") {
        window.location.replace(
            window.location.href.replace("//localhost", "//127.0.0.1")
        );
        return;
    }

    const scriptSrc = (document.currentScript && document.currentScript.src) || "";
    const FRONTEND_ROOT = scriptSrc.replace(/js\/auth\.js.*$/, "") || "./";

    document.documentElement.classList.add("auth-pending");


    /* =====================================================
       STATE
    ====================================================== */

    let me = null;
    let redirecting = false;

    const never = new Promise(() => {});

    const domReady = new Promise(resolve => {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", resolve, { once: true });
        } else {
            resolve();
        }
    });


    /* Endpoints that need ?engine_id= for scoped roles (route_policy.py). */
    const ENGINE_QUERY_PATHS = [
        "/telemetry/latest", "/history/cycles", "/telemetry/history",
        "/telemetry/stats", "/health/transitions", "/degradation/transitions",
        "/fault/evaluation", "/events", "/reports/summary", "/reports/export.csv"
    ];

    const OPERATOR_CATEGORIES = "health,alert,fault,actual_fault,maintenance";


    /* =====================================================
       HELPERS
    ====================================================== */

    function esc(value) {
        return String(value ?? "")
            .replace(/&/g, "&amp;").replace(/</g, "&lt;")
            .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
    }

    function loginUrl(extra) {
        const here = window.location.pathname.split("/").pop() || "dashboard.html";
        const next = encodeURIComponent(here + window.location.hash);
        return `${FRONTEND_ROOT}login.html?next=${next}${extra || ""}`;
    }

    function goToLogin(extra) {
        if (redirecting) {
            return;
        }
        redirecting = true;
        window.location.replace(loginUrl(extra));
    }

    function can(permission) {
        return !!me && me.permissions.includes(permission);
    }

    function allowed(page) {
        return !!me && me.pages.includes(page);
    }

    function defaultPage() {
        if (allowed("dashboard")) {
            return "dashboard";
        }
        return "workspace";
    }

    function scoped() {
        return !!me && me.scoped;
    }

    function engines() {
        return (me && me.engines) || [];
    }

    function selectedEngine() {
        if (!scoped()) {
            return null;
        }
        const list = engines().map(e => e.engine_code);
        const stored = sessionStorage.getItem(ENGINE_KEY);
        if (stored && list.includes(stored)) {
            return stored;
        }
        return list[0] || null;
    }

    function csrf() {
        return (me && me.csrf_token) || "";
    }


    /*
     * Adds the selected engine (and, for operators, the permitted
     * event categories) to requests the backend requires them on.
     */
    function scopeUrl(url) {

        if (!scoped()) {
            return url;
        }

        let parsed;

        try {
            parsed = new URL(url, window.location.href);
        } catch (error) {
            return url;
        }

        const path = parsed.pathname.replace(/^\/api\/engine/, "");

        if (!ENGINE_QUERY_PATHS.includes(path)) {
            return url;
        }

        const engine = selectedEngine();

        if (engine && !parsed.searchParams.get("engine_id")) {
            parsed.searchParams.set("engine_id", engine);
        }

        if (me.role === "UAV_OPERATOR") {
            const isEventExport = path === "/reports/export.csv" &&
                parsed.searchParams.get("dataset") === "events";
            if ((path === "/events" || isEventExport) && !parsed.searchParams.get("category")) {
                parsed.searchParams.set("category", OPERATOR_CATEGORIES);
            }
        }

        return parsed.toString();

    }


    async function authFetch(path, options = {}) {

        const method = (options.method || "GET").toUpperCase();
        const headers = { ...(options.headers || {}) };

        if (options.body && !(options.body instanceof FormData)) {
            headers["Content-Type"] = "application/json";
        }

        if (method !== "GET" && csrf()) {
            headers["X-CSRF-Token"] = csrf();
        }

        const response = await fetch(`${AUTH_URL}${path}`, {
            ...options, method, headers, credentials: "include"
        });

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            const error = new Error(data.detail || `Request failed: ${response.status}`);
            error.status = response.status;
            throw error;
        }

        return data;

    }


    async function logout() {

        try {
            await authFetch("/logout", { method: "POST" });
        } catch (error) {
            /* Session may already be gone; the login page is still right. */
        }

        sessionStorage.removeItem(ENGINE_KEY);
        redirecting = true;
        window.location.replace(`${FRONTEND_ROOT}login.html`);

    }


    async function changePassword(currentPassword, newPassword) {

        const data = await authFetch("/change-password", {
            method: "POST",
            body: JSON.stringify({
                current_password: currentPassword,
                new_password: newPassword
            })
        });

        me = data;
        return data;

    }


    async function refreshMe() {
        me = await authFetch("/me");
        return me;
    }


    function onUnauthorized() {
        goToLogin("&expired=1");
    }


    /* =====================================================
       SIDEBAR
    ====================================================== */

    const EXTRA_PAGES = [
        { page: "tasks", icon: "☑", label: "Maintenance Tasks" },
        { page: "operations", icon: "✎", label: "Observations & Escalations" },
        { page: "notifications", icon: "✉", label: "Notifications" },
        { page: "assets", icon: "✈", label: "Fleet & Assignments" },
        { page: "users", icon: "☺", label: "Users & Roles" },
        { page: "audit", icon: "⛬", label: "Audit Log" },
        { page: "server-settings", icon: "⚒", label: "Server Settings" },
        { page: "profile", icon: "◉", label: "My Account" }
    ];


    function navButton(item) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "nav-item";
        button.dataset.page = item.page;
        button.innerHTML = `<span class="nav-icon">${esc(item.icon)}</span><span>${esc(item.label)}</span>`;
        return button;
    }


    function buildSidebar() {

        const nav = document.getElementById("mainNavigation");

        if (!nav) {
            return;
        }

        nav.querySelectorAll(".nav-item[data-page]").forEach(item => {
            item.hidden = !allowed(item.dataset.page);
        });

        if (allowed("workspace")) {
            nav.insertBefore(
                navButton({ page: "workspace", icon: "★", label: "My Workspace" }),
                nav.firstChild
            );
        }

        const extras = EXTRA_PAGES.filter(item => allowed(item.page));

        if (extras.length) {
            const heading = document.createElement("div");
            heading.className = "nav-section-label";
            heading.textContent = "Work & Administration";
            nav.appendChild(heading);
            extras.forEach(item => nav.appendChild(navButton(item)));
        }

    }


    /* =====================================================
       HEADER
    ====================================================== */

    function initials(name) {
        const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
        const text = parts.length > 1
            ? parts[0][0] + parts[parts.length - 1][0]
            : (parts[0] || "?").slice(0, 2);
        return text.toUpperCase();
    }


    function buildHeader() {

        const profile = document.getElementById("profileButton");

        if (profile) {

            profile.textContent = initials(me.user.full_name || me.user.username);
            profile.title = `${me.user.full_name || me.user.username} — ${me.role_label}`;
            profile.setAttribute("aria-haspopup", "menu");

            const menu = document.createElement("div");
            menu.className = "account-menu";
            menu.id = "accountMenu";
            menu.hidden = true;
            menu.setAttribute("role", "menu");
            menu.innerHTML = `
                <div class="account-menu-head">
                    <strong>${esc(me.user.full_name || me.user.username)}</strong>
                    <span>${esc(me.user.username)}</span>
                    <span class="account-role">${esc(me.role_label)}</span>
                </div>
                <button type="button" data-account="profile" role="menuitem">My account &amp; password</button>
                <button type="button" data-account="logout" role="menuitem">Sign out</button>
            `;

            profile.parentElement.style.position = "relative";
            profile.parentElement.appendChild(menu);

            profile.addEventListener("click", event => {
                event.stopPropagation();
                menu.hidden = !menu.hidden;
            });

            menu.addEventListener("click", event => {
                const action = event.target.closest("[data-account]")?.dataset.account;
                menu.hidden = true;
                if (action === "logout") {
                    logout();
                } else if (action === "profile") {
                    window.MALE_UAV_NAV?.navigateTo("profile");
                }
            });

            document.addEventListener("click", event => {
                if (!menu.hidden && !menu.contains(event.target)) {
                    menu.hidden = true;
                }
            });

        }

        document.getElementById("notificationButton")?.addEventListener("click", () => {
            window.MALE_UAV_NAV?.navigateTo("notifications");
        });

        document.getElementById("settingsButton")?.addEventListener("click", () => {
            window.MALE_UAV_NAV?.navigateTo(allowed("server-settings") ? "server-settings" : "settings");
        });

        if (scoped()) {
            buildEngineSelector();
        }

        updateBadge();
        setInterval(updateBadge, 30000);

    }


    function buildEngineSelector() {

        const info = document.querySelector(".system-information");
        const list = engines();

        if (!info) {
            return;
        }

        const wrapper = document.createElement("div");
        wrapper.className = "header-info scope-engine";

        if (!list.length) {
            wrapper.innerHTML = `<span>Assigned engine</span><strong class="muted-text">None assigned</strong>`;
        } else {
            const current = selectedEngine();
            wrapper.innerHTML = `
                <span>Assigned engine</span>
                <select id="scopeEngineSelect" class="trend-selector" aria-label="Assigned engine">
                    ${list.map(e => `
                        <option value="${esc(e.engine_code)}" ${e.engine_code === current ? "selected" : ""}>
                            ${esc(e.engine_code)}${e.uav_code ? ` (${esc(e.uav_code)})` : ""}
                        </option>`).join("")}
                </select>
            `;
            wrapper.querySelector("select").addEventListener("change", event => {
                sessionStorage.setItem(ENGINE_KEY, event.target.value);
                window.location.reload();
            });
        }

        info.insertBefore(wrapper, info.firstChild);

    }


    async function updateBadge() {

        const badge = document.querySelector(".notification-badge");

        if (!badge || !can("notifications.read")) {
            return;
        }

        try {

            const response = await fetch(`${API_ROOT}/api/engine/notifications?limit=1`, {
                credentials: "include"
            });

            if (response.status === 401) {
                onUnauthorized();
                return;
            }

            const data = await response.json();
            const count = (Number(data.unread) || 0) + ((data.monitoring_alerts || []).length);

            badge.textContent = String(count);
            badge.style.display = count ? "" : "none";
            badge.title = `${data.unread || 0} unread notification(s), ` +
                `${(data.monitoring_alerts || []).length} active monitoring alert(s)`;

        } catch (error) {
            /* Connection problems are surfaced by app.js. */
        }

    }


    /* =====================================================
       PAGE GUARD
    ====================================================== */

    function installGuard() {

        const dashboard = window.MALE_UAV_DASHBOARD;
        const nav = window.MALE_UAV_NAV;

        if (!dashboard) {
            return;
        }

        const renderPage = dashboard.renderPage;
        const render = dashboard.render;

        dashboard.renderPage = function (page) {

            if (!allowed(page)) {
                page = defaultPage();
                if (window.location.hash !== `#${page}`) {
                    history.replaceState({ page }, "", `#${page}`);
                }
                nav?.updateSidebar(page);
                nav?.updatePageTitle(page);
            }

            return renderPage.call(dashboard, page);

        };

        dashboard.render = function () {

            const current = nav?.getCurrentPage?.();

            if (current && current !== "dashboard") {
                return dashboard.renderPage(current);
            }

            if (!allowed("dashboard")) {
                return dashboard.renderPage(defaultPage());
            }

            return render.apply(dashboard, arguments);

        };

    }


    /* =====================================================
       START
    ====================================================== */

    function showUnavailable(error) {

        domReady.then(() => {

            document.documentElement.classList.remove("auth-pending");

            const box = document.createElement("div");
            box.className = "auth-unavailable";
            box.innerHTML = `
                <strong>Cannot reach the backend.</strong>
                <p>${esc(error.message)}</p>
                <p>Start FastAPI on <code>${esc(API_ROOT)}</code> and open this page from
                   <code>http://127.0.0.1:5500/</code>.</p>
                <button type="button" class="primary-button">Retry</button>
            `;
            box.querySelector("button").addEventListener("click", () => window.location.reload());
            document.body.innerHTML = "";
            document.body.appendChild(box);

        });

    }


    const ready = (async () => {

        let response;

        try {
            response = await fetch(`${AUTH_URL}/me`, { credentials: "include" });
        } catch (error) {
            showUnavailable(error);
            return never;
        }

        if (response.status === 401) {
            goToLogin();
            return never;
        }

        if (!response.ok) {
            showUnavailable(new Error(`GET /api/auth/me failed: ${response.status}`));
            return never;
        }

        me = await response.json();

        if (me.user.must_change_password) {
            goToLogin("&change=1");
            return never;
        }

        await domReady;

        document.body.dataset.role = me.role;
        buildSidebar();
        buildHeader();
        installGuard();

        document.documentElement.classList.remove("auth-pending");

        return me;

    })();


    /* =====================================================
       PUBLIC
    ====================================================== */

    window.MALE_UAV_AUTH = {
        API_ROOT,
        ready,
        me: () => me,
        can,
        allowed,
        defaultPage,
        scoped,
        engines,
        selectedEngine,
        csrf,
        scopeUrl,
        logout,
        changePassword,
        refreshMe,
        onUnauthorized,
        updateBadge,
        ownsBadge: true
    };

})();
