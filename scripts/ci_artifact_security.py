import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

APPROVED = (
    "execution.json",
    "report.json",
    "summary.md",
)

MAX_BYTES = 5 * 1024 * 1024

PATTERNS = {
    "AWS access key": (
        r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
    ),
    "JWT token": (
        r"\beyJ[A-Za-z0-9_-]+\."
        r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"
    ),
    "Private key": (
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    ),
    "Authorization header": (
        r"(?i)\b(?:Bearer|Basic)\s+"
        r"[A-Za-z0-9+/_.=-]{8,}"
    ),
    "GitHub token": (
        r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}"
        r"|github_pat_[A-Za-z0-9_]{20,})\b"
    ),
    "Sensitive assignment": (
        r"""(?ix)
        \b(?:aws_secret_access_key|
        aws_session_token|password|passwd|
        client_secret|access_token|refresh_token|
        id_token|api_key|authorization)
        ["']?\s*[:=]\s*["']?
        [^\s"',}\]]{4,}
        """
    ),
}


SENSITIVE_KEYS = {
    "aws_access_key_id",
    "aws_secret_access_key",
    "aws_session_token",
    "password",
    "passwd",
    "client_secret",
    "access_token",
    "refresh_token",
    "id_token",
    "api_key",
    "authorization",
}


def inspect_decoded_json(document):
    detected = set()
    pending = [document]

    while pending:
        value = pending.pop()

        if isinstance(value, dict):
            for key, item in value.items():
                normalized = key.casefold().replace("-", "_")

                if normalized in SENSITIVE_KEYS:
                    if item is not None and item != "":
                        detected.add("Sensitive assignment")

                pending.append(key)
                pending.append(item)

        elif isinstance(value, list):
            pending.extend(value)

        elif isinstance(value, str):
            for label, pattern in PATTERNS.items():
                if re.search(pattern, value):
                    detected.add(label)

    return detected


def scan(directory):
    findings = []
    scanned = 0

    if not directory.is_dir():
        return 0, ["Report directory unavailable"]

    for name in APPROVED:
        path = directory / name

        if path.is_symlink():
            findings.append(f"{name}: symlink prohibited")
            continue

        if not path.exists():
            if name != "report.json":
                findings.append(f"{name}: required file missing")
            continue

        if not path.is_file():
            findings.append(f"{name}: invalid file type")
            continue

        try:
            if path.stat().st_size > MAX_BYTES:
                findings.append(f"{name}: size limit exceeded")
                continue

            content = path.read_text(encoding="utf-8")

            if name.endswith(".json"):
                document = json.loads(content)

                if not isinstance(document, dict):
                    raise ValueError("Invalid report object")

                for label in sorted(inspect_decoded_json(document)):
                    findings.append(f"{name}: {label}")

        except (OSError, UnicodeError, ValueError, RecursionError):
            findings.append(f"{name}: unreadable or invalid")
            continue

        scanned += 1

        for label, pattern in PATTERNS.items():
            if re.search(pattern, content):
                findings.append(f"{name}: {label}")

    if not (directory / "report.json").exists():
        try:
            metadata = json.loads(
                (directory / "execution.json").read_text()
            )

            if (
                metadata.get("status") != "ERROR"
                or metadata.get("report_present") is not False
            ):
                findings.append("Unexpected missing report")

        except (OSError, ValueError, AttributeError):
            findings.append("Missing report cannot be validated")

    return scanned, list(dict.fromkeys(findings))


def main():
    if len(sys.argv) != 2:
        print("Execution identifier required")
        return 2

    identifier = sys.argv[1]

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}",
        identifier
    ):
        print("Invalid execution identifier")
        return 2

    base = (ROOT / "build/ci-reporting").resolve()
    directory = base / identifier

    if directory.is_symlink():
        print("Report directory symlink prohibited")
        return 2

    scanned, findings = scan(directory)

    print(f"Files scanned: {scanned}")
    print(f"Security findings: {len(findings)}")

    for finding in findings:
        print(f"[BLOCKED] {finding}")

    if findings:
        print("Artifact security: FAIL")
        return 1

    print("Artifact security: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
