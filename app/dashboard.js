"use strict";

let selectedPeriod = "24h";
let loading = false;
let authReady = false;
let accessDenied = false;

const localMode = (
    location.protocol === "http:" &&
    ["localhost", "127.0.0.1"].includes(location.hostname) &&
    location.port === "8080"
);

function canRefresh() {
    return authReady && !accessDenied &&
        (localMode || ALPHAuth.isAuthenticated());
}

function updateAuthUI(message = "") {
    const signedIn = !localMode && ALPHAuth.isAuthenticated();

    $("auth-controls").hidden = localMode;
    $("login-button").hidden = signedIn;
    $("logout-button").hidden = !signedIn;

    setText("auth-status", message ||
        (signedIn ? "Signed in" : "Sign in required"));

    $("refresh-button").disabled = !canRefresh() || loading;

    document.querySelectorAll("[data-period]")
        .forEach(button => {
            button.disabled = !canRefresh() || loading;
        });
}

function hideDashboardData() {
    document.querySelectorAll("main > :not(header)")
        .forEach(element => element.hidden = true);
}

function showDashboardData() {
    document.querySelectorAll("main > :not(header)")
        .forEach(element => element.hidden = false);
}

async function beginLogin() {
    try {
        hideDashboardData();
        $("login-button").disabled = true;
        updateAuthUI("Redirecting to sign in...");
        await ALPHAuth.login();
    } catch {
        $("login-button").disabled = false;
        updateAuthUI("Unable to sign in. Please retry.");
    }
}

const $ = id => document.getElementById(id);

function setText(id, value) {
    $(id).textContent = value ?? "--";
}

function formatMs(value) {
    return value == null
        ? "--"
        : `${Number(value).toFixed(2)} ms`;
}

function formatPercent(value) {
    return value == null
        ? "--"
        : `${Number(value).toFixed(2)}%`;
}

function formatDate(value) {
    return value
        ? new Date(value).toLocaleString()
        : "--";
}

async function fetchJSON(path) {
    const headers = {};

    if (!localMode) {
        const token = ALPHAuth.getAccessToken();

        if (!token) {
            const error = new Error("Authentication required");
            error.status = 401;
            throw error;
        }

        headers.Authorization = `Bearer ${token}`;
    }

    const response = await fetch(path, {
        headers,
        cache: "no-store",
        credentials: "omit",
        redirect: "error",
        signal: AbortSignal.timeout(30000)
    });

    if (!response.ok) {
        const error = new Error(`HTTP ${response.status}`);
        error.status = response.status;
        throw error;
    }

    return response.json();
}

function renderStatus(data) {
    const status = $("connection-status");

    const colors = {
        UP: "green",
        DOWN: "red",
        UNKNOWN: "yellow"
    };

    status.className =
        `status ${colors[data.status] || "yellow"}`;

    status.textContent = data.stale
        ? "● UNKNOWN — STALE DATA"
        : `● ${data.status}`;

    setText("http-status", data.status_code);
    setText("latest-response",
        formatMs(data.response_time_ms));
}

function renderSummary(data) {
    setText("availability",
        formatPercent(data.uptime_percentage));

    $("availability").className =
        "metric-value " +
        (data.uptime_percentage == null
            ? "yellow"
            : data.uptime_percentage === 100
                ? "green"
                : "yellow");

    setText("average-response",
        formatMs(data.average_response_ms));

    setText("minimum-response",
        formatMs(data.minimum_response_ms));

    setText("maximum-response",
        formatMs(data.maximum_response_ms));

    setText("total-checks", data.total_checks);
    setText("failed-checks", data.failed_checks);

    $("failed-checks").className =
        "metric-value " +
        (data.failed_checks > 0 ? "red" : "green");

    setText("coverage-percentage",
        formatPercent(data.monitoring_coverage_percentage));

    const coverage = Math.max(
        0,
        Math.min(100, data.monitoring_coverage_percentage)
    );

    $("coverage-bar").style.width = `${coverage}%`;

    setText(
        "coverage-details",
        `${data.occupied_monitoring_windows} / ` +
        `${data.expected_checks} monitoring windows`
    );
}

function renderHistory(data) {
    const body = $("history-body");

    body.replaceChildren();

    const records = [...data.history]
        .reverse()
        .slice(0, 15);

    if (!records.length) {
        const row = body.insertRow();
        const cell = row.insertCell();

        cell.colSpan = 4;
        cell.textContent = "No monitoring records";
        return;
    }

    for (const record of records) {
        const row = body.insertRow();

        row.insertCell().textContent =
            formatDate(record.timestamp);

        const status = row.insertCell();

        status.textContent = record.status;
        status.className =
            record.status === "UP" ? "green" : "red";

        row.insertCell().textContent =
            record.status_code ?? "--";

        row.insertCell().textContent =
            formatMs(record.response_time_ms);
    }
}


function renderChart(data) {
    const container = $("response-chart");
    container.replaceChildren();

    const records = data.buckets.filter(
        bucket => bucket.average_response_ms != null
    );

    if (!records.length) {
        container.textContent =
            "No successful response time records";
        return;
    }

    const NS = "http://www.w3.org/2000/svg";
    const width = 1000;
    const height = 280;
    const left = 70;
    const right = 25;
    const top = 20;
    const bottom = 40;

    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;

    const periodDays = {
        "24h": 1,
        "7d": 7,
        "30d": 30
    };

    const end = Date.now();
    const start = end -
        periodDays[data.period] * 86400000;

    const duration = end - start;

    const maxValue = Math.max(
        100,
        Math.ceil(
            Math.max(...records.map(
                record => Number(record.maximum_response_ms)
            )) / 100
        ) * 100
    );

    const svg = document.createElementNS(NS, "svg");

    svg.setAttribute(
        "viewBox", `0 0 ${width} ${height}`
    );
    svg.setAttribute("width", "100%");
    svg.setAttribute("role", "img");
    svg.setAttribute(
        "aria-label",
        "Aggregated response time history"
    );

    function element(name, attributes, text) {
        const node = document.createElementNS(NS, name);

        for (const [key, value] of Object.entries(attributes)) {
            node.setAttribute(key, value);
        }

        if (text != null) {
            node.textContent = text;
        }

        svg.appendChild(node);
        return node;
    }

    const yPosition = value =>
        top + plotHeight -
        Number(value) / maxValue * plotHeight;

    for (let i = 0; i <= 4; i++) {
        const value = maxValue * (1 - i / 4);
        const y = yPosition(value);

        element("line", {
            x1: left,
            x2: width - right,
            y1: y,
            y2: y,
            stroke: "#334155",
            "stroke-dasharray": "4 4"
        });

        element("text", {
            x: left - 10,
            y: y + 4,
            fill: "#94a3b8",
            "font-size": 12,
            "text-anchor": "end"
        }, `${Math.round(value)} ms`);
    }

    for (const record of records) {
        const timestamp =
            new Date(record.timestamp).getTime();

        const x = left + Math.max(
            0, Math.min(1, (timestamp - start) / duration)
        ) * plotWidth;

        const minY = yPosition(record.minimum_response_ms);
        const maxY = yPosition(record.maximum_response_ms);
        const avgY = yPosition(record.average_response_ms);

        element("line", {
            x1: x,
            x2: x,
            y1: minY,
            y2: maxY,
            stroke: "#38bdf8",
            "stroke-width": 2,
            opacity: 0.45
        });

        const point = element("circle", {
            cx: x,
            cy: avgY,
            r: 3,
            fill: "#38bdf8"
        });

        const tooltip =
            document.createElementNS(NS, "title");

        tooltip.textContent = [
            formatDate(record.timestamp),
            `Average: ${formatMs(record.average_response_ms)}`,
            `Minimum: ${formatMs(record.minimum_response_ms)}`,
            `Maximum: ${formatMs(record.maximum_response_ms)}`,
            `Successful: ${record.successful_checks}`,
            `Failed: ${record.failed_checks}`
        ].join("\n");

        point.appendChild(tooltip);
    }

    element("text", {
        x: left,
        y: height - 10,
        fill: "#94a3b8",
        "font-size": 12
    }, formatDate(start));

    element("text", {
        x: width - right,
        y: height - 10,
        fill: "#94a3b8",
        "font-size": 12,
        "text-anchor": "end"
    }, formatDate(end));

    container.appendChild(svg);

    const note = document.createElement("p");
    note.className = "muted";

    note.textContent =
        `${records.length} successful latency buckets | ` +
        `${data.interval_minutes}-minute intervals | ` +
        `${data.total_records} monitoring records`;

    container.appendChild(note);
}

async function refreshDashboard() {
    if (loading || !authReady || accessDenied) return;

    if (!localMode && !ALPHAuth.isAuthenticated()) {
        hideDashboardData();
        await beginLogin();
        return;
    }

    loading = true;

    const period = selectedPeriod;

    $("refresh-button").disabled = true;
    $("refresh-button").textContent = "Refreshing...";

    document.querySelectorAll("[data-period]")
        .forEach(button => button.disabled = true);

    try {
        const data = await fetchJSON(
            `${localMode ? "/api/dashboard" :
                "/browser/api/dashboard"}?period=${period}`
        );

        if (!canRefresh()) return;

        const { status, summary, history, chart } = data;
        showDashboardData();

        renderStatus(status);
        renderSummary(summary);
        renderHistory(history);
        renderChart(chart);

        setText(
            "last-updated",
            `Last updated: ${new Date().toLocaleString()}`
        );

    } catch (error) {
        if (!localMode && error.status === 401) {
            ALPHAuth.clearToken();
            hideDashboardData();
            $("login-button").disabled = false;
            setText("connection-status", "Session rejected");
            return;
        }

        if (!localMode && error.status === 403) {
            accessDenied = true;
            hideDashboardData();
            updateAuthUI("Access denied. Sign out and retry.");
            return;
        }

        console.error("Dashboard refresh failed:", error.message);

        $("connection-status").className =
            "status red";

        setText(
            "connection-status",
            "● API CONNECTION ERROR"
        );

        setText(
            "last-updated",
            "Refresh failed — displayed data may be outdated"
        );

    } finally {
        loading = false;

        $("refresh-button").textContent = "Refresh";

        if (accessDenied) {
            updateAuthUI("Access denied. Sign out and retry.");
        } else {
            updateAuthUI();
        }
    }
}

document.querySelectorAll("[data-period]")
    .forEach(button => {
        button.addEventListener("click", () => {
            selectedPeriod = button.dataset.period;

            document.querySelectorAll("[data-period]")
                .forEach(item => {
                    item.classList.remove("active");
                    item.setAttribute("aria-pressed", "false");
                });

            button.classList.add("active");
            button.setAttribute("aria-pressed", "true");

            refreshDashboard();
        });
    });

$("refresh-button").addEventListener(
    "click", refreshDashboard
);

$("login-button").addEventListener("click", beginLogin);

$("logout-button").addEventListener("click", () => {
    authReady = false;
    hideDashboardData();
    ALPHAuth.logout();
});

async function initializeDashboard() {
    if (localMode) {
        authReady = true;
        updateAuthUI();
        await refreshDashboard();
        return;
    }

    hideDashboardData();

    try {
        const authenticated = await ALPHAuth.initialize();
        authReady = true;
        updateAuthUI();

        if (authenticated) {
            await refreshDashboard();
        } else {
            setText("connection-status", "Sign in required");
        }
    } catch {
        authReady = true;
        updateAuthUI("Authentication failed. Please sign in again.");
    }
}

initializeDashboard();

setInterval(() => {
    if (!document.hidden && authReady && !accessDenied &&
        (localMode || ALPHAuth.isAuthenticated())) {
        refreshDashboard();
    } else if (!localMode && authReady && !accessDenied &&
               $("logout-button").hidden === false) {
        hideDashboardData();
        ALPHAuth.clearToken();
        beginLogin();
    }
}, 60000);
