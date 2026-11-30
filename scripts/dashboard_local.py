import os
import json
import boto3
import urllib.request

from pathlib import Path
from urllib.parse import urlsplit
from urllib.error import HTTPError
from http.server import BaseHTTPRequestHandler, HTTPServer
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest


REGION = os.environ.get(
    "AWS_REGION", "ap-northeast-1"
)

PROFILE = os.environ.get(
    "AWS_PROFILE", "alph-cloud-monitor"
)

BASE_URL = os.environ["DASHBOARD_API_URL"].rstrip("/")

ROOT = Path(__file__).resolve().parent.parent

ALLOWED_ROUTES = {
    "/health",
    "/api/status",
    "/api/summary",
    "/api/history", "/api/chart",
    "/api/dashboard",
}

session = boto3.Session(
    profile_name=PROFILE,
    region_name=REGION
)


class DashboardHandler(BaseHTTPRequestHandler):

    def send_content(self, status, content, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, data):
        self.send_content(
            status,
            json.dumps(data).encode("utf-8"),
            "application/json"
        )

    def do_GET(self):
        if self.headers.get("Host") not in {
            "localhost:8080",
            "127.0.0.1:8080"
        }:
            self.send_json(403, {"error": "Invalid host"})
            return

        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.send_json(403, {"error": "Cross-site request denied"})
            return

        parsed = urlsplit(self.path)

        if parsed.path in ("/", "/index.html"):
            content = (ROOT / "app" / "index.html").read_bytes()

            self.send_content(
                200,
                content,
                "text/html; charset=utf-8"
            )
            return

        if parsed.path in ("/dashboard.js", "/auth.js"):
            content = (
                ROOT / "app" / parsed.path.lstrip("/")
            ).read_bytes()

            self.send_content(
                200,
                content,
                "application/javascript; charset=utf-8"
            )
            return

        if parsed.path not in ALLOWED_ROUTES:
            self.send_json(404, {"error": "Not found"})
            return

        try:
            credentials = (
                session.get_credentials()
                .get_frozen_credentials()
            )

            url = BASE_URL + parsed.path

            if parsed.query:
                url += "?" + parsed.query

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

            with urllib.request.urlopen(
                signed_request,
                timeout=30
            ) as response:
                self.send_content(
                    response.status,
                    response.read(),
                    "application/json"
                )

        except HTTPError as exc:
            self.send_json(
                exc.code,
                {"error": "Upstream API request failed"}
            )

        except Exception as exc:
            print("Proxy error:", type(exc).__name__)

            self.send_json(
                502,
                {"error": "Unable to connect to AWS API"}
            )


if __name__ == "__main__":
    print("ALPH Cloud Monitor Local Dashboard")
    print("URL: http://localhost:8080")
    print("AWS Region:", REGION)
    print("AWS Profile:", PROFILE)
    print("Press Ctrl+C to stop")

    server = HTTPServer(
        ("127.0.0.1", 8080),
        DashboardHandler
    )

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped")
    finally:
        server.server_close()
