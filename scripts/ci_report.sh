#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export AWS_PAGER="" GIT_PAGER=cat PAGER=cat
export PYTHONDONTWRITEBYTECODE=1
export AWS_EC2_METADATA_DISABLED=true

umask 077

if [[ $# -ne 0 ]]; then
    echo "CI reporting wrapper accepts no arguments" >&2
    exit 2
fi

RUN_ID="${CI_REPORT_ID:-local-$(date -u +%Y%m%dT%H%M%S)-$$}"

if [[ ! "$RUN_ID" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]{0,100}$ ]]; then
    echo "Invalid CI report identifier" >&2
    exit 2
fi

BASE="$ROOT/build/ci-reporting"
mkdir -p "$BASE"

DIRECTORY="$BASE/$RUN_ID"

if ! mkdir "$DIRECTORY"; then
    echo "Cannot create unique CI report directory" >&2
    exit 2
fi

export ALPH_TEST_REPORT_DIR="$DIRECTORY"

START_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

set +e
bash scripts/test_ci.sh 2>&1 | tee "$DIRECTORY/execution.log"
PIPE_CODES=("${PIPESTATUS[@]}")
set -e

TEST_RC="${PIPE_CODES[0]}"
LOG_RC="${PIPE_CODES[1]}"

export CI_CAPTURE_TEST_RC="$TEST_RC"
export CI_CAPTURE_LOG_RC="$LOG_RC"
export CI_CAPTURE_START="$START_TIME"

set +e
python3 - <<'PY'
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

directory = Path(os.environ["ALPH_TEST_REPORT_DIR"])
test_rc = int(os.environ["CI_CAPTURE_TEST_RC"])
log_rc = int(os.environ["CI_CAPTURE_LOG_RC"])

report_path = directory / "report.json"
report_status = None
report_error = None

if report_path.is_file():
    try:
        report = json.loads(report_path.read_text())
        report_status = report["status"]

        expected = {
            0: {"PASS", "NO TESTS REQUIRED"},
            1: {"FAIL"},
        }

        if report_status not in expected.get(test_rc, set()):
            report_error = "Report and execution status mismatch"

    except (OSError, ValueError, KeyError, TypeError):
        report_error = "Invalid JSON report"

elif test_rc == 0:
    report_error = "Successful execution produced no report"

if log_rc:
    report_error = "Execution log capture failed"

final_rc = test_rc if test_rc else (2 if report_error else 0)

metadata = {
    "schema_version": 1,
    "execution_id": directory.name,
    "event": os.environ.get("GITHUB_EVENT_NAME", ""),
    "started_at": os.environ["CI_CAPTURE_START"],
    "finished_at": datetime.now(timezone.utc).isoformat(),
    "test_exit_code": test_rc,
    "log_exit_code": log_rc,
    "final_exit_code": final_rc,
    "report_present": report_path.is_file(),
    "report_status": report_status,
    "reporting_error": report_error,
    "status": (
        "ERROR" if report_error or test_rc not in (0, 1)
        else "FAIL" if test_rc
        else report_status
    ),
}

(directory / "execution.json").write_text(
    json.dumps(metadata, indent=2) + "\n",
    encoding="utf-8",
)

print("CI report directory:", directory)
print("Test exit code:", test_rc)
print("Final exit code:", final_rc)
print("Reporting status:", metadata["status"])

sys.exit(final_rc)
PY
REPORT_RC=$?
set -e

if [[ "$TEST_RC" -ne 0 ]]; then
    exit "$TEST_RC"
fi

exit "$REPORT_RC"
