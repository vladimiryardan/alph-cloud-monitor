# Ansible Local and GitHub OIDC Authentication

## Overview

The ALPH Cloud Monitor deployment playbook supports local
AWS profile authentication and temporary GitHub OIDC
credentials without maintaining separate deployment playbooks.

## Authentication modes

| Mode | Identity | Apply |
|---|---|---|
| local | alph-cloud-monitor-deployer | Explicit opt-in |
| oidc-plan | alph-cloud-monitor-github-plan | Prohibited |
| oidc-deploy | alph-cloud-monitor-github-deploy | Explicit opt-in |

Local authentication remains the default.

## Local authentication verification

Run from the project root in WSL:

    export ANSIBLE_CONFIG="$PWD/ansible.cfg"
    export AWS_PAGER="" GIT_PAGER=cat PAGER=cat

    ansible-playbook ansible/deploy.yml \
      -e aws_auth_mode=local \
      -e '{"aws_authentication_only":true}'

## GitHub authentication

The AWS OIDC Verification workflow uses temporary credentials
and verifies both approved IAM roles through Ansible.

The deployment role requires manual approval through the
protected GitHub dev environment.

OIDC execution does not require a local AWS profile or .env
file for authentication.

## Security controls

- Explicit authentication mode validation.
- Strict AWS account and identity validation.
- Local credential conflict rejection.
- Required temporary credentials for OIDC execution.
- AWS profile rejection in OIDC mode.
- Apply prohibition in planning mode.
- Planning termination before deployment smoke tests.
- Raw Terraform plan and apply output suppressed in OIDC mode.
- Authentication-only execution for isolated verification.

Terraform state, saved plans and raw logs must not be
published as public GitHub artifacts.

## Verification results

Verified on November 30, 2026.

Implementation commit: 1060b8b

Local runtime verification: 6/6 passed in 20 seconds.

- Valid local identity accepted.
- Invalid authentication mode rejected.
- Planning apply request rejected.
- Missing OIDC credentials rejected.
- Conflicting local credentials rejected.
- Incorrect AWS identity rejected.

GitHub AWS OIDC Verification run 4:

- Run ID: 46380120744
- Planning role: PASS, 23 seconds.
- Deployment role: PASS, 17 seconds.
- Manual dev environment approval: confirmed.
- Total duration: 1 minute 37 seconds.

No IAM changes or Terraform apply were performed.

## Remaining integration work

- Full Terraform planning through GitHub Actions.
- Secure CI configuration of required Terraform variables.
- Controlled deployment and post-deployment verification.
- Runtime verification of Python API temporary credentials.
- Review remaining public workflow output exposure.
- Review GitHub workflow warnings and action SHA pinning.

The centralized live test runner remains local-only.
Authentication verification does not establish successful
Terraform planning or deployment.

## Next milestone

Phase 9.5: Automated Terraform planning.
