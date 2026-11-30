"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const { webcrypto } = require("node:crypto");

const source = fs.readFileSync("app/auth.js", "utf8");
const origin = "https://d11bawc37ppd80.cloudfront.net";
const key = "alph.pkce.transaction";

function browser() {
    const storage = new Map();
    const redirects = [];
    const requests = [];
    let now = Date.now();
    let response = {
        access_token: "test-access-token",
        token_type: "Bearer",
        expires_in: 3600
    };

    const location = {
        origin,
        href: origin + "/",
        assign: url => redirects.push(url),
        replace: url => redirects.push(url)
    };

    const context = vm.createContext({
        window: {},
        location,
        crypto: webcrypto,
        TextEncoder,
        Uint8Array,
        URL,
        URLSearchParams,
        AbortSignal,
        btoa,
        Date: { now: () => now },
        sessionStorage: {
            setItem: (k, v) => storage.set(k, v),
            getItem: k => storage.get(k) ?? null,
            removeItem: k => storage.delete(k)
        },
        history: {
            replaceState: (_, __, path) => {
                location.href = origin + path;
            }
        },
        fetch: async (url, options) => {
            requests.push({ url: String(url), options });
            return {
                ok: true,
                json: async () => response
            };
        }
    });

    vm.runInContext(source, context);

    return {
        auth: context.window.ALPHAuth,
        storage,
        redirects,
        requests,
        location,
        advance: ms => { now += ms; },
        setResponse: value => { response = value; }
    };
}

async function callback(b, stateOverride) {
    await b.auth.login();
    const transaction = JSON.parse(b.storage.get(key));

    b.location.href = origin + "/?" +
        new URLSearchParams({
            code: "test-code",
            state: stateOverride ?? transaction.state
        });

    return transaction;
}

test("Initial session is unauthenticated", async () => {
    const b = browser();
    assert.equal(await b.auth.initialize(), false);
    assert.equal(b.auth.getAccessToken(), null);
    assert.equal(b.requests.length, 0);
});

test("PKCE uses SHA-256 and random verifier", async () => {
    const b = browser();
    await b.auth.login();

    const tx = JSON.parse(b.storage.get(key));
    const url = new URL(b.redirects[0]);

    assert.match(tx.verifier, /^[A-Za-z0-9_-]{43}$/);
    assert.match(tx.state, /^[A-Za-z0-9_-]{43}$/);
    assert.notEqual(tx.verifier, tx.state);

    const digest = await webcrypto.subtle.digest(
        "SHA-256", new TextEncoder().encode(tx.verifier)
    );

    assert.equal(
        url.searchParams.get("code_challenge"),
        Buffer.from(digest).toString("base64url")
    );

    assert.equal(
        url.searchParams.get("code_challenge_method"),
        "S256"
    );
    assert.equal(url.searchParams.get("state"), tx.state);
    assert.equal(url.searchParams.has("client_secret"), false);
});

test("Valid callback exchanges authorization code", async () => {
    const b = browser();
    const tx = await callback(b);

    assert.equal(await b.auth.initialize(), true);
    assert.equal(b.auth.isAuthenticated(), true);
    assert.equal(b.auth.getAccessToken(), "test-access-token");
    assert.equal(b.storage.size, 0);
    assert.equal(b.location.href, origin + "/");
    assert.equal(b.requests.length, 1);
    assert.equal(
        b.requests[0].options.body.get("code_verifier"),
        tx.verifier
    );
});

test("Incorrect state rejects callback", async () => {
    const b = browser();
    await callback(b, "invalid-state");

    await assert.rejects(b.auth.initialize());
    assert.equal(b.requests.length, 0);
    assert.equal(b.storage.size, 0);
});

test("Missing transaction rejects callback", async () => {
    const b = browser();
    await callback(b);
    b.storage.clear();

    await assert.rejects(b.auth.initialize());
    assert.equal(b.requests.length, 0);
});

test("Expired PKCE transaction is rejected", async () => {
    const b = browser();
    await callback(b);
    b.advance(600001);

    await assert.rejects(b.auth.initialize());
    assert.equal(b.requests.length, 0);
});

test("Consumed transaction cannot be replayed", async () => {
    const b = browser();
    await callback(b);
    const original = b.location.href;

    await b.auth.initialize();
    b.location.href = original;

    await assert.rejects(b.auth.initialize());
    assert.equal(b.requests.length, 1);
});

test("Invalid token response is rejected", async () => {
    const b = browser();
    await callback(b);
    b.setResponse({ access_token: "invalid" });

    await assert.rejects(b.auth.initialize());
    assert.equal(b.auth.getAccessToken(), null);
});

test("Access token expires with safety buffer", async () => {
    const b = browser();
    await callback(b);
    await b.auth.initialize();

    b.advance(3570001);

    assert.equal(b.auth.isAuthenticated(), false);
    assert.equal(b.auth.getAccessToken(), null);
});

test("Logout clears token and redirects to Cognito", async () => {
    const b = browser();
    await callback(b);
    await b.auth.initialize();

    b.auth.logout();

    assert.equal(b.auth.getAccessToken(), null);
    assert.equal(b.storage.size, 0);

    const url = new URL(b.redirects.at(-1));
    assert.equal(url.pathname, "/logout");
    assert.equal(
        url.searchParams.get("logout_uri"), origin + "/"
    );
});
