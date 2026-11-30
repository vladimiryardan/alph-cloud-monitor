import json
import os
import boto3
import urllib.request

from urllib.error import HTTPError
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest


REGION = os.environ.get(
    "AWS_REGION", "ap-northeast-1"
)

TEMPORARY_CREDENTIALS = all(
    os.environ.get(key) for key in (
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
    )
)

PROFILE = (
    None if TEMPORARY_CREDENTIALS
    else os.environ.get("AWS_PROFILE", "alph-cloud-monitor")
)

BASE_URL = os.environ["DASHBOARD_API_URL"].rstrip("/")

session = boto3.Session(
    profile_name=PROFILE,
    region_name=REGION
)


def signed_get(path):
    credentials = (
        session.get_credentials()
        .get_frozen_credentials()
    )

    url = BASE_URL + path

    request = AWSRequest(method="GET", url=url)

    SigV4Auth(
        credentials,
        "execute-api",
        REGION
    ).add_auth(request)

    signed_request = urllib.request.Request(
        url,
        headers=dict(request.headers),
        method="GET"
    )

    try:
        with urllib.request.urlopen(
            signed_request, timeout=30
        ) as response:
            return response.status, json.loads(
                response.read()
            )

    except HTTPError as exc:
        return exc.code, json.loads(exc.read())


def main():
    print("ALPH Cloud Monitor API Smoke Test")
    print("=" * 50)

    code, health = signed_get("/health")
    assert code == 200
    assert health["status"] == "healthy"
    print("[PASS] Health endpoint")

    code, status = signed_get("/api/status")
    assert code == 200
    assert status["website"] == "https://atticladderph.com"
    assert status["status"] in ("UP", "DOWN", "UNKNOWN")
    assert status.get("timestamp")
    print("[PASS] Status endpoint")

    code, summary = signed_get(
        "/api/summary?period=24h"
    )
    assert code == 200
    assert summary["total_checks"] > 0
    assert summary["expected_checks"] == 288
    print("[PASS] Summary endpoint")

    code, history = signed_get(
        "/api/history?period=24h&limit=5"
    )
    assert code == 200
    assert 0 < history["returned_records"] <= 5
    print("[PASS] History endpoint")

    code, error = signed_get(
        "/api/summary?period=365d"
    )
    assert code == 400
    print("[PASS] Invalid period rejection")

    code, error = signed_get(
        "/api/history?limit=501"
    )
    assert code == 400
    print("[PASS] Invalid history limit rejection")

    print("=" * 50)
    print("LIVE MONITORING STATISTICS")
    print(json.dumps(summary, indent=2))

    print("=" * 50)
    print("ALL_DASHBOARD_API_TESTS_PASSED")


if __name__ == "__main__":
    main()
