# Reference the existing Scheduler execution role
data "aws_iam_role" "scheduler_execution" {
  name = "alph-cloud-monitor-scheduler-role"
}

# Schedule automatic website monitoring
resource "aws_scheduler_schedule" "monitor" {
  name        = "${var.project_name}-${var.environment}-schedule"
  group_name  = "default"
  description = "Automated website availability monitoring"

  schedule_expression          = "rate(5 minutes)"
  schedule_expression_timezone = "UTC"
  state                        = "ENABLED"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.monitor.arn
    role_arn = data.aws_iam_role.scheduler_execution.arn
    input    = jsonencode({})

    retry_policy {
      maximum_event_age_in_seconds = 60
      maximum_retry_attempts       = 0
    }
  }
}
