import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

root = Path.cwd()
count = 0

with tempfile.TemporaryDirectory(prefix="alph-report-e2e-") as tmp:
    repo = Path(tmp)

    for name in ("scripts", "tests", "app"):
        (repo / name).mkdir()

    for name in (
        "test.sh", "test_ci.sh", "test_runner.py",
        "ci_report.sh", "ci_summary.py",
        "git_changes.py", "dependency_resolver.py"
    ):
        shutil.copy2(root / "scripts" / name,
                     repo / "scripts" / name)

    shutil.copy2(root / ".gitignore", repo / ".gitignore")

    registry = json.loads(
        (root / "tests/registry.json").read_text()
    )

    local = next(
        s for s in registry["suites"]
        if s["id"] == "unit.monitor"
    )

    live = next(
        s for s in registry["suites"]
        if s["id"] == "integration.dashboard-api"
    )

    local["command"] = [
        "@python", "-c",
        "print('Ran 1 test'); print('OK')"
    ]
    local["expected_tests"] = 1

    live["command"] = [
        "@python", "-c",
        "raise RuntimeError('LIVE MUST NOT EXECUTE')"
    ]

    registry["suites"] = [local, live]

    registry_path = repo / "tests/registry.json"

    def save_registry():
        registry_path.write_text(json.dumps(registry))

    save_registry()

    (repo / "README.md").write_text("# Baseline\n")
    (repo / "app/lambda_function.py").write_text("# Monitor\n")

    env = dict(os.environ)

    for key in (
        "ALPH_TEST_REPORT_DIR", "GITHUB_STEP_SUMMARY",
        "CI_REPORT_ID", "CI_BASE_SHA",
        "CI_TEST_MODE", "CI_TEST_TAG"
    ):
        env.pop(key, None)

    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["AWS_EC2_METADATA_DISABLED"] = "true"

    def run(args, extra=None):
        return subprocess.run(
            args, cwd=repo,
            env={**env, **(extra or {})},
            capture_output=True, text=True, timeout=30
        )

    def git(*args):
        result = run(["git", *args])
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    def passed(name):
        global count
        count += 1
        print(f"[PASS] {name}")

    git("init", "-q")
    git("config", "user.name", "Reporting Acceptance")
    git("config", "user.email", "ci@example.invalid")
    git("config", "commit.gpgsign", "false")
    git("add", ".")
    git("commit", "-qm", "Baseline")
    base = git("rev-parse", "HEAD")

    def execute(name, status, rc, extra=None):
        settings = {
            "GITHUB_EVENT_NAME": "push",
            "CI_REPORT_ID": name,
            **(extra or {})
        }

        result = run(
            ["bash", "scripts/ci_report.sh"], settings
        )

        assert result.returncode == rc, (
            name, result.stdout, result.stderr
        )

        directory = repo / "build/ci-reporting" / name

        metadata = json.loads(
            (directory / "execution.json").read_text()
        )

        assert metadata["status"] == status, metadata
        assert metadata["final_exit_code"] == rc

        destination = directory / "github-step-summary.md"

        summary = run(
            ["python3", "scripts/ci_summary.py", name],
            {"GITHUB_STEP_SUMMARY": str(destination)}
        )

        assert summary.returncode == 0, (
            summary.stdout, summary.stderr
        )

        content = (directory / "summary.md").read_text()

        assert f"Overall status: {status}" in content
        assert destination.read_text() == content + "\n"

        passed(f"{name}: execution={rc}, summary={status}")

        return directory

    success = execute("success", "PASS", 0)

    local["command"] = [
        "@python", "-c",
        "print('Ran 1 test'); raise SystemExit(1)"
    ]
    save_registry()

    execute("failure", "FAIL", 1)

    local["command"] = [
        "@python", "-c",
        "print('Ran 1 test'); print('OK')"
    ]
    save_registry()

    git("reset", "--hard", base)
    (repo / "README.md").write_text("# Updated\n")
    git("add", "README.md")
    git("commit", "-qm", "Documentation update")

    assert git("status", "--porcelain") == "", (
        "Fixture contamination",
        git("status", "--porcelain")
    )

    changed = git("diff", "--name-only", base, "HEAD")
    assert changed == "README.md", changed

    print("[PASS] Documentation fixture isolation")


    execute(
        "documentation", "NO TESTS REQUIRED", 0,
        {
            "GITHUB_EVENT_NAME": "pull_request",
            "CI_BASE_SHA": base
        }
    )

    execute(
        "invalid-config", "ERROR", 2,
        {
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "CI_TEST_MODE": "invalid"
        }
    )

    (repo / "app/lambda_function.py").write_text("# Updated\n")

    (repo / "app/dashboard.py").write_text("# Dashboard change\n")

    blocked = execute(
        "blocked-live", "PASS", 0,
        {
            "GITHUB_EVENT_NAME": "pull_request",
            "CI_BASE_SHA": base
        }
    )

    report = json.loads((blocked / "report.json").read_text())

    assert report["blocked"] == 1, report
    assert report["passed"] == 1, report
    assert not (blocked / "integration.dashboard-api.log").exists()

    passed("Live suite blocked without execution")

    original = (success / "report.json").read_bytes()

    result = run(
        ["bash", "scripts/ci_report.sh"],
        {
            "GITHUB_EVENT_NAME": "push",
            "CI_REPORT_ID": "success"
        }
    )

    assert result.returncode == 2
    assert (success / "report.json").read_bytes() == original

    passed("Duplicate execution ID rejected")

    (success / "report.json").write_text("invalid JSON")

    result = run(
        ["python3", "scripts/ci_summary.py", "success"]
    )

    assert result.returncode == 2
    assert "Overall status: ERROR" in result.stdout

    passed("Corrupted report rejected")

    (success / "report.json").unlink()

    result = run(
        ["python3", "scripts/ci_summary.py", "success"]
    )

    assert result.returncode == 2
    assert "Overall status: ERROR" in result.stdout

    passed("Missing report rejected")

assert count == 9, count
print(f"Reporting end-to-end acceptance: {count}/9 PASS")
