# Frontend Authentication

## Architecture

The ALPH Cloud Monitor dashboard is hosted in a private
S3 bucket through CloudFront Origin Access Control.

Amazon Cognito provides managed login using OAuth 2.0
authorization code flow with PKCE (S256).

The browser sends bearer access tokens to the same-origin
/browser/api/dashboard endpoint. API Gateway validates
the JWT and required alph-monitor/read scope before
invoking the dashboard Lambda.

Existing AWS IAM API routes remain available for
authorized programmatic access.

## Security controls

- Cryptographically random PKCE verifier and state.
- Temporary sessionStorage transaction with 10-minute expiry.
- Single-use authorization transaction.
- Access tokens retained only in browser memory.
- No client secret or persistent refresh token.
- Authorization parameters removed from the callback URL.
- Automatic reauthorization on normal token expiration.
- Manual sign-in following HTTP 401 to prevent redirect loops.
- HTTP 403 access-denied handling.
- Cognito logout and hidden dashboard data after logout.
- Public self-registration disabled.
- Private S3 origin and HTTPS delivery.
- API response caching disabled.

## Local development

The localhost:8080 development proxy retains its
existing server-side IAM signing mechanism.

The proxy serves index.html, auth.js and dashboard.js.

## Verification baseline

Completed November 30, 2026:

- 108 Python unit tests passed.
- 15 centralized local test suites passed.
- 10 JavaScript authentication tests passed.
- 16 manual browser acceptance checks passed.
- 7 deployment verification groups passed.
- Terraform deployment: 1 added, 2 changed, 0 destroyed.
- Zero Terraform drift after deployment.

## Operational limitations

- Cognito MFA is not currently enabled.
- Browser reload requires reauthorization.
- Logout does not immediately invalidate every issued JWT.
- Actual browser token expiration and HTTP 401/403 UI
  behavior require additional live verification.
- JavaScript tests run as a separate GitHub Actions step.
- Static asset updates are not atomic.

## Infrastructure screenshots

![SNS monitoring](SNS.png)

![DynamoDB monitoring history](dynamodb.jpg)

## Security verification

See [Dashboard Security Verification](security-verification.md)
for deployed authorization checks, frontend security
regression results and deferred security coverage.
