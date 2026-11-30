import json
import unittest
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from unittest.mock import patch

from botocore.exceptions import ClientError

from app.dashboard import (
    lambda_handler,
    calculate_statistics,
    get_monitoring_history,
)


class TestDashboard(unittest.TestCase):

    def request(self, path, params=None, method="GET"):
        event = {
            "rawPath": path,
            "requestContext": {
                "http": {"method": method}
            },
            "queryStringParameters": params,
        }

        response = lambda_handler(event, None)

        return (
            response["statusCode"],
            json.loads(response["body"])
        )

    def record(self, status="UP", latency=400, age=0):
        return {
            "timestamp": (
                datetime.now(timezone.utc)
                - timedelta(seconds=age)
            ).isoformat(),
            "status": status,
            "status_code": 200 if status == "UP" else 503,
            "response_time_ms": Decimal(str(latency)),
        }

    def test_health_endpoint(self):
        code, body = self.request("/health")
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "healthy")

    def test_unknown_endpoint(self):
        code, body = self.request("/unknown")
        self.assertEqual(code, 404)

    def test_invalid_method(self):
        code, body = self.request("/health", method="POST")
        self.assertEqual(code, 405)

    @patch("app.dashboard.get_latest_status")
    def test_website_up(self, mock):
        mock.return_value = self.record()
        code, body = self.request("/api/status")
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "UP")
        self.assertFalse(body["stale"])

    @patch("app.dashboard.get_latest_status")
    def test_website_down(self, mock):
        mock.return_value = self.record(status="DOWN")
        code, body = self.request("/api/status")
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "DOWN")

    @patch("app.dashboard.get_latest_status")
    def test_stale_status(self, mock):
        mock.return_value = self.record(age=900)
        code, body = self.request("/api/status")
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "UNKNOWN")
        self.assertTrue(body["stale"])

    @patch("app.dashboard.get_latest_status")
    def test_no_monitoring_records(self, mock):
        mock.return_value = None
        code, body = self.request("/api/status")
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "UNKNOWN")

    def test_statistics(self):
        records = [
            self.record(latency=400),
            self.record(latency=600, age=300),
            self.record(status="DOWN", age=600),
        ]

        result = calculate_statistics(records, "24h")

        self.assertEqual(result["uptime_percentage"], 66.67)
        self.assertEqual(result["average_response_ms"], 500)
        self.assertEqual(result["minimum_response_ms"], 400)
        self.assertEqual(result["maximum_response_ms"], 600)
        self.assertEqual(result["failed_checks"], 1)

    def test_empty_statistics(self):
        result = calculate_statistics([], "24h")
        self.assertIsNone(result["uptime_percentage"])
        self.assertIsNone(result["average_response_ms"])
        self.assertEqual(result["total_checks"], 0)

    def test_duplicate_monitoring_window(self):
        record = self.record()
        result = calculate_statistics(
            [record, record.copy()], "24h"
        )

        self.assertEqual(result["total_checks"], 2)
        self.assertEqual(
            result["occupied_monitoring_windows"], 1
        )

    @patch("app.dashboard.get_monitoring_history")
    def test_summary_endpoint(self, mock):
        mock.return_value = [self.record()]
        code, body = self.request("/api/summary")

        self.assertEqual(code, 200)
        self.assertEqual(body["uptime_percentage"], 100)
        mock.assert_called_once_with("24h")

    @patch("app.dashboard.get_monitoring_history")
    def test_invalid_summary_period(self, mock):
        code, body = self.request(
            "/api/summary", {"period": "365d"}
        )

        self.assertEqual(code, 400)
        mock.assert_not_called()

    @patch("app.dashboard.get_monitoring_history")
    def test_history_endpoint(self, mock):
        mock.return_value = [
            self.record(age=600),
            self.record(age=300),
            self.record(),
        ]

        code, body = self.request(
            "/api/history", {"limit": "2"}
        )

        self.assertEqual(code, 200)
        self.assertEqual(body["total_records"], 3)
        self.assertEqual(body["returned_records"], 2)
        self.assertTrue(body["truncated"])

    @patch("app.dashboard.get_monitoring_history")
    def test_invalid_history_limit(self, mock):
        for limit in ["0", "-1", "501", "abc", "1.5"]:
            with self.subTest(limit=limit):
                code, body = self.request(
                    "/api/history", {"limit": limit}
                )
                self.assertEqual(code, 400)

        mock.assert_not_called()

    @patch("app.dashboard.boto3.resource")
    def test_dynamodb_pagination(self, mock):
        table = mock.return_value.Table.return_value

        last_key = {
            "url": "https://atticladderph.com",
            "timestamp": "test-key",
        }

        table.query.side_effect = [
            {
                "Items": [self.record()],
                "LastEvaluatedKey": last_key,
            },
            {
                "Items": [self.record()]
            },
        ]

        records = get_monitoring_history("24h")

        self.assertEqual(len(records), 2)
        self.assertEqual(table.query.call_count, 2)
        self.assertEqual(
            table.query.call_args.kwargs["ExclusiveStartKey"],
            last_key
        )

    @patch("app.dashboard.get_latest_status")
    def test_database_failure(self, mock):
        mock.side_effect = ClientError(
            {
                "Error": {
                    "Code": "AccessDeniedException",
                    "Message": "Internal test error",
                }
            },
            "Query"
        )

        code, body = self.request("/api/status")

        self.assertEqual(code, 503)
        self.assertEqual(
            body["error"], "Monitoring data unavailable"
        )


if __name__ == "__main__":
    unittest.main()
