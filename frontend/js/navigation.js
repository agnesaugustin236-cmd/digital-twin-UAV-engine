/* =========================================================
   MALE UAV ENGINE DIGITAL TWIN
   NAVIGATION CONTROLLER
========================================================= */

(function () {

    "use strict";


    /* =====================================================
       STATE
    ====================================================== */

    let currentPage =
        "dashboard";


    let initialized =
        false;


    /* =====================================================
       PAGE DEFINITIONS
    ====================================================== */

    const pages = {

        dashboard: {
            title:
                "Dashboard Overview"
        },

        telemetry: {
            title:
                "Live Telemetry"
        },

        health: {
            title:
                "Engine Health"
        },

        anomaly: {
            title:
                "Anomaly Detection"
        },

        fault: {
            title:
                "Fault Prediction"
        },

        degradation: {
            title:
                "Degradation Tracking"
        },

        rul: {
            title:
                "RUL Estimation"
        },

        cyber: {
            title:
                "Cyber Security"
        },

        maintenance: {
            title:
                "Maintenance Advisory"
        },

        alerts: {
            title:
                "Alerts"
        },

        reports: {
            title:
                "Reports"
        },

        settings: {
            title:
                "Settings"
        },

        /* Role-based pages (shown per role by auth.js). */

        workspace: {
            title:
                "My Workspace"
        },

        tasks: {
            title:
                "Maintenance Tasks"
        },

        operations: {
            title:
                "Observations & Escalations"
        },

        notifications: {
            title:
                "Notifications"
        },

        assets: {
            title:
                "Fleet & Assignments"
        },

        users: {
            title:
                "Users & Roles"
        },

        audit: {
            title:
                "Audit Log"
        },

        "server-settings": {
            title:
                "Server Settings"
        },

        profile: {
            title:
                "My Account"
        }

    };


    /* =====================================================
       PAGE ALIASES
    ====================================================== */

    const aliases = {

        home:
            "dashboard",

        live:
            "telemetry",

        engine:
            "health",

        "engine-health":
            "health",

        "anomaly-detection":
            "anomaly",

        "fault-prediction":
            "fault",

        "degradation-tracking":
            "degradation",

        "rul-estimation":
            "rul",

        "cyber-security":
            "cyber",

        "maintenance-advisory":
            "maintenance"

    };


    /* =====================================================
       NORMALIZE PAGE
    ====================================================== */

    function normalizePage(
        page
    ) {

        if (
            !page
        ) {

            return "dashboard";

        }


        const normalized =
            String(page)
                .trim()
                .toLowerCase()
                .replace(
                    /\s+/g,
                    "-"
                );


        if (
            aliases[normalized]
        ) {

            return aliases[
                normalized
            ];

        }


        if (
            pages[normalized]
        ) {

            return normalized;

        }


        return "dashboard";

    }


    /* =====================================================
       UPDATE SIDEBAR
    ====================================================== */

    function updateSidebar(
        page
    ) {

        const normalizedPage =
            normalizePage(
                page
            );


        /*
         * Support several common navigation
         * class/data attribute styles.
         */

        const navigationItems =
            document.querySelectorAll(
                "[data-page], " +
                "[data-nav], " +
                "[data-route], " +
                ".nav-item, " +
                ".sidebar-item"
            );


        navigationItems.forEach(
            item => {

                const itemPage =
                    normalizePage(
                        item.dataset.page ||
                        item.dataset.nav ||
                        item.dataset.route ||
                        item.getAttribute(
                            "href"
                        )?.replace(
                            "#",
                            ""
                        )
                    );


                item.classList.toggle(
                    "active",
                    itemPage ===
                    normalizedPage
                );

            }
        );

    }


    /* =====================================================
       UPDATE PAGE TITLE
    ====================================================== */

    function updatePageTitle(
        page
    ) {

        const normalizedPage =
            normalizePage(
                page
            );


        const pageData =
            pages[
                normalizedPage
            ];


        if (
            !pageData
        ) {

            return;

        }


        const titleElements =
            document.querySelectorAll(
                "[data-page-title]"
            );


        titleElements.forEach(
            element => {

                element.textContent =
                    pageData.title;

            }
        );

    }


    /* =====================================================
       NAVIGATE
    ====================================================== */

    function navigateTo(
        page
    ) {

        const normalizedPage =
            normalizePage(
                page
            );


        currentPage =
            normalizedPage;


        /*
         * Update browser hash without
         * reloading the application.
         */

        if (
            window.location.hash !==
            `#${normalizedPage}`
        ) {

            history.pushState(
                {
                    page:
                        normalizedPage
                },
                "",
                `#${normalizedPage}`
            );

        }


        updateSidebar(
            normalizedPage
        );


        updatePageTitle(
            normalizedPage
        );


        /*
         * Let dashboard.js render the
         * selected module.
         */

        if (
            window.MALE_UAV_DASHBOARD
        ) {

            window.MALE_UAV_DASHBOARD
                .renderPage(
                    normalizedPage
                );

        }


        /*
         * Close mobile sidebar after
         * selecting a navigation item.
         */

        closeMobileSidebar();


        /*
         * Scroll the page back to top.
         */

        window.scrollTo(
            {
                top:
                    0,

                behavior:
                    "smooth"
            }
        );


        /*
         * Notify other frontend modules.
         */

        document.dispatchEvent(
            new CustomEvent(
                "maleUavNavigation",
                {
                    detail: {
                        page:
                            normalizedPage
                    }
                }
            )
        );

    }


    /* =====================================================
       HASH NAVIGATION
    ====================================================== */

    function loadHashPage() {

        const hash =
            window.location.hash
                .replace(
                    "#",
                    ""
                );


        const page =
            normalizePage(
                hash ||
                "dashboard"
            );


        currentPage =
            page;


        updateSidebar(
            page
        );


        updatePageTitle(
            page
        );


        if (
            window.MALE_UAV_DASHBOARD
        ) {

            window.MALE_UAV_DASHBOARD
                .renderPage(
                    page
                );

        }

    }


    /* =====================================================
       CLICK HANDLER
    ====================================================== */

    function handleNavigationClick(
        event
    ) {

        const target =
            event.target.closest(
                "[data-page], " +
                "[data-nav], " +
                "[data-route], " +
                ".nav-item, " +
                ".sidebar-item"
            );


        if (
            !target
        ) {

            return;

        }


        /*
         * Do not intercept buttons that
         * explicitly perform another action.
         */

        if (
            target.hasAttribute(
                "data-no-navigation"
            )
        ) {

            return;

        }


        let page =
            target.dataset.page ||
            target.dataset.nav ||
            target.dataset.route;


        /*
         * If an href exists, use the hash
         * portion as the page.
         */

        if (
            !page
        ) {

            const href =
                target.getAttribute(
                    "href"
                );


            if (
                href &&
                href.startsWith(
                    "#"
                )
            ) {

                page =
                    href.substring(
                        1
                    );

            }

        }


        if (
            !page
        ) {

            return;

        }


        event.preventDefault();


        navigateTo(
            page
        );

    }


    /* =====================================================
       BROWSER BACK / FORWARD
    ====================================================== */

    function handlePopState() {

        loadHashPage();

    }


    /* =====================================================
       MOBILE SIDEBAR
    ====================================================== */

    function openMobileSidebar() {

        const sidebar =
            document.querySelector(
                ".sidebar"
            );


        const overlay =
            document.querySelector(
                ".sidebar-overlay"
            );


        sidebar?.classList.add(
            "mobile-open"
        );


        sidebar?.classList.add(
            "open"
        );


        overlay?.classList.add(
            "active"
        );


        document.body.classList.add(
            "sidebar-open"
        );

    }


    function closeMobileSidebar() {

        const sidebar =
            document.querySelector(
                ".sidebar"
            );


        const overlay =
            document.querySelector(
                ".sidebar-overlay"
            );


        sidebar?.classList.remove(
            "mobile-open"
        );


        sidebar?.classList.remove(
            "open"
        );


        overlay?.classList.remove(
            "active"
        );


        document.body.classList.remove(
            "sidebar-open"
        );

    }


    function toggleMobileSidebar() {

        const sidebar =
            document.querySelector(
                ".sidebar"
            );


        if (
            sidebar?.classList.contains(
                "mobile-open"
            ) ||
            sidebar?.classList.contains(
                "open"
            )
        ) {

            closeMobileSidebar();

        } else {

            openMobileSidebar();

        }

    }


    /* =====================================================
       SIDEBAR BUTTON
    ====================================================== */

    function initializeSidebarToggle() {

        const selectors = [

            "#sidebarToggle",

            "#menuToggle",

            ".menu-toggle",

            ".sidebar-toggle",

            "[data-sidebar-toggle]"

        ];


        selectors.forEach(
            selector => {

                document
                    .querySelectorAll(
                        selector
                    )
                    .forEach(
                        button => {

                            button.addEventListener(
                                "click",
                                event => {

                                    event.preventDefault();

                                    event.stopPropagation();

                                    toggleMobileSidebar();

                                }
                            );

                        }
                    );

            }
        );

    }


    /* =====================================================
       OVERLAY
    ====================================================== */

    function initializeOverlay() {

        document
            .querySelectorAll(
                ".sidebar-overlay"
            )
            .forEach(
                overlay => {

                    overlay.addEventListener(
                        "click",
                        () => {

                            closeMobileSidebar();

                        }
                    );

                }
            );

    }


    /* =====================================================
       ESCAPE KEY
    ====================================================== */

    function initializeKeyboard() {

        document.addEventListener(
            "keydown",
            event => {

                if (
                    event.key ===
                    "Escape"
                ) {

                    closeMobileSidebar();

                }

            }
        );

    }


    /* =====================================================
       SIDEBAR COLLAPSE
    ====================================================== */

    function initializeCollapseButton() {

        const selectors = [

            "#sidebarCollapse",

            ".sidebar-collapse",

            "[data-sidebar-collapse]"

        ];


        selectors.forEach(
            selector => {

                document
                    .querySelectorAll(
                        selector
                    )
                    .forEach(
                        button => {

                            button.addEventListener(
                                "click",
                                event => {

                                    event.preventDefault();

                                    const sidebar =
                                        document.querySelector(
                                            ".sidebar"
                                        );


                                    sidebar?.classList.toggle(
                                        "collapsed"
                                    );


                                    document.body.classList.toggle(
                                        "sidebar-collapsed"
                                    );

                                }
                            );

                        }
                    );

            }
        );

    }


    /* =====================================================
       INITIALIZE NAVIGATION
    ====================================================== */

    function initialize() {

        if (
            initialized
        ) {

            loadHashPage();

            return;

        }


        initialized =
            true;


        /*
         * Global navigation click listener.
         */

        document.addEventListener(
            "click",
            handleNavigationClick
        );


        /*
         * Browser navigation.
         */

        window.addEventListener(
            "popstate",
            handlePopState
        );


        window.addEventListener(
            "hashchange",
            handlePopState
        );


        initializeSidebarToggle();

        initializeOverlay();

        initializeKeyboard();

        initializeCollapseButton();


        /*
         * Load the current hash.
         */

        loadHashPage();

    }


    /* =====================================================
       GET CURRENT PAGE
    ====================================================== */

    function getCurrentPage() {

        return currentPage;

    }


    /* =====================================================
       PUBLIC API
    ====================================================== */

    window.MALE_UAV_NAV = {

        initialize,

        navigateTo,

        getCurrentPage,

        openMobileSidebar,

        closeMobileSidebar,

        toggleMobileSidebar,

        updateSidebar,

        updatePageTitle

    };


})();