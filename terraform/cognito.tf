resource "aws_cognito_user_pool" "dashboard" {
  name           = "${var.project_name}-${var.environment}-users"
  user_pool_tier = "ESSENTIALS"

  deletion_protection = "ACTIVE"

  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  username_configuration {
    case_sensitive = false
  }

  admin_create_user_config {
    allow_admin_create_user_only = true
  }

  password_policy {
    minimum_length                   = 12
    require_lowercase                = true
    require_uppercase                = true
    require_numbers                  = true
    require_symbols                  = true
    temporary_password_validity_days = 7
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }

  mfa_configuration = "OFF"

  tags = {
    Name    = "${var.project_name}-${var.environment}-users"
    Purpose = "Dashboard Authentication"
  }
}

resource "aws_cognito_resource_server" "dashboard" {
  identifier   = "alph-monitor"
  name         = "ALPH Cloud Monitor API"
  user_pool_id = aws_cognito_user_pool.dashboard.id

  scope {
    scope_name        = "read"
    scope_description = "Read dashboard monitoring data"
  }
}

resource "aws_cognito_user_pool_client" "dashboard" {
  name         = "${var.project_name}-${var.environment}-browser"
  user_pool_id = aws_cognito_user_pool.dashboard.id

  generate_secret = false

  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]

  allowed_oauth_scopes = [
    "openid",
    "email",
    "${aws_cognito_resource_server.dashboard.identifier}/read"
  ]

  supported_identity_providers = ["COGNITO"]

  callback_urls = [
    "https://${aws_cloudfront_distribution.dashboard.domain_name}/"
  ]

  logout_urls = [
    "https://${aws_cloudfront_distribution.dashboard.domain_name}/"
  ]

  access_token_validity  = 60
  id_token_validity      = 60
  refresh_token_validity = 1

  token_validity_units {
    access_token  = "minutes"
    id_token      = "minutes"
    refresh_token = "days"
  }

  explicit_auth_flows = [
    "ALLOW_REFRESH_TOKEN_AUTH"
  ]

  prevent_user_existence_errors = "ENABLED"
  enable_token_revocation       = true
}

resource "aws_cognito_user_pool_domain" "dashboard" {
  domain = "${var.project_name}-${var.environment}-789655958476"

  user_pool_id          = aws_cognito_user_pool.dashboard.id
  managed_login_version = 2
}

resource "aws_cognito_managed_login_branding" "dashboard" {
  user_pool_id = aws_cognito_user_pool.dashboard.id
  client_id    = aws_cognito_user_pool_client.dashboard.id

  use_cognito_provided_values = true
}

output "cognito_user_pool_id" {
  description = "Dashboard Cognito User Pool ID"
  value       = aws_cognito_user_pool.dashboard.id
}

output "cognito_client_id" {
  description = "Dashboard public OAuth client ID"
  value       = aws_cognito_user_pool_client.dashboard.id
}

output "cognito_issuer_url" {
  description = "JWT issuer URL"
  value       = "https://cognito-idp.${var.aws_region}.amazonaws.com/${aws_cognito_user_pool.dashboard.id}"
}

output "cognito_domain_url" {
  description = "Cognito managed login domain"
  value       = "https://${aws_cognito_user_pool_domain.dashboard.domain}.auth.${var.aws_region}.amazoncognito.com"
}

output "cognito_callback_url" {
  description = "Dashboard OAuth callback URL"
  value       = "https://${aws_cloudfront_distribution.dashboard.domain_name}/"
}

output "cognito_api_scope" {
  description = "Required dashboard API access scope"
  value       = "${aws_cognito_resource_server.dashboard.identifier}/read"
}
