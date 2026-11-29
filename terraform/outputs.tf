output "lambda_function_name" {
  description = "Monitoring Lambda function name"
  value       = aws_lambda_function.monitor.function_name
}

output "lambda_function_arn" {
  description = "Monitoring Lambda function ARN"
  value       = aws_lambda_function.monitor.arn
}

output "cloudwatch_log_group" {
  description = "CloudWatch monitoring log group"
  value       = aws_cloudwatch_log_group.monitor.name
}

output "lambda_execution_role_arn" {
  description = "Existing Lambda execution role ARN"
  value       = data.aws_iam_role.lambda_execution.arn
}

output "aws_region" {
  description = "AWS deployment region"
  value       = var.aws_region
}

output "monitor_url" {
  description = "Website being monitored"
  value       = var.monitor_url
}
