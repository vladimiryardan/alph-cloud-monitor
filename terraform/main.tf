# Package the Python Lambda application
data "archive_file" "lambda_package" {
  output_file_mode = "0644"
  type             = "zip"
  source_file      = "${path.module}/../app/lambda_function.py"
  output_path      = "${path.module}/../build/lambda.zip"
}

# Reference the existing Lambda execution role
data "aws_iam_role" "lambda_execution" {
  name = var.lambda_role_name
}

# Standardized Lambda function name
locals {
  lambda_name = "${var.project_name}-${var.environment}-monitor"
}

# CloudWatch log group
resource "aws_cloudwatch_log_group" "monitor" {
  name              = "/aws/lambda/${local.lambda_name}"
  retention_in_days = var.log_retention_days
}

# Website monitoring Lambda function
resource "aws_lambda_function" "monitor" {
  function_name = local.lambda_name
  description   = "Website availability monitoring for AtticLadderPH"

  role    = data.aws_iam_role.lambda_execution.arn
  handler = "lambda_function.lambda_handler"
  runtime = "python3.13"

  filename         = data.archive_file.lambda_package.output_path
  source_code_hash = data.archive_file.lambda_package.output_base64sha256

  timeout     = var.lambda_timeout
  memory_size = var.lambda_memory_size

  architectures = ["x86_64"]

  environment {
    variables = {
      MONITOR_URL    = var.monitor_url
      DYNAMODB_TABLE = aws_dynamodb_table.monitor_history.name
      RETENTION_DAYS = "90"
      SNS_TOPIC_ARN  = aws_sns_topic.monitor_alerts.arn
    }
  }

  depends_on = [
    aws_cloudwatch_log_group.monitor
  ]
}
