#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if command -v node >/dev/null 2>&1; then
    NODE=node
elif command -v node.exe >/dev/null 2>&1; then
    NODE=node.exe
else
    echo "Node.js is required for frontend tests."
    exit 1
fi

"$NODE" --check app/auth.js
"$NODE" --check app/dashboard.js

"$NODE" --test \
    tests/frontend/test_auth.cjs \
    tests/frontend/test_dashboard_auth.cjs
