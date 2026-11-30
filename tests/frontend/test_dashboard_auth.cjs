"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");

const source = fs.readFileSync(
    "app/dashboard.js", "utf8"
);

function browser() {
    const elements = new Map();
    const panels = [{ hidden: false }];
    const requests = [];
    let authenticated = false;
    let loginCalls = 0;
    let status = 401;
    let interval;

    function element(id) {
        if (!elements.has(id)) {
            elements.set(id, {
                hidden: false,
                disabled: false,
                textContent: "",
                className: "",
                addEventListener() {}
            });
        }
        return elements.get(id);
    }

    const auth = {
        initialize: async () => false,
        isAuthenticated: () => authenticated,
        getAccessToken: () =>
            authenticated ? "test-token" : null,
        clearToken: () => { authenticated = false; },
        login: async () => { loginCalls++; },
        logout: () => { authenticated = false; }
    };

    const context = vm.createContext({
        ALPHAuth: auth,
        location: {
            protocol: "https:",
            hostname: "d11bawc37ppd80.cloudfront.net",
            port: ""
        },
        document: {
            hidden: false,
            getElementById: element,
            querySelectorAll: selector =>
                selector === "main > :not(header)"
                    ? panels : []
        },
        console: { error() {} },
        AbortSignal,
        setInterval: callback => {
            interval = callback;
        },
        fetch: async (path, options) => {
            requests.push({ path, options });
            return { ok: false, status };
        }
    });

    vm.runInContext(source, context);

    return {
        element,
        panels,
        requests,
        auth,
        loginCalls: () => loginCalls,
        setAuthenticated: value => {
            authenticated = value;
        },
        setStatus: value => { status = value; },
        refresh: () =>
            vm.runInContext("refreshDashboard()", context),
        tick: () => interval()
    };
}

async function ready() {
    const b = browser();
    await new Promise(resolve => setImmediate(resolve));
    return b;
}

test("Unauthenticated initialization hides data", async () => {
    const b = await ready();

    assert.equal(b.panels[0].hidden, true);
    assert.equal(b.requests.length, 0);
    assert.equal(b.element("login-button").hidden, false);
});

test("Hosted API uses bearer access token", async () => {
    const b = await ready();
    b.setAuthenticated(true);

    await b.refresh();

    assert.equal(b.requests.length, 1);
    assert.equal(
        b.requests[0].path,
        "/browser/api/dashboard?period=24h"
    );
    assert.equal(
        b.requests[0].options.headers.Authorization,
        "Bearer test-token"
    );
    assert.equal(
        b.requests[0].options.cache, "no-store"
    );
});

test("HTTP 401 clears token and hides data", async () => {
    const b = await ready();
    b.setAuthenticated(true);

    await b.refresh();

    assert.equal(b.auth.isAuthenticated(), false);
    assert.equal(b.panels[0].hidden, true);
    assert.equal(b.element("login-button").hidden, false);
    assert.equal(b.element("login-button").disabled, false);
});

test("HTTP 401 does not trigger redirect loop", async () => {
    const b = await ready();
    b.setAuthenticated(true);

    await b.refresh();
    b.tick();
    b.tick();

    assert.equal(b.loginCalls(), 0);
    assert.equal(b.requests.length, 1);
});

test("HTTP 403 hides data and blocks refresh", async () => {
    const b = await ready();
    b.setAuthenticated(true);
    b.setStatus(403);

    await b.refresh();
    await b.refresh();
    b.tick();

    assert.equal(b.panels[0].hidden, true);
    assert.equal(b.requests.length, 1);
    assert.equal(b.loginCalls(), 0);
    assert.equal(
        b.element("refresh-button").disabled, true
    );
    assert.match(
        b.element("auth-status").textContent,
        /Access denied/
    );
});

test("Expired session triggers reauthorization", async () => {
    const b = await ready();

    b.element("logout-button").hidden = false;
    b.setAuthenticated(false);

    b.tick();
    await new Promise(resolve => setImmediate(resolve));

    assert.equal(b.panels[0].hidden, true);
    assert.equal(b.loginCalls(), 1);
    assert.equal(b.requests.length, 0);
});
