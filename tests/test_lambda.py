import unittest
import urllib.error
from unittest.mock import patch, MagicMock

from app.lambda_function import check_website


class TestWebsiteMonitor(unittest.TestCase):

    @patch("app.lambda_function.urllib.request.urlopen")
    def test_website_up(self, mock_urlopen):
        response = MagicMock()
        response.status = 200
        mock_urlopen.return_value.__enter__.return_value = response

        result = check_website("https://example.com")

        self.assertEqual(result["status"], "UP")
        self.assertEqual(result["status_code"], 200)
        self.assertIsNone(result["error"])

    @patch("app.lambda_function.urllib.request.urlopen")
    def test_http_error(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.HTTPError(
            "https://example.com",
            404,
            "Not Found",
            None,
            None,
        )

        result = check_website("https://example.com")

        self.assertEqual(result["status"], "DOWN")
        self.assertEqual(result["status_code"], 404)

    @patch("app.lambda_function.urllib.request.urlopen")
    def test_dns_failure(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.URLError(
            "Name or service not known"
        )

        result = check_website("https://example.com")

        self.assertEqual(result["status"], "DOWN")
        self.assertIsNone(result["status_code"])

    @patch("app.lambda_function.urllib.request.urlopen")
    def test_connection_refused(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.URLError(
            "Connection refused"
        )

        result = check_website("https://example.com")

        self.assertEqual(result["status"], "DOWN")
        self.assertIsNotNone(result["error"])

    @patch("app.lambda_function.urllib.request.urlopen")
    def test_timeout(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError(
            "Request timed out"
        )

        result = check_website("https://example.com")

        self.assertEqual(result["status"], "DOWN")
        self.assertIsNone(result["status_code"])
        self.assertIsNotNone(result["error"])


if __name__ == "__main__":
    unittest.main()
