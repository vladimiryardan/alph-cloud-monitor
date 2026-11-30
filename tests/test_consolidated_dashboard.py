import json
import unittest

from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from botocore.exceptions import ClientError
from app.dashboard import lambda_handler


class TestConsolidatedDashboard(unittest.TestCase):

    def event(self, period="24h"):
        return {
            "rawPath": "/api/dashboard",
            "requestContext": {
                "http": {"method": "GET"}
            },
            "queryStringParameters": (
                {"period": period}
                if period is not None else None
            ),
        }

    def record(self, minutes_ago=0, status="UP"):
        timestamp = datetime.now(timezone.utc) - timedelta(
            minutes=minutes_ago
        )

        return {
            "url": "https://atticladderph.com",
            "timestamp": timestamp.isoformat(),
            "status": status,
            "status_code": 200 if status == "UP" else 503,
            "response_time_ms": 200.0,
            "error": None,
        }

    def invoke(self, period="24h"):
        response = lambda_handler(
            self.event(period), None
        )

        return response["statusCode"], json.loads(
            response["body"]
        )

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_complete_response(self, history, latest):
        record = self.record()
        history.return_value = [record]
        latest.return_value = record

        code, body = self.invoke()

        self.assertEqual(code, 200)

        for key in [
            "status", "summary", "history",
            "chart", "generated_at"
        ]:
            self.assertIn(key, body)

        self.assertEqual(body["status"]["status"], "UP")
        self.assertEqual(body["summary"]["total_checks"], 1)
        self.assertEqual(body["chart"]["total_records"], 1)

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_query_efficiency(self, history, latest):
        record = self.record()
        history.return_value = [record]
        latest.return_value = record

        code, body = self.invoke()

        self.assertEqual(code, 200)
        history.assert_called_once_with("24h")
        latest.assert_called_once()

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_default_period(self, history, latest):
        history.return_value = []
        latest.return_value = None

        code, body = self.invoke(None)

        self.assertEqual(code, 200)
        self.assertEqual(body["period"], "24h")
        history.assert_called_once_with("24h")

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_seven_day_period(self, history, latest):
        history.return_value = []
        latest.return_value = None

        code, body = self.invoke("7d")

        self.assertEqual(code, 200)
        self.assertEqual(body["chart"]["interval_minutes"], 30)
        history.assert_called_once_with("7d")

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_thirty_day_period(self, history, latest):
        history.return_value = []
        latest.return_value = None

        code, body = self.invoke("30d")

        self.assertEqual(code, 200)
        self.assertEqual(body["chart"]["interval_minutes"], 120)
        history.assert_called_once_with("30d")

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_invalid_period(self, history, latest):
        code, body = self.invoke("365d")

        self.assertEqual(code, 400)
        history.assert_not_called()
        latest.assert_not_called()

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_recent_history_limit(self, history, latest):
        records = [
            self.record(minutes_ago=i * 5)
            for i in reversed(range(20))
        ]

        history.return_value = records
        latest.return_value = records[-1]

        code, body = self.invoke()

        self.assertEqual(code, 200)
        self.assertEqual(body["summary"]["total_checks"], 20)
        self.assertEqual(body["history"]["total_records"], 20)
        self.assertEqual(body["history"]["returned_records"], 15)
        self.assertTrue(body["history"]["truncated"])

        self.assertEqual(
            body["history"]["history"][-1]["timestamp"],
            records[-1]["timestamp"]
        )

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_empty_history(self, history, latest):
        history.return_value = []
        latest.return_value = None

        code, body = self.invoke()

        self.assertEqual(code, 200)
        self.assertEqual(body["status"]["status"], "UNKNOWN")
        self.assertEqual(body["summary"]["total_checks"], 0)
        self.assertEqual(body["history"]["returned_records"], 0)
        self.assertEqual(body["chart"]["total_buckets"], 0)

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_stale_status(self, history, latest):
        record = self.record(minutes_ago=20)

        history.return_value = [record]
        latest.return_value = record

        code, body = self.invoke()

        self.assertEqual(code, 200)
        self.assertEqual(body["status"]["status"], "UNKNOWN")
        self.assertTrue(body["status"]["stale"])

    @patch("app.dashboard.get_latest_status")
    @patch("app.dashboard.get_monitoring_history")
    def test_database_failure(self, history, latest):
        history.side_effect = ClientError(
            {
                "Error": {
                    "Code": "AccessDeniedException",
                    "Message": "Simulated database failure",
                }
            },
            "Query"
        )

        code, body = self.invoke()

        self.assertEqual(code, 503)
        latest.assert_not_called()


if __name__ == "__main__":
    unittest.main()
