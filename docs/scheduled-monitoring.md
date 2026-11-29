# ALPH Cloud Monitor - Scheduled Monitoring

## Overview

ALPH Cloud Monitor is a serverless website availability
monitoring solution for AtticLadderPH.com, deployed in
AWS Tokyo (ap-northeast-1).

## Infrastructure Configuration

| Component | Configuration |
|---|---|
| AWS Region | ap-northeast-1 |
| Lambda Runtime | Python 3.13 |
| Lambda Memory | 128 MB |
| Lambda Timeout | 30 seconds |
| Monitoring Interval | 5 minutes |
| DynamoDB Billing | On-demand |
| History Retention | 90 days |
| CloudWatch Retention | 7 days |
| Notifications | Amazon SNS Email |
| Infrastructure | Terraform 1.14 |
| Deployment Automation | Ansible |
| CI Pipeline | GitHub Actions |

## Monitoring Workflow

1. EventBridge Scheduler invokes Lambda every five minutes.
2. Lambda checks the website availability.
3. Lambda retrieves the previous monitoring status from DynamoDB.
4. Lambda evaluates whether a notification is required.
5. SNS publishes outage or recovery notifications when required.
6. Lambda stores the monitoring result in DynamoDB.
7. CloudWatch records execution and monitoring logs.

## Notification Logic

| Previous Status | Current Status | Notification |
|---|---|---|
| None | UP | No |
| None | DOWN | Outage |
| UP | UP | No |
| UP | DOWN | Outage |
| DOWN | DOWN | No |
| DOWN | UP | Recovery |

State-based notifications reduce repetitive outage alerts.

## DynamoDB Data Model

- Partition key: url
- Sort key: timestamp
- Status: UP or DOWN
- HTTP status code
- Response time in milliseconds
- Error details
- TTL attribute: expires_at

Monitoring records are eligible for automatic expiration
after 90 days. Table deletion protection is enabled.

## Automated Testing

The application includes 29 automated tests covering:

- Website availability
- HTTP errors
- DNS failures
- Connection failures
- Request timeouts
- DynamoDB persistence
- TTL calculation
- Decimal conversion
- SNS notifications
- Status transitions
- Lambda handler integration

Live SNS outage and recovery email delivery were verified
using an isolated test Lambda and simulated website status.

## Deployment

Load local environment variables:

    set -a
    source .env
    set +a

Configure Ansible:

    export ANSIBLE_CONFIG="$PWD/ansible.cfg"

Validate deployment without applying infrastructure changes:

    ansible-playbook ansible/deploy.yml \
      -e terraform_apply_enabled=false

Apply approved infrastructure changes:

    ansible-playbook ansible/deploy.yml \
      -e terraform_apply_enabled=true

Review the deployment report:

    python -m json.tool build/deployment-report.json

## Security

- AWS credentials are stored outside the repository.
- Local environment files are excluded from Git.
- Deployment and execution identities are separated.
- IAM permissions are scoped to project resources.
- Terraform state and deployment artifacts are excluded from Git.
- DynamoDB deletion protection is enabled.

## Known Limitations

- Reserved Lambda concurrency is deferred due to account quotas.
- Concurrent invocations may produce duplicate notifications.
- SNS publication and DynamoDB persistence are not atomic.
- Lambda uses the AWS-provided boto3 runtime library.
- Response time measures HTTP response headers, not full page load.
- Terraform state is currently managed locally.
- IAM bootstrap resources are managed separately from Terraform.
- Automated AWS deployment through GitHub OIDC is planned.
- Failed Ansible runs may leave an older deployment report.

## Future Enhancements

- API Gateway integration
- Lambda dashboard API
- Browser-based monitoring dashboard
- Response time visualization
- Website uptime statistics
- GitHub Actions OIDC authentication
- Automated CI/CD deployment
- Remote Terraform state
