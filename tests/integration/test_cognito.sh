#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

PROFILE="${AWS_PROFILE:?Load .env first}"
REGION="${AWS_REGION:?Load .env first}"

tf_output() {
    terraform -chdir="$ROOT_DIR/terraform" output -raw "$1"
}

aws_cli() {
    aws "$@" \
        --profile "$PROFILE" \
        --region "$REGION" \
        --no-cli-pager
}

POOL_ID="$(tf_output cognito_user_pool_id)"
CLIENT_ID="$(tf_output cognito_client_id)"
ISSUER="$(tf_output cognito_issuer_url)"
DOMAIN_URL="$(tf_output cognito_domain_url)"
CALLBACK="$(tf_output cognito_callback_url)"
SCOPE="$(tf_output cognito_api_scope)"

DOMAIN="${DOMAIN_URL#https://}"
DOMAIN="${DOMAIN%%.*}"

PASSED=0
FAILED=0
TOTAL=0
START_TIME=$SECONDS

run_test() {
    local name="$1"
    shift

    TOTAL=$((TOTAL + 1))

    if "$@"; then
        PASSED=$((PASSED + 1))
        printf '[PASS] %02d - %s\n' "$TOTAL" "$name"
    else
        FAILED=$((FAILED + 1))
        printf '[FAIL] %02d - %s\n' "$TOTAL" "$name"
    fi
}

json_test() {
    local data="$1"
    local expression="$2"

    jq -e "$expression" <<< "$data" > /dev/null
}

echo "============================================"
echo " ALPH CLOUD MONITOR"
echo " Cognito Security Acceptance Test Suite"
echo "============================================"

POOL="$(aws_cli cognito-idp describe-user-pool \
    --user-pool-id "$POOL_ID" \
    --output json)"

CLIENT="$(aws_cli cognito-idp describe-user-pool-client \
    --user-pool-id "$POOL_ID" \
    --client-id "$CLIENT_ID" \
    --output json)"

DOMAIN_DATA="$(aws_cli cognito-idp describe-user-pool-domain \
    --domain "$DOMAIN" \
    --output json)"

BRANDING="$(aws_cli cognito-idp describe-managed-login-branding-by-client \
    --user-pool-id "$POOL_ID" \
    --client-id "$CLIENT_ID" \
    --output json)"

run_test "User pool exists" \
    json_test "$POOL" \
    ".UserPool.Id == \"$POOL_ID\""

run_test "Cognito Essentials tier" \
    json_test "$POOL" \
    '.UserPool.UserPoolTier == "ESSENTIALS"'

run_test "Deletion protection enabled" \
    json_test "$POOL" \
    '.UserPool.DeletionProtection == "ACTIVE"'

run_test "Public registration disabled" \
    json_test "$POOL" \
    '.UserPool.AdminCreateUserConfig.AllowAdminCreateUserOnly == true'

run_test "Minimum password length is 12" \
    json_test "$POOL" \
    '.UserPool.Policies.PasswordPolicy.MinimumLength == 12'

run_test "Password complexity enforced" \
    json_test "$POOL" \
    '.UserPool.Policies.PasswordPolicy |
    .RequireUppercase and
    .RequireLowercase and
    .RequireNumbers and
    .RequireSymbols'

run_test "Email auto-verification enabled" \
    json_test "$POOL" \
    '.UserPool.AutoVerifiedAttributes | index("email") != null'

run_test "Browser client has no secret" \
    json_test "$CLIENT" \
    '.UserPoolClient.ClientSecret == null'

run_test "Authorization code flow only" \
    json_test "$CLIENT" \
    '.UserPoolClient |
    .AllowedOAuthFlowsUserPoolClient == true and
    .AllowedOAuthFlows == ["code"]'

run_test "Correct HTTPS callback URL" \
    json_test "$CLIENT" \
    ".UserPoolClient.CallbackURLs == [\"$CALLBACK\"]"

run_test "Correct HTTPS logout URL" \
    json_test "$CLIENT" \
    ".UserPoolClient.LogoutURLs == [\"$CALLBACK\"]"

run_test "Dashboard read scope configured" \
    json_test "$CLIENT" \
    ".UserPoolClient.AllowedOAuthScopes | index(\"$SCOPE\") != null"

run_test "Token revocation enabled" \
    json_test "$CLIENT" \
    '.UserPoolClient.EnableTokenRevocation == true'

run_test "User existence protection enabled" \
    json_test "$CLIENT" \
    '.UserPoolClient.PreventUserExistenceErrors == "ENABLED"'

run_test "Cognito domain active" \
    json_test "$DOMAIN_DATA" \
    '.DomainDescription.Status == "ACTIVE"'

run_test "Managed login version 2" \
    json_test "$DOMAIN_DATA" \
    '.DomainDescription.ManagedLoginVersion == 2'

run_test "Managed login branding configured" \
    json_test "$BRANDING" \
    '.ManagedLoginBranding.ManagedLoginBrandingId |
    type == "string" and length > 0'

http_200() {
    local status

    status="$(curl -sS \
        --max-time 30 \
        -o /dev/null \
        -w '%{http_code}' \
        "$1")" || return 1

    [[ "$status" == "200" ]]
}

run_test "OpenID discovery endpoint available" \
    http_200 "$ISSUER/.well-known/openid-configuration"

run_test "JWT public keys endpoint available" \
    http_200 "$ISSUER/.well-known/jwks.json"

verify_issuer() {
    local discovery

    discovery="$(curl -fsS \
        --max-time 30 \
        "$ISSUER/.well-known/openid-configuration")" || return 1

    jq -e --arg issuer "$ISSUER" \
        '.issuer == $issuer' \
        <<< "$discovery" > /dev/null
}

run_test "JWT issuer matches Terraform configuration" \
    verify_issuer

echo "============================================"
echo "Total tests : $TOTAL"
echo "Passed      : $PASSED"
echo "Failed      : $FAILED"
echo "Duration    : $((SECONDS - START_TIME)) seconds"
echo "============================================"

if [[ "$FAILED" -eq 0 && "$TOTAL" -eq 20 ]]; then
    echo "COGNITO SECURITY TEST SUITE PASSED"
    exit 0
else
    echo "COGNITO SECURITY TEST SUITE FAILED"
    exit 1
fi
