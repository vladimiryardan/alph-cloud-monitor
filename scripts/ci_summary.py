"""Generate a safe Markdown summary of a CI execution."""

import argparse
import html
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

STATUSES = {
    "PASS", "FAIL", "ERROR", "NO TESTS REQUIRED"
}

COUNTERS = (
    "matched", "eligible", "passed", "failed",
    "blocked", "skipped", "observed_unit_tests"
)


def safe(value):
    text = " ".join(str(value).split())[:200]
    text = html.escape(text, quote=True)
    return re.sub(r"([\\|`*_\[\]~!])", r"\\\1", text)


def read_json(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    return data


def validate_report(report):
    if report["status"] not in STATUSES - {"ERROR"}:
        raise ValueError("Invalid report status")

    for key in COUNTERS:
        value = report[key]
        if type(value) is not int or value < 0:
            raise ValueError("Invalid report counter")

    results = report["results"]

    if not isinstance(results, list):
        raise ValueError("Invalid suite results")

    counts = {"PASS": 0, "FAIL": 0, "BLOCKED": 0}

    for item in results:
        counts[item["status"]] += 1
        if not isinstance(item["id"], str):
            raise ValueError("Invalid suite identifier")

    counter_fields = {
        "PASS": "passed",
        "FAIL": "failed",
        "BLOCKED": "blocked",
    }

    for status, field in counter_fields.items():
        if counts[status] != report[field]:
            raise ValueError("Suite count mismatch")

    if report["matched"] != (
        report["eligible"] + report["blocked"]
    ):
        raise ValueError("Matched count mismatch")

    if report["eligible"] != (
        report["passed"] + report["failed"] + report["skipped"]
    ):
        raise ValueError("Eligible count mismatch")

    if report["status"] == "PASS" and (
        not report["passed"] or report["failed"]
        or report["skipped"]
    ):
        raise ValueError("Invalid successful report")

    if report["status"] == "NO TESTS REQUIRED" and (
        any(report[key] for key in COUNTERS) or results
    ):
        raise ValueError("Invalid zero-test report")


def generate(directory):
    lines = ["# ALPH Cloud Monitor - CI Verification", ""]
    metadata = {}
    report = None
    errors = []

    try:
        metadata = read_json(directory / "execution.json")

        status = metadata["status"]
        rc = metadata["final_exit_code"]

        if status not in STATUSES or type(rc) is not int:
            raise ValueError("Invalid execution metadata")

        if (rc == 0) != (
            status in {"PASS", "NO TESTS REQUIRED"}
        ):
            raise ValueError("Execution status mismatch")

    except (OSError, ValueError, KeyError, TypeError):
        status = "ERROR"
        rc = None
        errors.append("Missing or invalid execution metadata")

    path = directory / "report.json"

    if path.is_file():
        try:
            report = read_json(path)
            validate_report(report)

            if status != "ERROR" and report["status"] != status:
                raise ValueError("Report status mismatch")

        except (OSError, ValueError, KeyError, TypeError):
            report = None
            errors.append("Invalid or inconsistent test report")

    elif status != "ERROR":
        errors.append("Expected test report is missing")

    if errors:
        status = "ERROR"

    lines.extend([
        f"**Overall status: {status}**",
        "",
        "| Execution detail | Value |",
        "|---|---|",
        f"| Execution ID | {safe(directory.name)} |",
        f"| Event | {safe(metadata.get('event', 'Unknown'))} |",
        f"| Final exit code | {safe(rc)} |",
        ""
    ])

    if report is not None:
        lines.extend([
            "## Verification totals",
            "",
            "| Metric | Count |",
            "|---|---:|"
        ])

        for key in COUNTERS:
            label = key.replace("_", " ").title()
            lines.append(f"| {label} | {report[key]} |")

        lines.extend(["", "## Suite results", ""])

        if report["results"]:
            lines.extend([
                "| Suite | Status | Exit code |",
                "|---|---|---:|"
            ])

            for item in report["results"]:
                lines.append(
                    f"| {safe(item['id'])} | "
                    f"{safe(item['status'])} | "
                    f"{safe(item.get('exit_code'))} |"
                )
        else:
            lines.append("No test suites were executed.")

        changes = report.get("git_changes")

        if isinstance(changes, dict):
            lines.extend([
                "",
                "## Change detection",
                "",
                f"Changed files: {safe(changes.get('total_changed', 0))}"
            ])

    if status == "ERROR":
        lines.extend(["", "## Diagnostics", ""])

        for error in errors:
            lines.append(f"- {error}")

        if metadata.get("reporting_error"):
            lines.append("- Execution reported a collection error.")

        if not errors and not metadata.get("reporting_error"):
            lines.append("- Execution did not complete successfully.")

    lines.extend([
        "",
        "Detailed execution and suite logs are retained separately.",
        ""
    ])

    return "\n".join(lines), errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("execution_id")
    args = parser.parse_args()

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}",
        args.execution_id
    ):
        return 2

    base = (ROOT / "build/ci-reporting").resolve()
    directory = (base / args.execution_id).resolve()

    if directory.parent != base or not directory.is_dir():
        return 2

    summary, errors = generate(directory)

    (directory / "summary.md").write_text(
        summary, encoding="utf-8"
    )

    destination = os.environ.get("GITHUB_STEP_SUMMARY")

    if destination:
        with open(destination, "a", encoding="utf-8") as file:
            file.write(summary + "\n")

    print(summary)

    return 2 if errors else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError):
        print("Summary generation failed", file=sys.stderr)
        sys.exit(2)
