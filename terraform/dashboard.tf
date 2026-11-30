data "aws_iam_role" "dashboard_execution" {
  name = "alph-cloud-monitor-dashboard-role"
}

locals {
  dashboard_name = "${var.project_name}-${var.environment}-dashboard"
}

data "archive_file" "dashboard_package" {
  output_file_mode = "0644"
  type             = "zip"
  source_file      = "${path.module}/../app/dashboard.py"
  output_path      = "${path.module}/../build/dashboard.zip"
}

resource "aws_cloudwatch_log_group" "dashboard" {
  name              = "/aws/lambda/${local.dashboard_name}"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "dashboard" {
  function_name = local.dashboard_name
  description   = "ALPH Cloud Monitor dashboard API"

  role    = data.aws_iam_role.dashboard_execution.arn
  handler = "dashboard.lambda_handler"
  runtime = "python3.13"

  filename         = data.archive_file.dashboard_package.output_path
  source_code_hash = data.archive_file.dashboard_package.output_base64sha256

  timeout       = 25
  memory_size   = 256
  architectures = ["x86_64"]

  environment {
    variables = {
      MONITOR_URL    = var.monitor_url
      DYNAMODB_TABLE = aws_dynamodb_table.monitor_history.name
    }
  }

  depends_on = [
    aws_cloudwatch_log_group.dashboard
  ]
}

output "dashboard_function_name" {
  description = "Dashboard Lambda function name"
  value       = aws_lambda_function.dashboard.function_name
}

output "dashboard_function_arn" {
  description = "Dashboard Lambda function ARN"
  value       = aws_lambda_function.dashboard.arn
}
