import unittest
from unittest.mock import patch

from app.lambda_function import (
    should_send_notification,
    send_notification,
    get_previous_status,
)


class TestStatusTransitions(unittest.TestCase):

    def test_up_to_up(self):
        self.assertFalse(
            should_send_notification("UP", "UP")
        )

    def test_up_to_down(self):
        self.assertTrue(
            should_send_notification("UP", "DOWN")
        )

    def test_down_to_down(self):
        self.assertFalse(
            should_send_notification("DOWN", "DOWN")
        )

    def test_down_to_up(self):
        self.assertTrue(
            should_send_notification("DOWN", "UP")
        )

    def test_no_history_up(self):
        self.assertFalse(
            should_send_notification(None, "UP")
        )

    def test_no_history_down(self):
        self.assertTrue(
            should_send_notification(None, "DOWN")
        )


class TestSNSNotifications(unittest.TestCase):

    def setUp(self):
        self.topic_arn = (
            "arn:aws:sns:ap-northeast-1:"
            "123456789012:alph-test-alerts"
        )

        self.result = {
            "url": "https://atticladderph.com",
            "timestamp": "2026-11-29T03:00:00+00:00",
            "status": "DOWN",
            "status_code": 503,
            "response_time_ms": 850.25,
            "error": "Service Unavailable",
        }

    @patch("app.lambda_function.boto3.client")
    def test_outage_notification(self, mock_client):
        sns = mock_client.return_value
        sns.publish.return_value = {
            "MessageId": "test-outage-id"
        }

        message_id = send_notification(
            self.result, self.topic_arn
        )

        self.assertEqual(message_id, "test-outage-id")

        args = sns.publish.call_args.kwargs

        self.assertEqual(args["TopicArn"], self.topic_arn)
        self.assertIn("DOWN", args["Subject"])
        self.assertIn("503", args["Message"])
        sns.publish.assert_called_once()

    @patch("app.lambda_function.boto3.client")
    def test_recovery_notification(self, mock_client):
        sns = mock_client.return_value
        sns.publish.return_value = {
            "MessageId": "test-recovery-id"
        }

        self.result.update({
            "status": "UP",
            "status_code": 200,
            "error": None,
        })

        message_id = send_notification(
            self.result, self.topic_arn
        )

        self.assertEqual(message_id, "test-recovery-id")

        args = sns.publish.call_args.kwargs

        self.assertIn("RECOVERY", args["Subject"])
        self.assertIn("200", args["Message"])
        sns.publish.assert_called_once()

    @patch("app.lambda_function.boto3.client")
    def test_publish_failure(self, mock_client):
        sns = mock_client.return_value
        sns.publish.side_effect = RuntimeError(
            "SNS unavailable"
        )

        with self.assertRaises(RuntimeError):
            send_notification(
                self.result, self.topic_arn
            )


class TestPreviousStatus(unittest.TestCase):

    @patch("app.lambda_function.boto3.resource")
    def test_previous_status_found(self, mock_resource):
        table = mock_resource.return_value.Table.return_value

        table.query.return_value = {
            "Items": [{"status": "UP"}]
        }

        status = get_previous_status(
            "https://atticladderph.com",
            "test-table",
        )

        self.assertEqual(status, "UP")

        args = table.query.call_args.kwargs

        self.assertFalse(args["ScanIndexForward"])
        self.assertTrue(args["ConsistentRead"])
        self.assertEqual(args["Limit"], 1)

    @patch("app.lambda_function.boto3.resource")
    def test_no_previous_status(self, mock_resource):
        table = mock_resource.return_value.Table.return_value

        table.query.return_value = {"Items": []}

        status = get_previous_status(
            "https://atticladderph.com",
            "test-table",
        )

        self.assertIsNone(status)


if __name__ == "__main__":
    unittest.main()
