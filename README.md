# ALPH Cloud Monitor

## Live Dashboard

**[Launch ALPH Cloud Monitor](https://d11bawc37ppd80.cloudfront.net/)**

Secured through Amazon Cognito authentication.


A serverless website monitoring application built with
AWS Lambda, Python, Terraform, and Ansible.

## Project Overview

ALPH Cloud Monitor is designed to monitor website
availability, HTTP response codes, response times,
and infrastructure health.

The initial monitoring target is AtticLadderPH.com.

## Objectives

- Build a fully serverless monitoring application.
- Provision AWS infrastructure using Terraform.
- Automate packaging and deployment using Ansible.
- Implement event-driven website monitoring.
- Establish secure CI/CD using GitHub Actions and OIDC.
- Apply AWS security and cost optimization practices.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application development |
| AWS Lambda | Serverless compute |
| API Gateway | HTTPS web endpoint |
| EventBridge | Scheduled monitoring |
| DynamoDB | Monitoring history |
| CloudWatch | Logging and observability |
| Amazon SNS | Downtime notifications |
| IAM | Access management |
| Terraform | Infrastructure as Code |
| Ansible | Deployment automation |
| GitHub Actions | CI/CD |

## Target Architecture

```mermaid
flowchart TD
    EB[EventBridge] --> L1[Lambda Monitor]
    L1 --> WEB[AtticLadderPH.com]
    L1 --> DB[DynamoDB]
    L1 --> CW[CloudWatch]
    L1 --> SNS[Amazon SNS]
    USER[Web Browser] --> API[API Gateway]
    API --> L2[Lambda Dashboard]
    L2 --> DB
```

## Project Structure

- app/ - Python application and web interface
- terraform/ - AWS infrastructure definitions
- ansible/ - Deployment automation
- tests/ - Application tests
- docs/ - Technical documentation
- .github/workflows/ - CI/CD pipelines

## Development Roadmap

- [ ] Project initialization
- [ ] Python Lambda application
- [ ] Terraform infrastructure
- [ ] Ansible deployment automation
- [ ] API Gateway integration
- [ ] Website health monitoring
- [ ] EventBridge scheduling
- [ ] DynamoDB integration
- [ ] Web monitoring dashboard
- [ ] SNS notifications
- [ ] GitHub Actions CI/CD
- [ ] Security and documentation

## Design Principles

- Serverless-first architecture
- Infrastructure as Code
- Least-privilege IAM permissions
- Automated and reproducible deployments
- Cost-conscious infrastructure
- Incremental development

## Project Status

Under active development.

## Author

Vladimir Yardan

## Scheduled Monitoring

The monitoring infrastructure now supports:

- Automated website checks every five minutes
- DynamoDB monitoring history with 90-day retention
- State-based SNS outage and recovery notifications
- CloudWatch execution logging
- 29 automated Python tests
- Ansible infrastructure smoke testing
- JSON deployment reporting
- GitHub Actions continuous integration

See the [Scheduled Monitoring Documentation](docs/scheduled-monitoring.md)
for configuration, deployment instructions, testing and known limitations.

## Testing Framework

Run the centralized local tests:

    bash scripts/test.sh

List available suites:

    bash scripts/test.sh --list

Preview dependency-aware selection:

    bash scripts/test.sh --changed --dry-run

See [Testing Framework](docs/testing-framework.md)
for execution safety, commands and CI reporting.

## Frontend Authentication

The hosted dashboard uses Amazon Cognito authorization
code flow with PKCE, memory-only access tokens and
API Gateway JWT authorization.

See [Frontend Authentication](docs/frontend-authentication.md)
for architecture, security controls and verification results.

### Integrated deployment

See [Integrated Ansible Deployment](docs/ansible-deployment.md)
for deployment orchestration, dashboard verification,
approval controls and deployment reporting.

### Terraform remote state

See [Terraform Remote State](docs/terraform-remote-state.md)
for backend security, migration verification and recovery.

- [GitHub OIDC Authentication](docs/github-oidc.md)

- [Ansible Local and OIDC Authentication](docs/ansible-authentication.md)

- [Automated Terraform Planning](docs/terraform-planning.md)

- [Project Closeout](docs/project-closeout.md)

## Technology Stack & Engineering Capabilities

![ALPH Cloud Monitor Technology Stack](docs/technology-stack.png)

| Domain | Technologies |
|---|---|
| Cloud Computing | Amazon Web Services (AWS) |
| Serverless Architecture | Lambda, EventBridge, API Gateway |
| Infrastructure as Code | Terraform, Ansible |
| Programming | Python, JavaScript, Bash |
| DevOps and CI/CD | Git, GitHub Actions |
| Security and Identity | IAM, OIDC, Cognito, JWT, PKCE |
| Database and Storage | DynamoDB, Amazon S3 |
| Content Delivery | CloudFront |
| Monitoring and Alerting | CloudWatch, SNS |
| Development Environment | Linux, WSL, Windows |
| Automated Testing | Python unittest, Node.js Test Runner |
| Infrastructure Management | Remote State, State Locking |

### Engineering Skills Demonstrated

- Cloud architecture and serverless application development
- Infrastructure provisioning and configuration management
- Secure cloud authentication and authorization
- Automated CI/CD with manual deployment approval
- Infrastructure consistency and drift detection
- Automated unit, integration and security testing
- Monitoring, observability and incident notification
- Cloud cost optimization
- Technical documentation and operational readiness

### Verified Project Results

- 108 Python unit tests passed
- 16 frontend tests passed
- Continuous website monitoring every five minutes
- Consistent Terraform plans across WSL and GitHub Actions
- Successful approval-controlled deployment verification
- Automated infrastructure-changing apply intentionally disabled

## Project Screenshots & Architecture

### Alph Cloud Monitor

![Alph Cloud Monitor](docs/Alph%20Cloud%20Monitor.jpg)

### Architecture Overview

![Architecture Overview](docs/Architecture%20Overview.png)

### Sns

![Sns](docs/SNS.png)

### Dynamodb

![Dynamodb](docs/dynamodb.jpg)
