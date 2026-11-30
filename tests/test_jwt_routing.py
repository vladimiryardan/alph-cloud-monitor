import unittest
from unittest.mock import patch

from app.dashboard import lambda_handler


class TestJWTRouting(unittest.TestCase):

    def make_event(self, path="/browser/api/dashboard",
                   method="GET", claims=None):

        event = {
            "rawPath": path,
            "requestContext": {
                "http": {"method": method}
            },
            "queryStringParameters": {
                "period": "24h"
            }
        }

        if claims is not None:
            event["requestContext"]["authorizer"] = {
                "jwt": {"claims": claims}
            }

        return event

    @patch("app.dashboard.dashboard_endpoint")
    def test_valid_access_token(self, endpoint):
        endpoint.return_value = {"statusCode": 200}

        event = self.make_event(claims={
            "token_use": "access",
            "scope": "openid alph-monitor/read"
        })

        result = lambda_handler(event, None)

        self.assertEqual(result["statusCode"], 200)
        endpoint.assert_called_once_with(event)

    @patch("app.dashboard.dashboard_endpoint")
    def test_missing_jwt_context(self, endpoint):
        result = lambda_handler(self.make_event(), None)

        self.assertEqual(result["statusCode"], 401)
        endpoint.assert_not_called()

    @patch("app.dashboard.dashboard_endpoint")
    def test_id_token_rejected(self, endpoint):
        event = self.make_event(claims={
            "token_use": "id",
            "scope": "alph-monitor/read"
        })

        result = lambda_handler(event, None)

        self.assertEqual(result["statusCode"], 401)
        endpoint.assert_not_called()

    @patch("app.dashboard.dashboard_endpoint")
    def test_missing_required_scope(self, endpoint):
        event = self.make_event(claims={
            "token_use": "access",
            "scope": "openid email"
        })

        result = lambda_handler(event, None)

        self.assertEqual(result["statusCode"], 403)
        endpoint.assert_not_called()

    @patch("app.dashboard.dashboard_endpoint")
    def test_empty_scope(self, endpoint):
        event = self.make_event(claims={
            "token_use": "access"
        })

        result = lambda_handler(event, None)

        self.assertEqual(result["statusCode"], 403)
        endpoint.assert_not_called()

    @patch("app.dashboard.dashboard_endpoint")
    def test_existing_iam_route_preserved(self, endpoint):
        endpoint.return_value = {"statusCode": 200}

        event = self.make_event(path="/api/dashboard")
        result = lambda_handler(event, None)

        self.assertEqual(result["statusCode"], 200)
        endpoint.assert_called_once_with(event)

    @patch("app.dashboard.dashboard_endpoint")
    def test_browser_post_rejected(self, endpoint):
        event = self.make_event(method="POST")

        result = lambda_handler(event, None)

        self.assertEqual(result["statusCode"], 405)
        endpoint.assert_not_called()


if __name__ == "__main__":
    unittest.main()
