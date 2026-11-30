#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export AWS_PAGER=""
export GIT_PAGER=cat
export PAGER=cat
export ANSIBLE_CONFIG="$ROOT/ansible.cfg"

umask 077

if [[ -x "$ROOT/.venv/bin/python" ]]; then
    PYTHON="$ROOT/.venv/bin/python"
else
    PYTHON="$(command -v python3)"
fi

exec "$PYTHON" "$ROOT/scripts/test_runner.py" "$@"
