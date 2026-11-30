# GitHub OIDC Authentication

## Architecture

ALPH Cloud Monitor uses GitHub Actions OIDC to obtain
temporary AWS credentials without permanent access keys.

Repository: vladimiryardan/alph-cloud-monitor
Branch: main
AWS region: ap-northeast-1
Deployment environment: dev

## IAM Roles

| Role | Purpose |
|---|---|
| alph-cloud-monitor-github-plan | Terraform planning |
| alph-cloud-monitor-github-deploy | Approved deployment |

Both roles have a maximum session duration of 3600 seconds.
The verification workflow requests 900-second sessions.

The planning role uses ALPHCloudMonitorGitHubPlanningPolicy.
The deployment role inherits six existing project policies.

## OIDC Trust

Provider: token.actions.githubusercontent.com
Audience: sts.amazonaws.com

GitHub issues immutable ID-inclusive repository subjects.

Planning subject:

    repo:vladimiryardan@14102192/alph-cloud-monitor@1476151747:ref:refs/heads/main

Deployment subject:

    repo:vladimiryardan@14102192/alph-cloud-monitor@1476151747:environment:dev

The deployment trust additionally requires:

    ref: refs/heads/main

Both trust policies use exact StringEquals conditions.
No wildcard repository trust is permitted.

## Deployment Protection

The GitHub dev environment requires manual approval.
Deployment is restricted to the main branch.
Administrator bypass is disabled.
Self-review is permitted for single-maintainer operation.

## Permission Separation

The planning role can read Terraform state and manage
the state lock but cannot overwrite or delete state.

The deployment role can update state and manage
authorized project infrastructure.

Neither role can create IAM roles or attach IAM policies.

## Verification Results

Completed: 2026-11-30

- IAM provisioning: 6/6 passed.
- IAM permission verification: 40/40 passed.
- Corrected trust verification: 5/5 passed.
- Live planning authentication: passed in 9 seconds.
- Live deployment authentication: passed in 12 seconds.
- Manual approval gate: verified.
- Remote state access: verified for both roles.

Successful GitHub Actions run: 46378045465

No Terraform apply was executed.

## Troubleshooting

The first two OIDC verification runs failed because
the original trust policy expected a name-only subject.

Live token diagnostics revealed repository owner and
repository IDs embedded in the GitHub subject.

Both trust policies were corrected and validated.
The third verification run succeeded.

Temporary token claim diagnostics were removed.

## Known Limitations

- Deployment policies retain broader API Gateway and
  CloudFront permissions.
- Planning permissions include state access and lock writes.
- IAM simulations are targeted, not exhaustive.
- Third-party GitHub Actions use version tags rather
  than immutable commit SHAs.
- The credentials action has a Node.js deprecation warning.
- Single-maintainer self-approval is permitted.
- Automated Terraform planning and deployment remain
  subsequent Phase 9 milestones.

## Cost

IAM roles, policies and OIDC authentication have no
additional direct AWS resource charges.
