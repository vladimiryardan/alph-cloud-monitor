resource "aws_cloudfront_origin_access_control" "dashboard" {
  name                              = "${var.project_name}-${var.environment}-oac"
  description                       = "Private S3 access for ALPH Cloud Monitor"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_distribution" "dashboard" {
  enabled             = true
  is_ipv6_enabled     = true
  comment             = "ALPH Cloud Monitor Dashboard"
  default_root_object = "index.html"
  price_class         = "PriceClass_All"
  http_version        = "http2and3"
  wait_for_deployment = true

  origin {
    domain_name              = aws_s3_bucket.dashboard.bucket_regional_domain_name
    origin_id                = "dashboard-s3-origin"
    origin_access_control_id = aws_cloudfront_origin_access_control.dashboard.id
  }


  origin {
    domain_name = trimprefix(
      aws_apigatewayv2_api.dashboard.api_endpoint,
      "https://"
    )

    origin_id = "dashboard-api-origin"

    custom_origin_config {
      http_port                = 80
      https_port               = 443
      origin_protocol_policy   = "https-only"
      origin_ssl_protocols     = ["TLSv1.2"]
      origin_read_timeout      = 30
      origin_keepalive_timeout = 5
    }
  }

  default_cache_behavior {
    target_origin_id       = "dashboard-s3-origin"
    viewer_protocol_policy = "redirect-to-https"

    allowed_methods = ["GET", "HEAD"]
    cached_methods  = ["GET", "HEAD"]

    # AWS managed CachingDisabled policy
    cache_policy_id = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"

    compress = true
  }


  ordered_cache_behavior {
    path_pattern           = "/browser/api/*"
    target_origin_id       = "dashboard-api-origin"
    viewer_protocol_policy = "https-only"

    allowed_methods = ["GET", "HEAD"]
    cached_methods  = ["GET", "HEAD"]

    # AWS managed CachingDisabled
    cache_policy_id = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"

    # AWS managed AllViewerExceptHostHeader
    origin_request_policy_id = "b689b0a8-53d0-40ab-baf2-68738e2966ac"

    compress = true
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }

  tags = {
    Name    = "${var.project_name}-${var.environment}-cdn"
    Purpose = "Dashboard Delivery"
  }
}

resource "aws_s3_bucket_policy" "dashboard_cloudfront" {
  bucket = aws_s3_bucket.dashboard.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid    = "AllowCloudFrontServicePrincipal"
        Effect = "Allow"

        Principal = {
          Service = "cloudfront.amazonaws.com"
        }

        Action   = "s3:GetObject"
        Resource = "${aws_s3_bucket.dashboard.arn}/*"

        Condition = {
          StringEquals = {
            "AWS:SourceArn" = aws_cloudfront_distribution.dashboard.arn
          }
        }
      }
    ]
  })

  depends_on = [
    aws_s3_bucket_public_access_block.dashboard
  ]
}

output "cloudfront_distribution_id" {
  description = "Dashboard CloudFront distribution ID"
  value       = aws_cloudfront_distribution.dashboard.id
}

output "cloudfront_distribution_arn" {
  description = "Dashboard CloudFront distribution ARN"
  value       = aws_cloudfront_distribution.dashboard.arn
}

output "cloudfront_domain_name" {
  description = "Dashboard CloudFront domain"
  value       = aws_cloudfront_distribution.dashboard.domain_name
}

output "cloudfront_dashboard_url" {
  description = "Dashboard HTTPS URL"
  value       = "https://${aws_cloudfront_distribution.dashboard.domain_name}"
}

output "cloudfront_oac_id" {
  description = "Dashboard Origin Access Control ID"
  value       = aws_cloudfront_origin_access_control.dashboard.id
}
