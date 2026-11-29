# Email recipient for monitoring alerts
variable "alert_email" {
  description = "Email address for website monitoring alerts"
  type        = string
  sensitive   = true
}

# SNS topic for outage and recovery notifications
resource "aws_sns_topic" "monitor_alerts" {
  name         = "${var.project_name}-${var.environment}-alerts"
  display_name = "ALPH Cloud Monitor"
}

# Email notification subscription
resource "aws_sns_topic_subscription" "alert_email" {
  topic_arn = aws_sns_topic.monitor_alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

output "sns_topic_arn" {
  description = "SNS monitoring alerts topic ARN"
  value       = aws_sns_topic.monitor_alerts.arn
}
