# Dashboard Security Verification

Verification date: November 30, 2026.

## Live security verification

Previously completed:

- Anonymous API requests rejected.
- Valid access tokens accepted.
- Tampered JWTs rejected.
- ID tokens rejected.
- Authenticated responses not exposed through caching.
- Browser login, dashboard access and logout verified.
- Monitoring data hidden after logout.

## Frontend security regression

Six simulated browser tests passed:

- Unauthenticated initialization hides data.
- Hosted API requests attach bearer access tokens.
- HTTP 401 clears the token and hides data.
- HTTP 401 does not trigger automatic redirect loops.
- HTTP 403 hides data and blocks refresh.
- Expired sessions initiate reauthorization.

Combined JavaScript authentication suite: 16 tests.

## Deployed AWS configuration

Four read-only verification groups passed:

- Deployment identity.
- API Gateway route authorization.
- JWT authorizer configuration.
- Cognito security configuration.

The browser API requires JWT authorization and the
alph-monitor/read scope. Six additional API routes
require AWS IAM authorization.

The JWT issuer and audience match the deployed Cognito
user pool and application client.

Cognito uses authorization code flow, a public client,
approved callback and logout URLs, token revocation,
user enumeration protection and admin-only registration.

Access and ID token validity: 60 minutes.

## Deferred security coverage

- Live rejection of genuinely expired JWTs.
- Live rejection of valid JWTs lacking the required scope.
- Cross-user authenticated cache isolation testing.
- Actual browser HTTP 401/403 and token-expiration testing.
- Cognito MFA enablement.
- Immediate invalidation of issued JWTs after logout.

Simulated browser tests and deployed configuration checks
do not replace live negative authorization tests.

No AWS infrastructure or security settings were changed
during this verification.
