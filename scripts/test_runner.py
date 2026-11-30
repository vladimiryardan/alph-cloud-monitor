"""Central ALPH Cloud Monitor test execution engine."""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time

from datetime import datetime, timezone
from pathlib import Path

from git_changes import detect_changes
from dependency_resolver import resolve_dependencies

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "tests/registry.json"


def arguments():
    p = argparse.ArgumentParser(
        description="ALPH Cloud Monitor test runner"
    )

    p.add_argument("--list", action="store_true")
    p.add_argument("--tag", action="append", default=[])
    p.add_argument("--id", action="append", default=[])
    p.add_argument("--exclude", action="append", default=[])
    p.add_argument("--match", choices=["any", "all"],
                   default="any")
    p.add_argument("--changed", action="store_true")
    p.add_argument("--base")
    p.add_argument("--full", action="store_true")
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--allow-live", action="store_true")
    p.add_argument("--allow-admin", action="store_true")
    p.add_argument("--allow-interactive", action="store_true")

    return p.parse_args()


def load_registry():
    registry = json.loads(REGISTRY.read_text())

    if registry["schema_version"] != 1:
        raise ValueError("Unsupported registry version")

    suites = registry["suites"]
    known = set().union(
        *map(set, registry["tag_taxonomy"].values())
    )
    ids = set()

    for suite in suites:
        sid = suite["id"]
        tags = set(suite["tags"])

        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", sid):
            raise ValueError(f"Invalid suite ID: {sid}")

        if sid in ids:
            raise ValueError(f"Duplicate suite ID: {sid}")

        if not tags <= known:
            raise ValueError(f"Unknown registry tags: {sid}")

        if not suite["command"]:
            raise ValueError(f"Empty command: {sid}")

        if not all(isinstance(x, str) for x in suite["command"]):
            raise ValueError(f"Invalid command: {sid}")

        if suite["timeout_seconds"] <= 0:
            raise ValueError(f"Invalid timeout: {sid}")

        if ("local" in tags) == ("live" in tags):
            raise ValueError(f"Invalid execution scope: {sid}")

        if "aws" in tags and "live" not in tags:
            raise ValueError(f"Invalid AWS scope: {sid}")

        if "admin" in tags and "aws" not in tags:
            raise ValueError(f"Invalid admin scope: {sid}")

        ids.add(sid)

    return suites, known, ids


def select_suites(suites, args):
    selected = []
    requested = set(args.tag)

    if args.smoke:
        requested.add("smoke")

    for suite in suites:
        tags = set(suite["tags"])

        if tags & set(args.exclude):
            continue

        if args.full:
            match = not tags & {
                "interactive", "admin", "benchmark", "mutating"
            }

        elif requested or args.id:
            tag_match = bool(requested) and (
                requested <= tags
                if args.match == "all"
                else bool(requested & tags)
            )

            match = tag_match or suite["id"] in args.id

        else:
            match = suite["default"]

        if match:
            selected.append(suite)

    return selected


def blocked_reason(suite, args):
    tags = set(suite["tags"])

    if not suite["enabled"]:
        return suite.get("disabled_reason", "Disabled")

    if "mutating" in tags:
        return "Mutating tests are not supported"

    if "live" in tags and not args.allow_live:
        return "Requires --allow-live"

    if "admin" in tags and not args.allow_admin:
        return "Requires --allow-admin"

    if "interactive" in tags:
        if not args.allow_interactive:
            return "Requires --allow-interactive"

        if not sys.stdin.isatty():
            return "Interactive terminal required"

    if "benchmark" in tags:
        if suite["id"] not in args.id and "benchmark" not in args.tag:
            return "Explicit benchmark selection required"

    return None


def live_environment():
    env_file = ROOT / ".env"

    if not env_file.is_file():
        raise RuntimeError("Live tests require .env")

    command = [
        "bash", "-c",
        'set -a; source "$1" || exit 1; set +a; env -0',
        "bash", str(env_file),
    ]

    result = subprocess.run(
        command, cwd=ROOT, capture_output=True,
        check=True, timeout=15,
    )

    env = {}

    for item in result.stdout.split(b"\0"):
        if b"=" in item:
            key, value = item.split(b"=", 1)
            env[os.fsdecode(key)] = os.fsdecode(value)

    env.update(AWS_PAGER="", GIT_PAGER="cat", PAGER="cat")

    if env.get("AWS_PROFILE") != "alph-cloud-monitor":
        raise RuntimeError("Unexpected deployment profile")

    if env.get("AWS_REGION") != "ap-northeast-1":
        raise RuntimeError("Unexpected AWS region")

    identity = subprocess.run(
        ["aws", "sts", "get-caller-identity",
         "--query", "Arn", "--output", "text"],
        env=env, cwd=ROOT, capture_output=True,
        text=True, check=True, timeout=30,
    )

    expected = (
        "arn:aws:iam::789655958476:"
        "user/alph-cloud-monitor-deployer"
    )

    if identity.stdout.strip() != expected:
        raise RuntimeError("Unexpected deployment identity")

    return env


def execute(suite, env, directory):
    command = [
        sys.executable if arg == "@python" else arg
        for arg in suite["command"]
    ]

    tags = set(suite["tags"])
    interactive = "interactive" in tags
    logfile = directory / f"{suite['id']}.log"
    start = time.monotonic()

    result = {
        "id": suite["id"],
        "status": "FAIL",
        "exit_code": None,
        "expected_tests": suite["expected_tests"],
        "log": None if interactive else str(logfile),
    }

    process = None

    try:
        with open(logfile, "w", encoding="utf-8") as log:
            if interactive:
                process = subprocess.Popen(
                    command, cwd=ROOT, env=env
                )
            else:
                process = subprocess.Popen(
                    command, cwd=ROOT, env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )

            try:
                rc = process.wait(
                    timeout=suite["timeout_seconds"]
                )
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
                if interactive:
                    process.kill()
                else:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

                process.wait()
                rc = 124 if isinstance(
                    exc, subprocess.TimeoutExpired
                ) else 130

        if interactive:
            logfile.unlink(missing_ok=True)

        result["exit_code"] = rc
        result["status"] = "PASS" if rc == 0 else "FAIL"

        if rc == 124:
            result["reason"] = "Suite timed out"
        elif rc == 130:
            result["reason"] = "Execution interrupted"

        if rc == 0 and "unit" in tags:
            content = logfile.read_text(errors="replace")
            match = re.search(r"Ran (\d+) tests?", content)
            actual = int(match.group(1)) if match else None

            result["observed_tests"] = actual

            if actual != suite["expected_tests"]:
                result["status"] = "FAIL"
                result["reason"] = "Unit test count mismatch"

    except OSError as exc:
        result["reason"] = type(exc).__name__
        result["exit_code"] = 127

    result["duration_seconds"] = round(
        time.monotonic() - start, 3
    )

    return result


def create_report_directory():
    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    override = os.environ.get("ALPH_TEST_REPORT_DIR")

    if override:
        base = (ROOT / "build/ci-reporting").resolve()
        directory = Path(override).resolve()

        if directory.parent != base or not directory.is_dir():
            raise ValueError("Invalid CI report directory")

        if (directory / "report.json").exists():
            raise ValueError("CI report already exists")
    else:
        directory = ROOT / "build/test-runs" / stamp
        directory.mkdir(parents=True, exist_ok=False)
    return directory


def main():
    start = time.monotonic()
    args = arguments()
    suites, known, ids = load_registry()

    unknown = (set(args.tag) | set(args.exclude)) - known

    if unknown:
        raise ValueError(f"Unknown tags: {sorted(unknown)}")

    if set(args.id) - ids:
        raise ValueError("Unknown suite ID")

    if args.full and (args.tag or args.id or args.smoke):
        raise ValueError("--full cannot combine with selectors")

    if args.list:
        for suite in suites:
            state = "enabled" if suite["enabled"] else "disabled"
            print(
                f"{suite['id']:38} {state:8} "
                f"{','.join(suite['tags'])}"
            )
        return 0

    if args.base and not args.changed:
        raise ValueError("--base requires --changed")

    change_report = None
    dependency_report = None

    if args.changed:
        if args.full or args.tag or args.id or args.smoke:
            raise ValueError(
                "--changed cannot combine with other selectors"
            )

        try:
            change_report = detect_changes(base=args.base)
        except (subprocess.SubprocessError, OSError) as exc:
            raise ValueError(
                f"Git detection failed: {type(exc).__name__}"
            ) from exc

        dependency_report = resolve_dependencies(
            change_report["changed"], suites
        )

        selected_ids = set(dependency_report["selected_ids"])

        selected = [
            s for s in suites
            if s["id"] in selected_ids
            and not set(s["tags"]) & set(args.exclude)
        ]

        print("=== CHANGE DETECTION ===")
        print(f"Changed files: {change_report['total_changed']}")

        for file, detail in dependency_report["explanations"].items():
            print(f"  {file}: {detail['reason']}")

        print(
            "Fallback files:",
            len(dependency_report["fallback_files"])
        )
        print(
            "Documentation files:",
            len(dependency_report["ignored_files"])
        )

        for file in dependency_report["local_coverage_gaps"]:
            print(f"[COVERAGE GAP] No local suite: {file}")

        if not selected_ids:
            if not args.dry_run:
                directory = create_report_directory()

                report = {
                    "status": "NO TESTS REQUIRED",
                    "matched": 0,
                    "eligible": 0,
                    "passed": 0,
                    "failed": 0,
                    "blocked": 0,
                    "skipped": 0,
                    "observed_unit_tests": 0,
                    "duration_seconds": round(
                        time.monotonic() - start, 3
                    ),
                    "results": [],
                    "git_changes": change_report,
                    "dependencies": dependency_report,
                }

                (directory / "report.json").write_text(
                    json.dumps(report, indent=2) + "\n"
                )

                print(
                    f"Report: {directory / 'report.json'}"
                )

            print("\n============================================")
            print(" FINAL VERIFICATION OVERVIEW")
            print("============================================")
            print("Matched suites : 0")
            print("Tests executed : 0")
            print("Overall status : NO TESTS REQUIRED")
            print("============================================")
            return 0

    else:
        selected = select_suites(suites, args)

    if not selected:
        raise ValueError("No suites matched selection")

    eligible = []
    blocked = []

    for suite in selected:
        reason = blocked_reason(suite, args)

        if reason:
            blocked.append({
                "id": suite["id"],
                "status": "BLOCKED",
                "reason": reason,
                "exit_code": None,
            })
        else:
            eligible.append(suite)

    print("=== TEST SELECTION ===")

    for suite in eligible:
        print(f"[SELECTED] {suite['id']}")

    for item in blocked:
        print(f"[BLOCKED] {item['id']}: {item['reason']}")

    print(f"Matched suites: {len(selected)}")
    print(f"Eligible suites: {len(eligible)}")
    print(f"Blocked suites: {len(blocked)}")

    if args.dry_run:
        print("Dry run: no tests executed")
        return 0

    directory = create_report_directory()

    results = []
    local_env = os.environ.copy()
    live_env = None
    live_error = None

    for suite in eligible:
        tags = set(suite["tags"])
        env = local_env.copy()

        if "live" in tags:
            if live_env is None and live_error is None:
                try:
                    live_env = live_environment()
                except Exception as exc:
                    live_error = type(exc).__name__

            if live_error:
                results.append({
                    "id": suite["id"],
                    "status": "FAIL",
                    "exit_code": None,
                    "reason": f"Live preflight: {live_error}",
                })
                continue

            env = live_env.copy()

            if suite["id"] in {
                "integration.dashboard-api",
                "benchmark.dashboard-api",
            }:
                try:
                    output = subprocess.run(
                        ["terraform", "-chdir=terraform",
                         "output", "-raw", "dashboard_api_url"],
                        cwd=ROOT, env=env, capture_output=True,
                        text=True, check=True, timeout=30,
                    )
                    env["DASHBOARD_API_URL"] = output.stdout.strip()
                except Exception as exc:
                    results.append({
                        "id": suite["id"],
                        "status": "FAIL",
                        "exit_code": None,
                        "reason": type(exc).__name__,
                    })
                    continue

        print(f"[RUN] {suite['id']}", flush=True)
        result = execute(suite, env, directory)
        results.append(result)

        print(
            f"[{result['status']}] {suite['id']} "
            f"(exit {result['exit_code']})",
            flush=True,
        )

        if result["exit_code"] == 130:
            break

    passed = sum(r["status"] == "PASS" for r in results)
    failed = sum(r["status"] == "FAIL" for r in results)
    observed = sum(
        r.get("observed_tests") or 0 for r in results
    )

    skipped = len(eligible) - len(results)

    required_blocked = any(
        item["id"] in args.id for item in blocked
    )

    overall = (
        "PASS" if results and not failed
        and not skipped and not required_blocked
        else "FAIL"
    )

    report = {
        "status": overall,
        "matched": len(selected),
        "eligible": len(eligible),
        "passed": passed,
        "failed": failed,
        "blocked": len(blocked),
        "skipped": skipped,
        "observed_unit_tests": observed,
        "duration_seconds": round(time.monotonic() - start, 3),
        "results": results + blocked,
        "git_changes": change_report,
        "dependencies": dependency_report,
    }

    (directory / "report.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )

    print("\n============================================")
    print(" FINAL VERIFICATION OVERVIEW")
    print("============================================")

    for item in results + blocked:
        print(
            f"{item['id']:38} {item['status']:8} "
            f"(exit {item['exit_code']})"
        )
        if item.get("reason"):
            print(f"  Reason: {item['reason']}")

    print("\n=== FAILED CHECK DETAILS ===")

    if not failed:
        print("None")

    for item in results:
        if item["status"] != "FAIL":
            continue

        print(f"--- {item['id']} ---")
        if item.get("log"):
            path = Path(item["log"])
            if path.exists():
                print("\n".join(
                    path.read_text(errors="replace")
                    .splitlines()[-15:]
                ))

    print(f"\nMatched suites : {len(selected)}")
    print(f"Eligible suites: {len(eligible)}")
    print(f"Passed         : {passed}")
    print(f"Failed         : {failed}")
    print(f"Blocked        : {len(blocked)}")
    print(f"Not executed   : {skipped}")
    print(f"Unit tests     : {observed}")
    print(f"Duration       : {report['duration_seconds']}s")
    print(f"Report         : {directory / 'report.json'}")
    print(f"Overall status : {overall}")
    print("============================================")

    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError) as exc:
        print(f"Runner error: {exc}", file=sys.stderr)
        raise SystemExit(2)
