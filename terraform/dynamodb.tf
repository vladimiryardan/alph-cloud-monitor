# Persistent website monitoring history
resource "aws_dynamodb_table" "monitor_history" {
  name         = "${var.project_name}-${var.environment}-history"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "url"
  range_key    = "timestamp"

  attribute {
    name = "url"
    type = "S"
  }

  attribute {
    name = "timestamp"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }

  server_side_encryption {
    enabled = true
  }

  deletion_protection_enabled = true
}

output "dynamodb_table_name" {
  description = "DynamoDB monitoring history table name"
  value       = aws_dynamodb_table.monitor_history.name
}

output "dynamodb_table_arn" {
  description = "DynamoDB monitoring history table ARN"
  value       = aws_dynamodb_table.monitor_history.arn
}
