
locals {
  dashboard_bucket_name = "${var.project_name}-${var.environment}-dashboard-789655958476"
}

resource "aws_s3_bucket" "dashboard" {
  bucket        = local.dashboard_bucket_name
  force_destroy = false

  tags = {
    Name    = local.dashboard_bucket_name
    Purpose = "Dashboard Hosting"
  }
}

resource "aws_s3_bucket_public_access_block" "dashboard" {
  bucket = aws_s3_bucket.dashboard.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "dashboard" {
  bucket = aws_s3_bucket.dashboard.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "dashboard" {
  bucket = aws_s3_bucket.dashboard.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_object" "dashboard_html" {
  bucket        = aws_s3_bucket.dashboard.id
  key           = "index.html"
  source        = "${path.module}/../app/index.html"
  source_hash   = filemd5("${path.module}/../app/index.html")
  content_type  = "text/html; charset=utf-8"
  cache_control = "no-cache"

  depends_on = [
    aws_s3_bucket_public_access_block.dashboard,
    aws_s3_bucket_ownership_controls.dashboard,
    aws_s3_bucket_server_side_encryption_configuration.dashboard
  ]
}

resource "aws_s3_object" "dashboard_js" {
  bucket        = aws_s3_bucket.dashboard.id
  key           = "dashboard.js"
  source        = "${path.module}/../app/dashboard.js"
  source_hash   = filemd5("${path.module}/../app/dashboard.js")
  content_type  = "application/javascript; charset=utf-8"
  cache_control = "no-cache"

  depends_on = [
    aws_s3_bucket_public_access_block.dashboard,
    aws_s3_bucket_ownership_controls.dashboard,
    aws_s3_bucket_server_side_encryption_configuration.dashboard
  ]
}

output "dashboard_bucket_name" {
  description = "Private dashboard S3 bucket name"
  value       = aws_s3_bucket.dashboard.id
}

output "dashboard_bucket_arn" {
  description = "Private dashboard S3 bucket ARN"
  value       = aws_s3_bucket.dashboard.arn
}

output "dashboard_bucket_regional_domain" {
  description = "S3 regional origin for CloudFront"
  value       = aws_s3_bucket.dashboard.bucket_regional_domain_name
}

resource "aws_s3_object" "dashboard_auth_js" {
  bucket        = aws_s3_bucket.dashboard.id
  key           = "auth.js"
  source        = "${path.module}/../app/auth.js"
  source_hash   = filemd5("${path.module}/../app/auth.js")
  content_type  = "application/javascript; charset=utf-8"
  cache_control = "no-cache"

  depends_on = [
    aws_s3_bucket_public_access_block.dashboard,
    aws_s3_bucket_ownership_controls.dashboard,
    aws_s3_bucket_server_side_encryption_configuration.dashboard
  ]
}
