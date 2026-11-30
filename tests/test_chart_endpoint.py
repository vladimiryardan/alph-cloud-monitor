import json
import unittest

from unittest.mock import patch
from botocore.exceptions import ClientError
from app.dashboard import lambda_handler


class TestChartEndpoint(unittest.TestCase):

    def event(self, period=None):
        return {
            "rawPath": "/api/chart",
            "requestContext": {
                "http": {"method": "GET"}
            },
            "queryStringParameters": (
                {"period": period}
                if period is not None else None
            ),
        }

    @patch("app.dashboard.get_monitoring_history")
    def test_default_period(self, mock_history):
        mock_history.return_value = []

        response = lambda_handler(self.event(), None)
        body = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(body["period"], "24h")
        self.assertEqual(body["interval_minutes"], 5)

        mock_history.assert_called_once_with("24h")

    @patch("app.dashboard.get_monitoring_history")
    def test_seven_day_period(self, mock_history):
        mock_history.return_value = []

        response = lambda_handler(self.event("7d"), None)
        body = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(body["interval_minutes"], 30)

    @patch("app.dashboard.get_monitoring_history")
    def test_thirty_day_period(self, mock_history):
        mock_history.return_value = []

        response = lambda_handler(self.event("30d"), None)
        body = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(body["interval_minutes"], 120)

    @patch("app.dashboard.get_monitoring_history")
    def test_invalid_period(self, mock_history):
        response = lambda_handler(
            self.event("365d"), None
        )

        self.assertEqual(response["statusCode"], 400)
        mock_history.assert_not_called()

    @patch("app.dashboard.get_monitoring_history")
    def test_aggregated_records(self, mock_history):
        mock_history.return_value = [
            {
                "timestamp": "2026-11-29T10:00:00+00:00",
                "status": "UP",
                "response_time_ms": 100,
            },
            {
                "timestamp": "2026-11-29T10:05:00+00:00",
                "status": "UP",
                "response_time_ms": 300,
            },
        ]

        response = lambda_handler(self.event("7d"), None)
        body = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(body["total_records"], 2)
        self.assertEqual(body["total_buckets"], 1)
        self.assertEqual(
            body["buckets"][0]["average_response_ms"],
            200
        )

    @patch("app.dashboard.get_monitoring_history")
    def test_database_failure(self, mock_history):
        mock_history.side_effect = ClientError(
            {
                "Error": {
                    "Code": "AccessDeniedException",
                    "Message": "Test database failure",
                }
            },
            "Query"
        )

        response = lambda_handler(
            self.event("24h"), None
        )

        self.assertEqual(response["statusCode"], 503)


if __name__ == "__main__":
    unittest.main()
