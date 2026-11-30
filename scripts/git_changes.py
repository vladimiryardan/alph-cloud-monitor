"""Detect Git changes without modifying the working tree."""

import argparse
import json
import os
import subprocess
import sys

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=True,
        timeout=30,
    )
    return result.stdout


def paths(repo, *args):
    return {
        os.fsdecode(item)
        for item in git(repo, *args).split(b"\0")
        if item
    }


def detect_changes(repo=ROOT, base=None):
    repo = Path(repo).resolve()

    git(repo, "rev-parse", "--show-toplevel")
    git(repo, "rev-parse", "--verify", "HEAD")

    staged = paths(
        repo, "diff", "--cached",
        "--no-renames", "--name-only", "-z", "--"
    )

    unstaged = paths(
        repo, "diff", "--no-renames",
        "--name-only", "-z", "--"
    )

    untracked = paths(
        repo, "ls-files", "--others",
        "--exclude-standard", "-z", "--"
    )

    committed = set()
    merge_base = None

    if base:
        base_commit = git(
            repo, "rev-parse", "--verify",
            "--end-of-options", f"{base}^{{commit}}"
        ).decode().strip()

        merge_base = git(
            repo, "merge-base", base_commit, "HEAD"
        ).decode().strip()

        committed = paths(
            repo, "diff", "--no-renames",
            "--name-only", "-z",
            merge_base, "HEAD", "--"
        )

    changed = staged | unstaged | untracked | committed

    return {
        "base": base,
        "merge_base": merge_base,
        "staged": sorted(staged),
        "unstaged": sorted(unstaged),
        "untracked": sorted(untracked),
        "committed": sorted(committed),
        "changed": sorted(changed),
        "total_changed": len(changed),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Detect changed Git files"
    )

    parser.add_argument(
        "--base",
        help="Include committed changes since merge-base"
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Output structured JSON"
    )

    args = parser.parse_args()

    try:
        result = detect_changes(base=args.base)
    except (subprocess.SubprocessError, OSError) as exc:
        print(
            f"Git detection failed: {type(exc).__name__}",
            file=sys.stderr
        )
        return 2

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for category in (
            "staged", "unstaged", "untracked", "committed"
        ):
            files = result[category]

            print(f"\n=== {category.upper()} ({len(files)}) ===")

            for file in files:
                print(file)

        print("\n=== UNIQUE CHANGED FILES ===")

        for file in result["changed"]:
            print(file)

        print(f"\nTotal changed: {result['total_changed']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
