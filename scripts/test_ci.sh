#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export AWS_PAGER="" GIT_PAGER=cat PAGER=cat
export AWS_EC2_METADATA_DISABLED=true
export PYTHONDONTWRITEBYTECODE=1

EVENT="${GITHUB_EVENT_NAME:-}"
BASE="${CI_BASE_SHA:-}"
MODE="${CI_TEST_MODE:-local}"
TAG="${CI_TEST_TAG:-}"

args=()

case "$EVENT" in
    pull_request)
        if [[ "$BASE" =~ ^[0-9a-fA-F]{40}$ ]] &&
           git cat-file -e "${BASE}^{commit}" 2>/dev/null &&
           git merge-base "$BASE" HEAD >/dev/null 2>&1; then
            args=(--changed --base "$BASE")
            echo "CI selection: change-aware"
        else
            echo "CI selection: local fallback"
            echo "Reason: missing or invalid Git base"
        fi
        ;;

    push)
        echo "CI selection: mandatory local"
        ;;

    workflow_dispatch)
        case "$MODE" in
            local)
                echo "CI selection: manual local"
                ;;
            tagged)
                case "$TAG" in
                    monitor|lambda|dashboard|aggregation|frontend|s3|cloudfront|cognito|dynamodb|sns|scheduler|api-gateway|iam|terraform|ansible|ci|runner|jwt|pkce|auth|unit|validation|security)
                        ;;
                    *)
                        echo "Rejected CI test tag: $TAG" >&2
                        exit 2
                        ;;
                esac
                args=(--tag local --tag "$TAG" --match all)
                echo "CI selection: manual tag $TAG"
                ;;
            *)
                echo "Rejected CI mode: $MODE" >&2
                exit 2
                ;;
        esac
        ;;

    *)
        echo "Unsupported CI event: $EVENT" >&2
        exit 2
        ;;
esac

if [[ $# -gt 1 ]] ||
   [[ $# -eq 1 && "$1" != "--dry-run" ]]; then
    echo "Unsupported CI runner argument" >&2
    exit 2
fi

if [[ $# -eq 1 ]]; then
    args+=(--dry-run)
fi

printf 'Runner arguments:'
printf ' %q' "${args[@]}"
printf '\n'

exec bash scripts/test.sh "${args[@]}"
