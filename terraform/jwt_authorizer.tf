resource "aws_apigatewayv2_authorizer" "dashboard_jwt" {
  api_id           = aws_apigatewayv2_api.dashboard.id
  name             = "${var.project_name}-${var.environment}-jwt"
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]

  jwt_configuration {
    audience = [aws_cognito_user_pool_client.dashboard.id]
    issuer   = "https://cognito-idp.${var.aws_region}.amazonaws.com/${aws_cognito_user_pool.dashboard.id}"
  }
}

resource "aws_apigatewayv2_route" "browser_dashboard" {
  api_id               = aws_apigatewayv2_api.dashboard.id
  route_key            = "GET /browser/api/dashboard"
  authorization_type   = "JWT"
  authorizer_id        = aws_apigatewayv2_authorizer.dashboard_jwt.id
  authorization_scopes = ["${aws_cognito_resource_server.dashboard.identifier}/read"]

  target = "integrations/${aws_apigatewayv2_integration.dashboard.id}"
}

output "dashboard_jwt_authorizer_id" {
  description = "Dashboard JWT authorizer ID"
  value       = aws_apigatewayv2_authorizer.dashboard_jwt.id
}

output "dashboard_browser_api_url" {
  description = "JWT-protected browser dashboard endpoint"
  value       = "${aws_apigatewayv2_api.dashboard.api_endpoint}/browser/api/dashboard"
}
