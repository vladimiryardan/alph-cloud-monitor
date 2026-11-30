# ALPH Cloud Monitor Testing Framework

## Architecture

- tests/registry.json: centralized suite registry
- scripts/test.sh: unified Bash entry point
- scripts/test_runner.py: execution and reporting
- scripts/git_changes.py: Git change detection
- scripts/dependency_resolver.py: dependency selection
- scripts/test_ci.sh: CI event selection
- scripts/ci_report.sh: CI report collection
- scripts/ci_summary.py: Markdown summaries
- scripts/ci_artifact_security.py: artifact screening
- ansible/test.yml: Ansible testing entry point

## Standard commands

Run from the repository root using WSL Bash.

    bash scripts/test.sh
    bash scripts/test.sh --list
    bash scripts/test.sh --tag unit
    bash scripts/test.sh --tag dashboard --dry-run
    bash scripts/test.sh --changed --dry-run
    bash scripts/test.sh --changed --base origin/main
    bash scripts/test.sh --smoke --dry-run
    bash scripts/test.sh --full --dry-run

Multiple tags use OR matching by default.
Use --match all for AND matching.

## Execution safety

Default execution selects local tests.
Live, admin and interactive tests require explicit flags.
Disabled and mutating suites cannot execute.
Review blocked suites and dry-run selections.

## GitHub Actions

- Push: mandatory default local tests
- Pull request: dependency-aware local selection
- Invalid base: default local fallback
- Documentation-only changes: no tests required
- Manual execution: local or approved local tag

CI uses read-only repository permissions and does not
intentionally authenticate to AWS or deploy infrastructure.

## Reports

Local reports: build/test-runs/
CI reports: build/ci-reporting/

Approved JSON and Markdown artifacts are screened
before publication. Raw execution logs are excluded.
Artifact retention is seven days.

## Ansible integration

    ansible-playbook ansible/test.yml

Deployment requires successful centralized local
validation before infrastructure planning.

## Acceptance baseline

Verified November 30, 2026:

- Registered suites: 25
- Enabled suites: 24
- Default local suites: 15
- Unit tests: 108 passing
- Event-selection scenarios: 13 passing
- Reporting acceptance checks: 123 passing
- Final acceptance groups: 7 passing
- Final local acceptance duration: 78 seconds
- GitHub CI run 7: PASS in 39 seconds
- Six consecutive successful CI runs

## Framework acceptance

    python3 tests/acceptance/ci_selection.py
    python3 tests/acceptance/reporting_e2e.py

These isolated acceptance tests are separate from
the default application suites.

## Deferred improvements

- Immutable GitHub Actions SHA references
- Additional artifact scanner hardening
- Expired-token and cross-user authentication tests
- Legacy CloudFront integration suite updates
- Blocked-suite and zero-selection exit semantics

Pattern-based screening is not a complete secret audit.
Credential isolation is not a network sandbox.
Live AWS regression remains separate from local CI.
