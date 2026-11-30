import base64
import getpass
import hashlib
import hmac
import json
import secrets
import subprocess
import time
import urllib.parse
import urllib.request
import urllib.error

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

START = time.monotonic()
RESULTS = []
ERRORS = []
EXPECTED = 6


def check(name, actual, expected):
    passed = actual == expected
    RESULTS.append((name, passed))
    print(
        f"[{'PASS' if passed else 'FAIL'}] {name}: "
        f"HTTP {actual}, expected {expected}"
    )


def request(url, headers=None, data=None):
    req = urllib.request.Request(
        url, headers=headers or {}, data=data
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def authenticate(domain, client, callback, scopes):
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(32)

    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).decode().rstrip("=")

    params = {
        "client_id": client,
        "response_type": "code",
        "redirect_uri": callback,
        "scope": scopes,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
        "state": state,
    }

    print("\n=== COGNITO AUTHENTICATION REQUIRED ===")
    print("Requested scopes:", scopes)
    print(domain + "/oauth2/authorize?"
          + urllib.parse.urlencode(params))

    print("\nOpen URL in Chrome and sign in.")
    print("Copy the redirected browser address.")
    print("Paste it into the hidden prompt.")

    returned = urllib.parse.urlsplit(
        getpass.getpass("Paste callback URL: ").strip()
    )
    expected = urllib.parse.urlsplit(callback)

    if (
        returned.scheme,
        returned.netloc,
        returned.path,
    ) != (
        expected.scheme,
        expected.netloc,
        expected.path,
    ):
        raise RuntimeError("Callback destination mismatch")

    query = urllib.parse.parse_qs(returned.query)

    if not hmac.compare_digest(
        query.get("state", [""])[0], state
    ):
        raise RuntimeError("OAuth state mismatch")

    code = query.get("code", [""])[0]

    if not code:
        raise RuntimeError("Authorization code missing")

    form = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": client,
        "code": code,
        "redirect_uri": callback,
        "code_verifier": verifier,
    }).encode()

    status, body = request(
        domain + "/oauth2/token",
        headers={
            "Content-Type":
                "application/x-www-form-urlencoded"
        },
        data=form,
    )

    if status != 200:
        raise RuntimeError(f"Token exchange HTTP {status}")

    tokens = json.loads(body)

    if not tokens.get("access_token"):
        raise RuntimeError("Access token missing")

    print("[PASS] Token exchange successful")
    return tokens


def claims(token):
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def bearer_request(url, token):
    return request(
        url,
        headers={"Authorization": f"Bearer {token}"}
    )[0]


def tamper_signature(token):
    header, payload, signature = token.split(".")

    replacement = "A" if signature[0] != "A" else "B"
    signature = replacement + signature[1:]

    return ".".join((header, payload, signature))


def main():
    print("[INFO] Loading Terraform outputs...")

    raw = subprocess.check_output(
        ["terraform", "-chdir=terraform", "output", "-json"],
        text=True,
        timeout=30,
    )

    outputs = json.loads(raw)

    def output(name):
        return str(outputs[name]["value"]).strip()

    domain = output("cognito_domain_url")
    client = output("cognito_client_id")
    callback = output("cognito_callback_url")
    scope = output("cognito_api_scope")
    browser_api = output("dashboard_browser_api_url")
    iam_api = output("dashboard_api_url").rstrip("/")
    region = output("aws_region")

    browser_url = browser_api + "?period=24h"
    iam_url = iam_api + "/api/dashboard?period=24h"

    print("[PASS] Terraform outputs loaded")

    print("\n=== SESSION 1: AUTHORIZED TOKEN ===")

    tokens = authenticate(
        domain, client, callback,
        f"openid email {scope}"
    )

    access = tokens["access_token"]
    identity = tokens["id_token"]

    if scope not in claims(access).get("scope", "").split():
        raise RuntimeError("Required scope missing")

    check(
        "Valid access token",
        bearer_request(browser_url, access),
        200,
    )

    check(
        "ID token rejected",
        bearer_request(browser_url, identity),
        403,
    )

    check(
        "Tampered signature rejected",
        bearer_request(browser_url, tamper_signature(access)),
        401,
    )

    del tokens, access, identity

    print("\n=== SESSION 2: INSUFFICIENT SCOPE ===")

    tokens = authenticate(
        domain, client, callback, "openid email"
    )

    access = tokens["access_token"]

    if scope in claims(access).get("scope", "").split():
        raise RuntimeError("Unexpected API scope in token")

    check(
        "Insufficient scope rejected",
        bearer_request(browser_url, access),
        403,
    )

    del tokens, access

    print("\n=== AWS IAM REGRESSION ===")

    session = boto3.Session(
        profile_name="alph-cloud-monitor",
        region_name=region,
    )

    credentials = session.get_credentials().get_frozen_credentials()

    signed = AWSRequest(method="GET", url=iam_url)
    SigV4Auth(credentials, "execute-api", region).add_auth(signed)

    check(
        "Signed IAM request",
        request(iam_url, headers=dict(signed.headers))[0],
        200,
    )

    check(
        "Unsigned IAM request rejected",
        request(iam_url)[0],
        403,
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        ERRORS.append("Test cancelled")
    except Exception as exc:
        ERRORS.append(f"Execution stopped: {type(exc).__name__}")

    passed = sum(ok for _, ok in RESULTS)
    failed = len(RESULTS) - passed

    success = (
        passed == EXPECTED
        and failed == 0
        and not ERRORS
    )

    print("\n============================================")
    print(" FINAL VERIFICATION OVERVIEW")
    print("============================================")
    print("Expected tests :", EXPECTED)
    print("Executed tests :", len(RESULTS))
    print("Passed         :", passed)
    print("Failed         :", failed)
    print("Not executed   :", EXPECTED - len(RESULTS))
    print(f"Duration       : {time.monotonic()-START:.2f}s")
    print("Tokens saved   : No")
    print("Tokens printed : No")
    print("FAILED CHECK DETAILS")

    for name, ok in RESULTS:
        if not ok:
            print(name)

    for error in ERRORS:
        print(error)

    if not failed and not ERRORS:
        print("None")

    print("Overall status :", "PASS" if success else "FAIL")
    print("============================================")

    raise SystemExit(0 if success else 1)
