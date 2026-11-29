import os
import unittest
from unittest.mock import patch

from app.lambda_function import lambda_handler


class TestLambdaHandler(unittest.TestCase):

    def setUp(self):
        self.env = {
            "MONITOR_URL": "https://atticladderph.com",
            "DYNAMODB_TABLE": "test-history",
            "SNS_TOPIC_ARN": "test-topic",
        }

        self.result = {
            "url": self.env["MONITOR_URL"],
            "timestamp": "2026-11-29T03:00:00+00:00",
            "status": "UP",
            "status_code": 200,
            "response_time_ms": 500.25,
            "error": None,
        }

    def run_scenario(self, previous, current, notify):
        self.result["status"] = current
        self.result["status_code"] = (
            200 if current == "UP" else 503
        )

        with (
            patch.dict(os.environ, self.env, clear=True),
            patch(
                "app.lambda_function.check_website",
                return_value=self.result,
            ),
            patch(
                "app.lambda_function.get_previous_status",
                return_value=previous,
            ) as lookup,
            patch(
                "app.lambda_function.send_notification",
                return_value="test-message-id",
            ) as publish,
            patch(
                "app.lambda_function.save_monitoring_result"
            ) as save,
        ):
            result = lambda_handler({}, None)

            self.assertEqual(result, self.result)

            lookup.assert_called_once_with(
                self.env["MONITOR_URL"],
                self.env["DYNAMODB_TABLE"],
            )

            save.assert_called_once_with(
                self.result,
                self.env["DYNAMODB_TABLE"],
            )

            if notify:
                publish.assert_called_once_with(
                    self.result,
                    self.env["SNS_TOPIC_ARN"],
                )
            else:
                publish.assert_not_called()

    def test_normal_operation(self):
        self.run_scenario("UP", "UP", False)

    def test_outage(self):
        self.run_scenario("UP", "DOWN", True)

    def test_duplicate_suppression(self):
        self.run_scenario("DOWN", "DOWN", False)

    def test_recovery(self):
        self.run_scenario("DOWN", "UP", True)

    def test_first_check_up(self):
        self.run_scenario(None, "UP", False)

    def test_first_check_down(self):
        self.run_scenario(None, "DOWN", True)


if __name__ == "__main__":
    unittest.main()
