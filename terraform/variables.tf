variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "alph-cloud-monitor"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "aws_region" {
  description = "AWS deployment region"
  type        = string
  default     = "ap-northeast-1"
}

variable "monitor_url" {
  description = "Website URL to monitor"
  type        = string
  default     = "https://atticladderph.com"
}

variable "lambda_role_name" {
  description = "Existing Lambda execution role"
  type        = string
  default     = "alph-cloud-monitor-lambda-role"
}

variable "lambda_timeout" {
  description = "Lambda execution timeout in seconds"
  type        = number
  default     = 30
}

variable "lambda_memory_size" {
  description = "Lambda memory allocation in MB"
  type        = number
  default     = 128
}

variable "log_retention_days" {
  description = "CloudWatch log retention in days"
  type        = number
  default     = 7
}
