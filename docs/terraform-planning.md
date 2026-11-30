# Automated Terraform Planning

## Architecture

GitHub Actions executes Terraform planning through
the existing Ansible deployment playbook.

- Workflow: .github/workflows/terraform-plan.yml
- Authentication: GitHub OIDC
- IAM role: alph-cloud-monitor-github-plan
- Execution mode: oidc-plan
- Trigger: manual dispatch from main
- Terraform version: 1.14.0
- AWS region: ap-northeast-1
- Remote state: S3 with native locking

## Security Controls

- No permanent AWS credentials required in GitHub.
- Planning role cannot apply infrastructure changes.
- Terraform apply explicitly disabled.
- Alert email supplied through a repository secret.
- Raw Terraform plans are not published.
- Planning execution restricted to main.
- Deployment smoke tests skipped in planning mode.

## Deterministic Lambda Packaging

WSL on a Windows-mounted filesystem exposed Python
source files with 0777 permissions, while Git tracked
the same files with mode 100644.

Different archive permissions produced inconsistent
Lambda package fingerprints across environments.

Both archive_file data sources now explicitly use:

    output_file_mode = "0644"

The reviewed correction updated two Lambda functions
without creating or destroying resources.

## Verification Results

Verified on November 30, 2026:

- Regular CI: PASS
- GitHub Terraform Plan #1: PASS, changes proposed
- Approved Lambda package deployment: PASS
- Post-deployment Ansible verification: PASS
- Local Terraform plan: exit 0
- GitHub Terraform Plan #2: exit 0
- Python and frontend tests: PASS
- Website monitoring: UP, HTTP 200
- Observed response time: 171.25 ms
- Dashboard hosted assets: 3/3 PASS
- Anonymous dashboard API: HTTP 401
- JWT authorization configuration: PASS

## Known Limitations

- Automatic planning triggers are not yet enabled.
- GitHub job summary does not distinguish plan exit
  code 0 from exit code 2.
- Planning result is available in sanitized task logs.
- Previously observed S3 auth.js metadata and tags
  drift remains unexplained; no update was proposed.
- Interactive Cognito login was not repeated.
- Controlled automated deployment is a separate phase.

## Status

Phase 9.5 implementation and live verification complete.
