import unittest
from decimal import Decimal

from app.dashboard import aggregate_history


class TestAggregation(unittest.TestCase):

    def record(self, minute, latency=200, status="UP"):
        return {
            "timestamp": f"2026-11-29T10:{minute:02d}:00+00:00",
            "status": status,
            "response_time_ms": latency,
        }

    def test_average_minimum_maximum(self):
        records = [
            self.record(i * 5, latency)
            for i, latency in enumerate(
                [120, 180, 240, 150, 300, 210]
            )
        ]

        result = aggregate_history(records, "7d")
        bucket = result["buckets"][0]

        self.assertEqual(result["total_buckets"], 1)
        self.assertEqual(bucket["average_response_ms"], 200)
        self.assertEqual(bucket["minimum_response_ms"], 120)
        self.assertEqual(bucket["maximum_response_ms"], 300)

    def test_24h_interval(self):
        result = aggregate_history(
            [self.record(0), self.record(5)], "24h"
        )

        self.assertEqual(result["interval_minutes"], 5)
        self.assertEqual(result["total_buckets"], 2)

    def test_7d_interval(self):
        result = aggregate_history(
            [self.record(0), self.record(30)], "7d"
        )

        self.assertEqual(result["interval_minutes"], 30)
        self.assertEqual(result["total_buckets"], 2)

    def test_30d_interval(self):
        result = aggregate_history(
            [self.record(0), self.record(55)], "30d"
        )

        self.assertEqual(result["interval_minutes"], 120)
        self.assertEqual(result["total_buckets"], 1)

    def test_failed_checks_excluded_from_latency(self):
        records = [
            self.record(0, 200),
            self.record(5, 1000, "DOWN"),
        ]

        bucket = aggregate_history(
            records, "7d"
        )["buckets"][0]

        self.assertEqual(bucket["successful_checks"], 1)
        self.assertEqual(bucket["failed_checks"], 1)
        self.assertEqual(bucket["average_response_ms"], 200)

    def test_all_failed_checks(self):
        bucket = aggregate_history(
            [self.record(0, 1000, "DOWN")], "24h"
        )["buckets"][0]

        self.assertEqual(bucket["failed_checks"], 1)
        self.assertIsNone(bucket["average_response_ms"])
        self.assertIsNone(bucket["minimum_response_ms"])
        self.assertIsNone(bucket["maximum_response_ms"])

    def test_empty_history(self):
        result = aggregate_history([], "24h")

        self.assertEqual(result["total_buckets"], 0)
        self.assertEqual(result["buckets"], [])

    def test_decimal_latency_and_invalid_period(self):
        result = aggregate_history(
            [self.record(0, Decimal("212.71"))], "24h"
        )

        self.assertEqual(
            result["buckets"][0]["average_response_ms"],
            212.71
        )

        with self.assertRaises(ValueError):
            aggregate_history([], "365d")


if __name__ == "__main__":
    unittest.main()
