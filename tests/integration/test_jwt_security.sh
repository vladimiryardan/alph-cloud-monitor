#!/usr/bin/env bash

set -uo pipefail

START_TIME=$SECONDS

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR" || exit 1

PASSED=0
FAILED=0
FAILED_DETAILS=()
EXPECTED_TESTS=8

BROWSER_URL="$(terraform -chdir=terraform output \
    -raw dashboard_browser_api_url)" || exit 1

API_URL="$(terraform -chdir=terraform output \
    -raw dashboard_api_url)" || exit 1

ISSUER="$(terraform -chdir=terraform output \
    -raw cognito_issuer_url)" || exit 1

CLIENT_ID="$(terraform -chdir=terraform output \
    -raw cognito_client_id)" || exit 1

export ISSUER CLIENT_ID

UNSIGNED_TOKEN="$(python3 - <<'PY'
import base64
import json
import os
import time

def encode(value):
    return base64.urlsafe_b64encode(
        json.dumps(value).encode()
    ).decode().rstrip("=")

header = {"alg": "none", "typ": "JWT"}

payload = {
    "iss": os.environ["ISSUER"],
    "client_id": os.environ["CLIENT_ID"],
    "sub": "security-test",
    "token_use": "access",
    "scope": "alph-monitor/read",
    "iat": int(time.time()),
    "exp": int(time.time()) + 3600
}

print(f"{encode(header)}.{encode(payload)}.")
PY
)" || exit 1

FORGED_TOKEN="$(python3 - <<'PY'
import base64
import json
import os
import time

def encode(value):
    return base64.urlsafe_b64encode(
        json.dumps(value).encode()
    ).decode().rstrip("=")

header = {
    "alg": "RS256",
    "typ": "JWT",
    "kid": "invalid-security-test-key"
}

payload = {
    "iss": os.environ["ISSUER"],
    "client_id": os.environ["CLIENT_ID"],
    "sub": "security-test",
    "token_use": "access",
    "scope": "alph-monitor/read",
    "iat": int(time.time()),
    "exp": int(time.time()) + 3600
}

signature = base64.urlsafe_b64encode(
    b"invalid-signature"
).decode().rstrip("=")

print(f"{encode(header)}.{encode(payload)}.{signature}")
PY
)" || exit 1

run_test() {
    local name="$1"
    local expected="$2"
    local url="$3"

    shift 3

    local actual
    local curl_exit

    actual="$(curl -sS \
        --max-time 30 \
        -o /dev/null \
        -w '%{http_code}' \
        "$@" "$url")"

    curl_exit=$?

    if [[ "$curl_exit" -eq 0 &&
          "$actual" == "$expected" ]]; then

        PASSED=$((PASSED + 1))
        echo "[PASS] $name: HTTP $actual"

    else

        FAILED=$((FAILED + 1))

        FAILED_DETAILS+=(
            "$name: expected $expected, received $actual, curl exit $curl_exit"
        )

        echo "[FAIL] $name: HTTP $actual"

    fi
}

echo "=== JWT NEGATIVE SECURITY TESTS ==="

run_test "Missing authorization header" \
    401 "$BROWSER_URL"

run_test "Empty bearer token" \
    401 "$BROWSER_URL" \
    -H "Authorization: Bearer"

run_test "Random bearer token" \
    401 "$BROWSER_URL" \
    -H "Authorization: Bearer invalid-token"

run_test "Malformed JWT" \
    401 "$BROWSER_URL" \
    -H "Authorization: Bearer abc.def.ghi"

run_test "Unsigned JWT" \
    401 "$BROWSER_URL" \
    -H "Authorization: Bearer $UNSIGNED_TOKEN"

run_test "Forged JWT signature and unknown key" \
    401 "$BROWSER_URL" \
    -H "Authorization: Bearer $FORGED_TOKEN"

run_test "Basic authentication rejected" \
    401 "$BROWSER_URL" \
    -H "Authorization: Basic dGVzdDp0ZXN0"

run_test "Anonymous IAM dashboard access" \
    403 "$API_URL/api/dashboard"

STATUS="FAIL"
FINAL_EXIT=1

if [[ "$PASSED" -eq "$EXPECTED_TESTS" &&
      "$FAILED" -eq 0 ]]; then

    STATUS="PASS"
    FINAL_EXIT=0

fi

echo
echo "============================================"
echo " JWT SECURITY TEST SUMMARY"
echo "============================================"
echo "Expected tests : $EXPECTED_TESTS"
echo "Executed tests : $((PASSED + FAILED))"
echo "Passed         : $PASSED"
echo "Failed         : $FAILED"
echo "Duration       : $((SECONDS - START_TIME)) seconds"
echo "Status         : $STATUS"
echo "FAILED CHECK DETAILS"

if [[ "${#FAILED_DETAILS[@]}" -eq 0 ]]; then
    echo "None"
else
    printf '%s\n' "${FAILED_DETAILS[@]}"
fi

echo "============================================"

exit "$FINAL_EXIT"
