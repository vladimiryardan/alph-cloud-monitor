resource "aws_apigatewayv2_api" "dashboard" {
  name          = "${var.project_name}-${var.environment}-api"
  protocol_type = "HTTP"
  description   = "ALPH Cloud Monitor Dashboard API"
}

resource "aws_apigatewayv2_integration" "dashboard" {
  api_id = aws_apigatewayv2_api.dashboard.id

  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.dashboard.invoke_arn
  integration_method     = "POST"
  payload_format_version = "2.0"
  timeout_milliseconds   = 29000
}

resource "aws_apigatewayv2_route" "dashboard" {
  for_each = toset([
    "GET /health",
    "GET /api/status",
    "GET /api/summary",
    "GET /api/history",
    "GET /api/chart",
    "GET /api/dashboard"
  ])

  api_id             = aws_apigatewayv2_api.dashboard.id
  route_key          = each.value
  authorization_type = "AWS_IAM"

  target = "integrations/${aws_apigatewayv2_integration.dashboard.id}"
}

resource "aws_apigatewayv2_stage" "dashboard" {
  api_id      = aws_apigatewayv2_api.dashboard.id
  name        = "$default"
  auto_deploy = true

  default_route_settings {
    throttling_burst_limit = 10
    throttling_rate_limit  = 5
  }
}

resource "aws_lambda_permission" "dashboard_api" {
  statement_id  = "AllowALPHApiGatewayInvocation"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.dashboard.function_name
  principal     = "apigateway.amazonaws.com"

  source_arn = "${aws_apigatewayv2_api.dashboard.execution_arn}/$default/GET/*"
}

output "dashboard_api_url" {
  description = "ALPH Cloud Monitor API endpoint"
  value       = aws_apigatewayv2_api.dashboard.api_endpoint
}

output "dashboard_api_id" {
  description = "ALPH Cloud Monitor API Gateway ID"
  value       = aws_apigatewayv2_api.dashboard.id
}

output "dashboard_api_execution_arn" {
  description = "Dashboard API execution ARN"
  value       = aws_apigatewayv2_api.dashboard.execution_arn
}
