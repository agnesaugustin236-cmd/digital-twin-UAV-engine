/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   SIGN-IN PAGE

   POST /api/auth/login sets an HttpOnly session cookie; this
   script never sees or stores the session token. A required
   password change is completed here before the dashboard opens.
========================================================= */

(function () {

    "use strict";

    const AUTH_URL = "http://127.0.0.1:8000/api/auth";

    if (window.location.hostname === "localhost") {
        window.location.replace(window.location.href.replace("//localhost", "//127.0.0.1"));
        return;
    }

    const params = new URLSearchParams(window.location.search);

    let csrfToken = "";


    function $(id) {
        return document.getElementById(id);
    }


    function show(element, text) {
        element.textContent = text;
        element.hidden = !text;
    }


    /* Only same-folder pages are accepted as a return target. */
    function nextPage() {
        const next = params.get("next") || "";
        return /^[A-Za-z0-9_-]+\.html(#[A-Za-z0-9_-]*)?$/.test(next) ? next : "dashboard.html";
    }


    async function call(path, body) {

        const headers = { "Content-Type": "application/json" };

        if (csrfToken) {
            headers["X-CSRF-Token"] = csrfToken;
        }

        const response = await fetch(`${AUTH_URL}${path}`, {
            method: body === undefined ? "GET" : "POST",
            headers,
            credentials: "include",
            body: body === undefined ? undefined : JSON.stringify(body)
        });

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            const error = new Error(data.detail || `Request failed (${response.status}).`);
            error.status = response.status;
            throw error;
        }

        return data;

    }


    function showChange() {
        $("loginForm").hidden = true;
        $("changeForm").hidden = false;
        $("changeCurrent").focus();
    }


    function proceed(me) {
        if (me.user && me.user.must_change_password) {
            csrfToken = me.csrf_token || "";
            showChange();
            return;
        }
        window.location.replace(nextPage());
    }


    async function onLogin(event) {

        event.preventDefault();

        const username = $("loginUsername").value.trim();
        const password = $("loginPassword").value;

        if (!username || !password) {
            show($("loginError"), "Enter your username and password.");
            return;
        }

        $("loginSubmit").disabled = true;
        show($("loginError"), "");

        try {

            const me = await call("/login", { username, password });
            $("loginPassword").value = "";
            proceed(me);

        } catch (error) {

            show(
                $("loginError"),
                error.status ? error.message : "Cannot reach the backend at 127.0.0.1:8000."
            );

        } finally {

            $("loginSubmit").disabled = false;

        }

    }


    async function onChange(event) {

        event.preventDefault();

        const current = $("changeCurrent").value;
        const next = $("changeNew").value;

        if (next !== $("changeRepeat").value) {
            show($("changeError"), "The new passwords do not match.");
            return;
        }

        $("changeSubmit").disabled = true;
        show($("changeError"), "");

        try {

            await call("/change-password", { current_password: current, new_password: next });
            window.location.replace(nextPage());

        } catch (error) {

            show($("changeError"), error.message);

        } finally {

            $("changeSubmit").disabled = false;

        }

    }


    async function onCancel() {
        try {
            await call("/logout", {});
        } catch (error) {
            /* already signed out */
        }
        window.location.replace("login.html");
    }


    document.addEventListener("DOMContentLoaded", async () => {

        $("loginForm").addEventListener("submit", onLogin);
        $("changeForm").addEventListener("submit", onChange);
        $("changeCancel").addEventListener("click", onCancel);

        if (params.get("expired")) {
            show($("loginNotice"), "Your session ended. Please sign in again.");
        }

        /* Already signed in (or mid password change)? */
        try {
            const me = await call("/me");
            proceed(me);
            return;
        } catch (error) {
            if (!error.status) {
                show($("loginError"), "Cannot reach the backend at 127.0.0.1:8000.");
            }
        }

        $("loginUsername").focus();

    });

})();
