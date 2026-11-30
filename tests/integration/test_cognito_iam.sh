#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

ADMIN_PROFILE="aws-admin"
REGION="${AWS_REGION:?Load .env first}"
ACCOUNT_ID="789655958476"

PRINCIPAL="arn:aws:iam::${ACCOUNT_ID}:user/alph-cloud-monitor-deployer"

POOL_ID="$(terraform -chdir="$ROOT_DIR/terraform" output -raw cognito_user_pool_id)"

ALLOWED_RESOURCE="arn:aws:cognito-idp:${REGION}:${ACCOUNT_ID}:userpool/${POOL_ID}"

DENIED_SAME_ACCOUNT="arn:aws:cognito-idp:${REGION}:${ACCOUNT_ID}:userpool/${REGION}_OtherPool"

DENIED_OTHER_ACCOUNT="arn:aws:cognito-idp:${REGION}:111122223333:userpool/${REGION}_OtherPool"

ACTIONS=(
    DescribeUserPool
    UpdateUserPool
    DeleteUserPool
    CreateUserPoolClient
    DescribeUserPoolClient
    UpdateUserPoolClient
    DeleteUserPoolClient
    ListUserPoolClients
    CreateUserPoolDomain
    UpdateUserPoolDomain
    DeleteUserPoolDomain
    GetUserPoolMfaConfig
    SetUserPoolMfaConfig
    TagResource
    UntagResource
    ListTagsForResource
    CreateResourceServer
    DescribeResourceServer
    UpdateResourceServer
    DeleteResourceServer
    CreateManagedLoginBranding
    DescribeManagedLoginBranding
    DescribeManagedLoginBrandingByClient
    UpdateManagedLoginBranding
    DeleteManagedLoginBranding
)

PASSED=0
FAILED=0
TOTAL=0
START_TIME=$SECONDS

run_scenario() {
    local name="$1"
    local resource="$2"
    local expected="$3"
    local result
    local actual
    local action

    local full_actions=()

    for action in "${ACTIONS[@]}"; do
        full_actions+=("cognito-idp:${action}")
    done

    echo
    echo "=== $name ==="

    result="$(aws iam simulate-principal-policy \
        --policy-source-arn "$PRINCIPAL" \
        --action-names "${full_actions[@]}" \
        --resource-arns "$resource" \
        --profile "$ADMIN_PROFILE" \
        --output json \
        --no-cli-pager)" || return 1

    for action in "${full_actions[@]}"; do
        TOTAL=$((TOTAL + 1))

        actual="$(jq -r --arg action "$action" \
            '.EvaluationResults[] |
            select(.EvalActionName == $action) |
            .EvalDecision' <<< "$result")"

        if [[ "$actual" == "$expected" ]]; then
            PASSED=$((PASSED + 1))
            printf '[PASS] %s -> %s\n' "$action" "$actual"
        else
            FAILED=$((FAILED + 1))
            printf '[FAIL] %s -> Expected: %s, Actual: %s\n' \
                "$action" "$expected" "$actual"
        fi
    done
}

echo "============================================"
echo " ALPH CLOUD MONITOR"
echo " Cognito IAM Least Privilege Test Suite"
echo "============================================"

run_scenario "Authorized ALPH user pool" \
    "$ALLOWED_RESOURCE" "allowed"

run_scenario "Unauthorized same-account pool" \
    "$DENIED_SAME_ACCOUNT" "implicitDeny"

run_scenario "Unauthorized external-account pool" \
    "$DENIED_OTHER_ACCOUNT" "implicitDeny"

echo
echo "============================================"
echo "Total tests : $TOTAL"
echo "Passed      : $PASSED"
echo "Failed      : $FAILED"
echo "Duration    : $((SECONDS - START_TIME)) seconds"
echo "============================================"

if [[ "$FAILED" -eq 0 && "$TOTAL" -eq 75 ]]; then
    echo "COGNITO IAM LEAST PRIVILEGE TEST SUITE PASSED"
    exit 0
else
    echo "COGNITO IAM LEAST PRIVILEGE TEST SUITE FAILED"
    exit 1
fi
