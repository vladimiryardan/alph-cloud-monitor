"use strict";

window.ALPHAuth = (() => {
    const config = Object.freeze({
        domain: "https://alph-cloud-monitor-dev-789655958476.auth.ap-northeast-1.amazoncognito.com",
        clientId: "3m6bflicoum0tutkbelo3cvcfa",
        redirectUri: "https://d11bawc37ppd80.cloudfront.net/",
        scope: "openid email alph-monitor/read"
    });

    const transactionKey = "alph.pkce.transaction";
    const transactionLifetime = 600000;

    let accessToken = null;
    let expiresAt = 0;
    let redirecting = false;

    function base64url(bytes) {
        return btoa(String.fromCharCode(...bytes))
            .replace(/\+/g, "-")
            .replace(/\//g, "_")
            .replace(/=+$/, "");
    }

    function randomValue() {
        return base64url(
            crypto.getRandomValues(new Uint8Array(32))
        );
    }

    async function createChallenge(verifier) {
        const digest = await crypto.subtle.digest(
            "SHA-256",
            new TextEncoder().encode(verifier)
        );

        return base64url(new Uint8Array(digest));
    }

    function clearToken() {
        accessToken = null;
        expiresAt = 0;
    }

    function isAuthenticated() {
        return Boolean(
            accessToken && Date.now() < expiresAt
        );
    }

    function getAccessToken() {
        if (!isAuthenticated()) {
            clearToken();
            return null;
        }

        return accessToken;
    }

    async function login() {
        if (redirecting) return;

        redirecting = true;

        try {
            if (location.origin !==
                new URL(config.redirectUri).origin) {
                throw new Error("Invalid authentication origin");
            }

            const verifier = randomValue();
            const state = randomValue();
            const challenge = await createChallenge(verifier);

            sessionStorage.setItem(
                transactionKey,
                JSON.stringify({
                    verifier,
                    state,
                    createdAt: Date.now()
                })
            );

            const url = new URL(
                "/oauth2/authorize", config.domain
            );

            url.search = new URLSearchParams({
                response_type: "code",
                client_id: config.clientId,
                redirect_uri: config.redirectUri,
                scope: config.scope,
                state,
                code_challenge: challenge,
                code_challenge_method: "S256"
            });

            location.assign(url.toString());

        } catch (error) {
            redirecting = false;
            sessionStorage.removeItem(transactionKey);
            throw error;
        }
    }

    async function initialize() {
        const url = new URL(location.href);
        const code = url.searchParams.get("code");
        const state = url.searchParams.get("state");
        const error = url.searchParams.get("error");

        if (!code && !error && !state) {
            return false;
        }

        const raw = sessionStorage.getItem(transactionKey);
        sessionStorage.removeItem(transactionKey);

        history.replaceState(null, "", url.pathname);

        if (error) {
            throw new Error("Authentication was unsuccessful");
        }

        if (!code || !state || !raw) {
            throw new Error("Invalid authentication callback");
        }

        const transaction = JSON.parse(raw);
        const age = Date.now() - transaction.createdAt;

        if (
            state !== transaction.state ||
            !Number.isFinite(age) ||
            age < 0 ||
            age > transactionLifetime ||
            !/^[A-Za-z0-9_-]{43}$/.test(transaction.verifier)
        ) {
            throw new Error("Invalid or expired PKCE transaction");
        }

        const response = await fetch(
            new URL("/oauth2/token", config.domain),
            {
                method: "POST",
                headers: {
                    "Content-Type":
                        "application/x-www-form-urlencoded"
                },
                body: new URLSearchParams({
                    grant_type: "authorization_code",
                    client_id: config.clientId,
                    redirect_uri: config.redirectUri,
                    code,
                    code_verifier: transaction.verifier
                }),
                cache: "no-store",
                credentials: "omit",
                redirect: "error",
                signal: AbortSignal.timeout(30000)
            }
        );

        if (!response.ok) {
            throw new Error("Token exchange failed");
        }

        const tokens = await response.json();
        const lifetime = Number(tokens.expires_in);

        if (
            typeof tokens.access_token !== "string" ||
            !tokens.access_token ||
            String(tokens.token_type).toLowerCase() !== "bearer" ||
            !Number.isFinite(lifetime) ||
            lifetime <= 30
        ) {
            throw new Error("Invalid token response");
        }

        accessToken = tokens.access_token;
        expiresAt = Date.now() + (lifetime - 30) * 1000;

        return true;
    }

    function logout() {
        clearToken();
        sessionStorage.removeItem(transactionKey);

        const url = new URL("/logout", config.domain);

        url.search = new URLSearchParams({
            client_id: config.clientId,
            logout_uri: config.redirectUri
        });

        location.replace(url.toString());
    }

    return Object.freeze({
        initialize,
        login,
        logout,
        clearToken,
        isAuthenticated,
        getAccessToken
    });
})();
