import os
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from botocore.exceptions import ClientError
from app.lambda_function import save_monitoring_result


class TestDynamoDBStorage(unittest.TestCase):

    def setUp(self):
        self.table_name = "alph-cloud-monitor-dev-history"

        self.result = {
            "url": "https://atticladderph.com",
            "timestamp": "2026-11-29T03:07:17+00:00",
            "status": "UP",
            "status_code": 200,
            "response_time_ms": 678.64,
            "error": None,
        }

        self.env_patcher = patch.dict(
            os.environ, {}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        self.boto_patcher = patch(
            "app.lambda_function.boto3.resource"
        )
        self.mock_dynamodb = self.boto_patcher.start()
        self.addCleanup(self.boto_patcher.stop)

        self.mock_table = (
            self.mock_dynamodb.return_value
            .Table.return_value
        )

    def save_result(self):
        save_monitoring_result(
            self.result, self.table_name
        )

        return self.mock_table.put_item.call_args.kwargs["Item"]

    def test_save_up_result(self):
        item = self.save_result()

        self.assertEqual(item["status"], "UP")
        self.assertEqual(item["status_code"], 200)

        self.mock_dynamodb.assert_called_once_with(
            "dynamodb"
        )
        self.mock_dynamodb.return_value.Table.assert_called_once_with(
            self.table_name
        )
        self.mock_table.put_item.assert_called_once()

    def test_save_down_result(self):
        self.result["status"] = "DOWN"
        self.result["status_code"] = None
        self.result["error"] = "Connection refused"

        item = self.save_result()

        self.assertEqual(item["status"], "DOWN")
        self.assertIsNone(item["status_code"])
        self.assertEqual(
            item["error"], "Connection refused"
        )

    def test_decimal_conversion(self):
        item = self.save_result()

        self.assertIsInstance(
            item["response_time_ms"], Decimal
        )
        self.assertEqual(
            item["response_time_ms"],
            Decimal("678.64"),
        )

    def test_default_ttl(self):
        item = self.save_result()

        recorded_at = datetime.fromisoformat(
            self.result["timestamp"]
        )

        expected = int(
            (recorded_at + timedelta(days=90))
            .timestamp()
        )

        self.assertEqual(item["expires_at"], expected)
        self.assertIsInstance(item["expires_at"], int)

    def test_custom_ttl(self):
        with patch.dict(
            os.environ, {"RETENTION_DAYS": "30"}
        ):
            item = self.save_result()

        recorded_at = datetime.fromisoformat(
            self.result["timestamp"]
        )

        expected = int(
            (recorded_at + timedelta(days=30))
            .timestamp()
        )

        self.assertEqual(item["expires_at"], expected)

    def test_original_result_preserved(self):
        original = self.result.copy()

        self.save_result()

        self.assertEqual(self.result, original)
        self.assertNotIn("expires_at", self.result)
        self.assertIsInstance(
            self.result["response_time_ms"], float
        )

    def test_database_write_failure(self):
        self.mock_table.put_item.side_effect = ClientError(
            {
                "Error": {
                    "Code": "AccessDeniedException",
                    "Message": "Access denied",
                }
            },
            "PutItem",
        )

        with self.assertRaises(ClientError):
            self.save_result()


if __name__ == "__main__":
    unittest.main()
