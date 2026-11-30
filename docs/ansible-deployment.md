# Integrated Ansible Deployment

Verification date: November 30, 2026.

## Deployment workflow

The existing ansible/deploy.yml playbook orchestrates:

1. Development environment and AWS identity validation.
2. Mandatory centralized Python testing.
3. Mandatory JavaScript authentication testing.
4. Terraform initialization and planning.
5. Terraform apply only when explicitly enabled.
6. EventBridge Scheduler verification.
7. DynamoDB and TTL verification.
8. SNS subscription verification.
9. Monitor Lambda invocation and website health check.
10. Secure dashboard verification.
11. Consolidated deployment reporting.

## Dashboard verification

The ansible/tasks/verify_dashboard.yml task file
retrieves deployed resource identifiers from Terraform
outputs and verifies:

- HTTPS CloudFront dashboard delivery.
- Integrity of index.html, auth.js and dashboard.js.
- Anonymous browser API rejection with HTTP 401.
- JWT route authorization and required scope.
- JWT issuer, audience and authorization header.

Interactive Cognito authentication is excluded from
unattended deployment verification.

## Frontend testing

The scripts/test_frontend.sh script supports Linux
Node.js and Windows Node.js through WSL.

The automated unit testing baseline includes:

- 108 Python unit tests.
- 10 JavaScript PKCE tests.
- 6 JavaScript dashboard security tests.

## Deployment command

From the project root, export ANSIBLE_CONFIG pointing
to the project ansible.cfg, load the local environment
and execute ansible/deploy.yml using the deployment
inventory.

Terraform apply is disabled by default.

Pending Terraform changes require explicit approval.
When changes are pending and apply is disabled,
the playbook generates a PLAN_ONLY report and skips
live smoke testing.

A zero-change plan still permits live smoke testing,
including a monitor Lambda invocation that writes a
monitoring record and may trigger an SNS notification.

## Verification baseline

- Ansible successful tasks: 46.
- Changed tasks: 1.
- Failed tasks: 0.
- Skipped tasks: 3.
- Unreachable hosts: 0.
- Hosted assets verified: 3 of 3.
- Anonymous API response: HTTP 401.
- Website response: HTTP 200.
- Website response time: 249.26 milliseconds.
- Infrastructure drift: zero.
- Terraform apply: not executed.
- Execution duration: 169 seconds.

## Deployment reporting

The consolidated deployment report is written to
build/deployment-report.json.

The report includes frontend testing, dashboard
verification and existing infrastructure results.

Archive or remove an existing report before execution
to avoid mistaking a stale report for a current result.

## Limitations

- Interactive authenticated browser testing is separate.
- Live expired-token and insufficient-scope negative
  tests remain deferred.
- Cognito MFA remains disabled.
- Static asset publication is not atomic.
- Plan-only execution with zero drift is not read-only
  because the monitor Lambda writes monitoring history.
