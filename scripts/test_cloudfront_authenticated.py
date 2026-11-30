"""Authenticated CloudFront integration acceptance tests."""

import json
import os
import subprocess
import time
import urllib.error
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

from test_authenticated_security import (
    authenticate,
    claims,
    tamper_signature,
)

EXPECTED_TESTS = 11
RESULTS = []


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Prevent authorization headers following redirects."""

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        return None


def request(url, token=None, headers=None):
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")

    request_headers = dict(headers or {})

    if token is not None:
        request_headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(
        url,
        headers=request_headers,
        method="GET",
    )

    opener = urllib.request.build_opener(NoRedirect())

    try:
        with opener.open(req, timeout=30) as response:
            return (
                response.status,
                response.read(),
                dict(response.headers.items()),
            )
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), dict(exc.headers.items())


def check(test_id, name, condition, detail=""):
    passed = bool(condition)
    RESULTS.append((test_id, name, passed, detail))

    print(
        f"[{'PASS' if passed else 'FAIL'}] "
        f"{test_id} {name}: {detail}",
        flush=True,
    )


def load_outputs():
    raw = subprocess.check_output(
        ["terraform", "-chdir=terraform", "output", "-json"],
        text=True,
        timeout=60,
    )

    outputs = json.loads(raw)

    return {
        name: value["value"]
        for name, value in outputs.items()
    }


def valid_dashboard(body, period):
    try:
        data = json.loads(body)

        return (
            data["website"] == "https://atticladderph.com"
            and data["period"] == period
            and data["summary"]["period"] == period
            and all(
                key in data
                for key in ("status", "summary", "history", "chart")
            )
        )
    except (ValueError, KeyError, TypeError):
        return False


def cache_safe(headers):
    headers = {
        key.lower(): value
        for key, value in headers.items()
    }

    directives = {
        item.strip().lower()
        for item in headers.get("cache-control", "").split(",")
    }

    age = headers.get("age", "0")
    cache = headers.get("x-cache", "").lower()

    return (
        "no-store" in directives
        and age == "0"
        and "miss from cloudfront" in cache
    )


def signed_iam_request(url, region):
    session = boto3.Session(
        profile_name=os.environ["AWS_PROFILE"],
        region_name=region,
    )

    credentials = session.get_credentials()
    if credentials is None:
        raise RuntimeError("AWS credentials unavailable")

    signed = AWSRequest(method="GET", url=url)

    SigV4Auth(
        credentials.get_frozen_credentials(),
        "execute-api",
        region,
    ).add_auth(signed)

    return request(url, headers=dict(signed.headers))


def main():
    outputs = load_outputs()

    domain = outputs["cognito_domain_url"]
    client = outputs["cognito_client_id"]
    callback = outputs["cognito_callback_url"]
    scope = outputs["cognito_api_scope"]
    issuer = outputs["cognito_issuer_url"]
    region = outputs["aws_region"]

    cdn = outputs["cloudfront_dashboard_url"].rstrip("/")
    iam = outputs["dashboard_api_url"].rstrip("/")

    if cdn != "https://d11bawc37ppd80.cloudfront.net":
        raise RuntimeError("Unexpected CloudFront destination")

    if iam != (
        "https://mxtcde4qs5.execute-api."
        "ap-northeast-1.amazonaws.com"
    ):
        raise RuntimeError("Unexpected IAM API destination")

    if callback != cdn + "/":
        raise RuntimeError("Unexpected Cognito callback")

    endpoint = cdn + "/browser/api/dashboard"
    url24 = endpoint + "?period=24h"

    print("[PASS] Terraform outputs verified")

    tokens = authenticate(
        domain,
        client,
        callback,
        f"openid email {scope}",
    )

    access = tokens["access_token"]
    identity = tokens["id_token"]

    decoded = claims(access)

    if not (
        decoded.get("token_use") == "access"
        and decoded.get("iss") == issuer
        and decoded.get("client_id") == client
        and scope in decoded.get("scope", "").split()
        and decoded.get("exp", 0) > time.time()
    ):
        raise RuntimeError("Unexpected access token claims")

    print("[PASS] Access token claims verified")

    successful_headers = []

    for number, period in enumerate(("24h", "7d", "30d"), 1):
        status, body, headers = request(
            endpoint + "?period=" + period,
            token=access,
        )

        valid = valid_dashboard(body, period)

        check(
            f"AUTH-{number:02d}",
            f"Authenticated {period} dashboard",
            status == 200 and valid,
            f"HTTP {status}; valid payload={valid}",
        )

        if status == 200:
            successful_headers.append(headers)

    status, _, _ = request(url24, token=identity)
    check(
        "AUTH-04", "ID token rejected",
        status == 403, f"HTTP {status}",
    )

    status, _, _ = request(
        url24, token=tamper_signature(access)
    )
    check(
        "AUTH-05", "Tampered token rejected",
        status == 401, f"HTTP {status}",
    )

    status, _, _ = request(
        endpoint + "?period=365d", token=access
    )
    check(
        "AUTH-06", "Invalid period rejected",
        status == 400, f"HTTP {status}",
    )

    # Prime the exact URL before testing anonymous access.
    prime, body, headers = request(url24, token=access)
    prime_valid = prime == 200 and valid_dashboard(body, "24h")

    status, _, _ = request(url24)

    check(
        "AUTH-07",
        "Anonymous request after authenticated request",
        prime_valid and status == 401,
        f"Prime HTTP {prime}; anonymous HTTP {status}",
    )

    # Prime again before testing an invalid bearer token.
    prime2, body, headers2 = request(url24, token=access)
    prime2_valid = (
        prime2 == 200 and valid_dashboard(body, "24h")
    )

    status, _, _ = request(
        url24, token="invalid-test-token"
    )

    check(
        "AUTH-08",
        "Invalid token after authenticated request",
        prime2_valid and status == 401,
        f"Prime HTTP {prime2}; invalid HTTP {status}",
    )

    # Confirm authorization still works after rejected requests.
    final, body, final_headers = request(url24, token=access)
    final_valid = (
        final == 200 and valid_dashboard(body, "24h")
    )

    successful_headers.extend(
        [headers, headers2, final_headers]
    )

    safe_count = sum(
        cache_safe(item) for item in successful_headers
    )

    check(
        "AUTH-09",
        "Authenticated response cache isolation",
        len(successful_headers) == 6
        and safe_count == 6
        and prime_valid
        and prime2_valid
        and final_valid,
        f"Safe headers={safe_count}/6; "
        f"final HTTP {final}",
    )

    del tokens, access, identity, decoded

    iam_url = iam + "/api/dashboard?period=24h"

    status, body, _ = signed_iam_request(iam_url, region)

    check(
        "AUTH-10", "Signed IAM API",
        status == 200 and valid_dashboard(body, "24h"),
        f"HTTP {status}",
    )

    status, _, _ = request(iam_url)

    check(
        "AUTH-11", "Unsigned IAM API rejected",
        status == 403, f"HTTP {status}",
    )


def execute():
    started = time.monotonic()
    error = None

    try:
        main()
    except KeyboardInterrupt:
        error = "Interrupted"
    except Exception as exc:
        # Do not print exception contents that may contain secrets.
        error = type(exc).__name__

    passed = sum(item[2] for item in RESULTS)
    failed = len(RESULTS) - passed
    missing = EXPECTED_TESTS - len(RESULTS)

    print("\n============================================")
    print(" FINAL VERIFICATION OVERVIEW")
    print("============================================")
    print("Phase: 8.7.8.2.8.4-6")

    for test_id, name, result, detail in RESULTS:
        print(
            f"{test_id} {'PASS' if result else 'FAIL'} "
            f"{name}: {detail}"
        )

    print("\n=== FAILED CHECK DETAILS ===")

    for test_id, name, result, detail in RESULTS:
        if not result:
            print(f"{test_id} {name}: {detail}")

    if error:
        print(f"Execution error: {error}")
    elif not failed and not missing:
        print("None")

    overall = (
        not error and not failed and not missing
    )

    print(f"\nExpected tests  : {EXPECTED_TESTS}")
    print(f"Executed        : {len(RESULTS)}")
    print(f"Passed          : {passed}")
    print(f"Failed          : {failed}")
    print(f"Not executed    : {missing}")
    print(f"Duration        : {time.monotonic()-started:.2f}s")
    print("Tokens saved    : No")
    print("AWS infra changes: None")
    print(f"Overall status  : {'PASS' if overall else 'FAIL'}")
    print("============================================")

    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(execute())
