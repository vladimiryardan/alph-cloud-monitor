import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

root = Path.cwd()

def run(args, cwd, env=None):
    return subprocess.run(
        args, cwd=cwd, env=env,
        capture_output=True, text=True, timeout=30
    )

with tempfile.TemporaryDirectory(
    prefix="alph-ci-acceptance-"
) as tmp:
    repo = Path(tmp)

    for name in ["scripts", "tests"]:
        (repo / name).mkdir()

    for name in [
        "test.sh", "test_ci.sh", "test_runner.py",
        "git_changes.py", "dependency_resolver.py"
    ]:
        shutil.copy2(
            root / "scripts" / name,
            repo / "scripts" / name
        )

    shutil.copy2(
        root / "tests/registry.json",
        repo / "tests/registry.json"
    )

    def git(*args):
        result = run(["git", *args], repo)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    shutil.copy2(root / ".gitignore", repo / ".gitignore")

    git("init", "-q")
    git("config", "user.name", "CI Acceptance")
    git("config", "user.email", "ci@example.invalid")
    git("config", "commit.gpgsign", "false")

    (repo / "app").mkdir()
    (repo / "app/lambda_function.py").write_text("# baseline\n")
    (repo / "app/dashboard.py").write_text("# baseline\n")
    (repo / "README.md").write_text("# baseline\n")

    git("add", ".")
    git("commit", "-qm", "Acceptance baseline")
    base = git("rev-parse", "HEAD")

    def reset():
        git("reset", "--hard", base)
        git("clean", "-fd")

    def scenario(
        name, event="pull_request",
        changed=None, sha=None,
        mode="local", tag="", extra=(),
        expected_rc=0, required=(),
        forbidden=(), eligible=None
    ):
        reset()

        if changed:
            path = repo / changed
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as file:
                file.write("\n# acceptance change\n")
            git("add", ".")
            git("commit", "-qm", name)

        env = dict(os.environ)
        env.update({
            "GITHUB_EVENT_NAME": event,
            "CI_BASE_SHA": base if sha is None else sha,
            "CI_TEST_MODE": mode,
            "CI_TEST_TAG": tag
        })

        result = run(
            ["bash", "scripts/test_ci.sh", "--dry-run", *extra],
            repo, env
        )

        output = result.stdout + result.stderr

        assert result.returncode == expected_rc, (
            name, result.returncode, output
        )

        for value in required:
            assert value in output, (name, value, output)

        for value in forbidden:
            assert value not in output, (name, value, output)

        if eligible is not None:
            assert re.search(
                rf"Eligible suites: {eligible}\b", output
            ), (name, output)

        print(f"[PASS] {name} (exit {result.returncode})")

        for line in output.splitlines():
            if line.startswith((
                "CI selection:", "Eligible suites:",
                "Blocked suites:", "[SELECTED]",
                "Overall status", "Reason:"
            )):
                print(" ", line)

    scenario(
        "Monitor change with shared DynamoDB dependency",
        changed="app/lambda_function.py",
        required=(
            "[SELECTED] unit.monitor",
            "[SELECTED] unit.handler",
            "[SELECTED] unit.dynamodb",
            "[SELECTED] unit.notifications",
            "[SELECTED] unit.dashboard",
            "Changed files: 1",
            "Fallback files: 0"
        ),
        forbidden=(
            "[SELECTED] unit.aggregation",
            "[SELECTED] unit.chart",
            "[SELECTED] unit.consolidated",
            "[SELECTED] unit.jwt"
        ),
        eligible=5
    )

    scenario(
        "Dashboard change with aggregation and JWT dependencies",
        changed="app/dashboard.py",
        required=(
            "[SELECTED] unit.dashboard",
            "[SELECTED] unit.aggregation",
            "[SELECTED] unit.chart",
            "[SELECTED] unit.consolidated",
            "[SELECTED] unit.jwt",
            "Changed files: 1",
            "Fallback files: 0"
        ),
        forbidden=(
            "[SELECTED] unit.monitor",
            "[SELECTED] unit.handler",
            "[SELECTED] unit.dynamodb",
            "[SELECTED] unit.notifications"
        ),
        eligible=5
    )

    scenario(
        "Documentation-only change",
        changed="README.md",
        forbidden=("[SELECTED]",)
    )

    scenario(
        "Unknown source fallback",
        changed="unknown_component.py",
        required=("[SELECTED] unit.monitor",
                  "[SELECTED] unit.dashboard"),
        eligible=15
    )

    scenario(
        "Testing framework change",
        changed="scripts/test_runner.py",
        eligible=15
    )

    scenario(
        "Missing base SHA",
        sha="",
        required=("CI selection: local fallback",),
        eligible=15
    )

    scenario(
        "Invalid base SHA",
        sha="0" * 40,
        required=("CI selection: local fallback",),
        eligible=15
    )

    scenario(
        "Push to main",
        event="push",
        eligible=15
    )

    scenario(
        "Manual local",
        event="workflow_dispatch",
        eligible=15
    )

    scenario(
        "Manual unit tag",
        event="workflow_dispatch",
        mode="tagged", tag="unit",
        eligible=11
    )

    scenario(
        "Unauthorized live tag",
        event="workflow_dispatch",
        mode="tagged", tag="live",
        expected_rc=2
    )

    scenario(
        "Unauthorized runner argument",
        event="push",
        extra=("--allow-live",),
        expected_rc=2
    )

    scenario(
        "Unknown event",
        event="schedule",
        expected_rc=2
    )

print("CI selection scenarios: 13/13 PASS")
