import base64
import getpass
import hashlib
import hmac
import json
import secrets
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request


START = time.monotonic()
RESULTS = []
FAILURES = []
EXPECTED_TESTS = 10


def check(name, condition, detail=""):
    RESULTS.append(bool(condition))

    if condition:
        print(f"[PASS] {name}")
    else:
        FAILURES.append(f"{name}: {detail}")
        print(f"[FAIL] {name}: {detail}")

    return condition


def require(name, condition, detail=""):
    if not check(name, condition, detail):
        raise RuntimeError(name)


TF_OUTPUTS = None


def tf_output(name):
    global TF_OUTPUTS

    if TF_OUTPUTS is None:
        print("[INFO] Retrieving Terraform outputs...", flush=True)

        raw = subprocess.check_output(
            ["terraform", "-chdir=terraform",
             "output", "-json"],
            text=True,
            timeout=30
        )

        TF_OUTPUTS = json.loads(raw)
        print("[INFO] Terraform outputs loaded.", flush=True)

    return str(TF_OUTPUTS[name]["value"]).strip()


def request(url, headers=None, data=None):
    req = urllib.request.Request(
        url,
        headers=headers or {},
        data=data
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def decode_claims(token):
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def main():
    domain = tf_output("cognito_domain_url")
    client_id = tf_output("cognito_client_id")
    callback = tf_output("cognito_callback_url")
    issuer = tf_output("cognito_issuer_url")
    scope = tf_output("cognito_api_scope")
    browser_api = tf_output("dashboard_browser_api_url")

    verifier = secrets.token_urlsafe(64)

    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).decode().rstrip("=")

    state = secrets.token_urlsafe(32)

    require(
        "PKCE verifier and S256 challenge",
        43 <= len(verifier) <= 128 and len(challenge) == 43,
        "Invalid PKCE parameters"
    )

    params = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": callback,
        "scope": f"openid email {scope}",
        "code_challenge_method": "S256",
        "code_challenge": challenge,
        "state": state
    }

    login_url = (
        domain + "/oauth2/authorize?"
        + urllib.parse.urlencode(params)
    )

    print("\n=== COGNITO LOGIN REQUIRED ===")
    print("\nOpen this URL in Chrome:\n")
    print(login_url)
    print("\n1. Sign in using your Cognito dashboard account.")
    print("2. Wait for the CloudFront redirect.")
    print("3. Copy the complete URL from the address bar.")
    print("4. Paste it into the hidden prompt below.")
    print("Do not share the callback URL in ChatGPT.\n")

    returned_url = getpass.getpass(
        "Paste callback URL: "
    ).strip()

    returned = urllib.parse.urlsplit(returned_url)
    expected = urllib.parse.urlsplit(callback)

    destination_checks = {
        "scheme": returned.scheme == expected.scheme,
        "netloc": returned.netloc == expected.netloc,
        "hostname": returned.hostname == expected.hostname,
        "path": returned.path == expected.path,
    }

    print("\n=== CALLBACK DIAGNOSTICS ===")
    print("Input length:", len(returned_url))
    print("Expected scheme:", expected.scheme)
    print("Expected host:", expected.hostname)
    print("Expected path:", expected.path)

    for name, passed in destination_checks.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}")

    print("Query present:", bool(returned.query))
    print("Fragment present:", bool(returned.fragment))

    require(
        "Callback destination",
        all(destination_checks.values()),
        "Mismatch: " + ", ".join(
            name for name, passed in destination_checks.items()
            if not passed
        )
    )

    query = urllib.parse.parse_qs(returned.query)

    returned_state = query.get("state", [""])[0]

    require(
        "OAuth state verification",
        hmac.compare_digest(returned_state, state),
        "State mismatch"
    )

    code = query.get("code", [""])[0]

    require(
        "Authorization code received",
        bool(code),
        "Authorization code missing"
    )

    form = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": client_id,
        "code": code,
        "redirect_uri": callback,
        "code_verifier": verifier
    }).encode()

    status, body = request(
        domain + "/oauth2/token",
        headers={
            "Content-Type":
                "application/x-www-form-urlencoded"
        },
        data=form
    )

    require(
        "PKCE token exchange",
        status == 200,
        f"HTTP {status}"
    )

    tokens = json.loads(body)

    access_token = tokens.get("access_token", "")
    id_token = tokens.get("id_token", "")

    require(
        "Access and ID tokens received",
        bool(access_token and id_token),
        "Required tokens missing"
    )

    claims = decode_claims(access_token)

    check(
        "Access token type",
        claims.get("token_use") == "access",
        "Unexpected token type"
    )

    check(
        "Issuer and client ID",
        claims.get("iss") == issuer
        and claims.get("client_id") == client_id,
        "Issuer or client ID mismatch"
    )

    check(
        "Required authorization scope",
        scope in claims.get("scope", "").split(),
        "Required scope missing"
    )

    status, body = request(
        browser_api + "?period=24h",
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    valid_response = False

    if status == 200:
        data = json.loads(body)
        valid_response = all(
            key in data
            for key in (
                "status", "summary", "history", "chart"
            )
        )

    check(
        "Authenticated dashboard API",
        status == 200 and valid_response,
        f"HTTP {status}; valid response={valid_response}"
    )

    print(f"\nAuthenticated API HTTP status: {status}")


try:
    main()
except KeyboardInterrupt:
    FAILURES.append("Authentication test cancelled")
except Exception as exc:
    FAILURES.append(
        f"Execution stopped: {type(exc).__name__}"
    )

passed = sum(RESULTS)
failed = len(RESULTS) - passed

success = (
    passed == EXPECTED_TESTS
    and failed == 0
    and not FAILURES
)

print("\n============================================")
print(" PKCE AUTHENTICATION TEST SUMMARY")
print("============================================")
print(f"Expected tests : {EXPECTED_TESTS}")
print(f"Executed tests : {len(RESULTS)}")
print(f"Passed         : {passed}")
print(f"Failed         : {failed}")
print(f"Not executed   : {EXPECTED_TESTS - len(RESULTS)}")
print(f"Duration       : {time.monotonic() - START:.2f} seconds")
print("Tokens saved   : No")
print("Tokens printed : No")
print("FAILED CHECK DETAILS")

for failure in FAILURES:
    print(failure)

if not FAILURES:
    print("None")

print(f"Status         : {'PASS' if success else 'FAIL'}")
print("============================================")

raise SystemExit(0 if success else 1)
