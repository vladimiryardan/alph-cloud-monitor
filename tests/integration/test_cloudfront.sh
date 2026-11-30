#!/usr/bin/env bash

set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

PROFILE="${AWS_PROFILE:-alph-cloud-monitor}"
REGION="${AWS_REGION:-ap-northeast-1}"

PASSED=0
FAILED=0
TOTAL=0
START_TIME=$SECONDS

GREEN='\033[0;32m'
RED='\033[0;31m'
RESET='\033[0m'

tf_output() {
    terraform -chdir="$ROOT_DIR/terraform" output -raw "$1"
}

DIST_ID=$(tf_output cloudfront_distribution_id) || exit 1
DIST_ARN=$(tf_output cloudfront_distribution_arn) || exit 1
OAC_ID=$(tf_output cloudfront_oac_id) || exit 1
DOMAIN=$(tf_output cloudfront_domain_name) || exit 1
BUCKET=$(tf_output dashboard_bucket_name) || exit 1
S3_ORIGIN=$(tf_output dashboard_bucket_regional_domain) || exit 1
BUCKET_ARN=$(tf_output dashboard_bucket_arn) || exit 1

aws_cli() {
    aws "$@" \
        --profile "$PROFILE" \
        --region "$REGION" \
        --no-cli-pager
}

run_test() {
    local name="$1"
    shift

    TOTAL=$((TOTAL + 1))

    if "$@"; then
        PASSED=$((PASSED + 1))
        printf "${GREEN}[PASS]${RESET} %s\n" "$name"
    else
        FAILED=$((FAILED + 1))
        printf "${RED}[FAIL]${RESET} %s\n" "$name"
    fi
}

distribution_equals() {
    local query="$1"
    local expected="$2"
    local actual

    actual=$(aws_cli cloudfront get-distribution \
        --id "$DIST_ID" \
        --query "$query" \
        --output text) || return 1

    [[ "$actual" == "$expected" ]]
}

oac_equals() {
    local query="$1"
    local expected="$2"
    local actual

    actual=$(aws_cli cloudfront get-origin-access-control \
        --id "$OAC_ID" \
        --query "$query" \
        --output text) || return 1

    [[ "$actual" == "$expected" ]]
}

http_equals() {
    local url="$1"
    local expected="$2"
    local actual

    actual=$(curl --silent --show-error \
        --connect-timeout 10 \
        --max-time 30 \
        --output /dev/null \
        --write-out "%{http_code}" \
        "$url") || return 1

    [[ "$actual" == "$expected" ]]
}

test_https_redirect() {
    local result

    result=$(curl --silent --show-error \
        --connect-timeout 10 \
        --max-time 30 \
        --output /dev/null \
        --write-out '%{http_code} %{redirect_url}' \
        "http://${DOMAIN}/") || return 1

    [[ "$result" == "301 https://${DOMAIN}/" ]]
}

test_bucket_policy() {
    local policy

    policy=$(aws_cli s3api get-bucket-policy \
        --bucket "$BUCKET" \
        --query Policy \
        --output text) || return 1

    local expected

    expected=$(cat <<POLICY
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowCloudFrontServicePrincipal",
      "Effect": "Allow",
      "Principal": {
        "Service": "cloudfront.amazonaws.com"
      },
      "Action": "s3:GetObject",
      "Resource": "${BUCKET_ARN}/*",
      "Condition": {
        "StringEquals": {
          "AWS:SourceArn": "${DIST_ARN}"
        }
      }
    }
  ]
}
POLICY
)

    local actual_normalized expected_normalized

    actual_normalized=$(printf '%s' "$policy" | jq -cS .) \
        || return 1

    expected_normalized=$(printf '%s' "$expected" | jq -cS .) \
        || return 1

    [[ "$actual_normalized" == "$expected_normalized" ]]
}

test_direct_s3_denied() {
    http_equals "https://${S3_ORIGIN}/index.html" "403" &&
    http_equals "https://${S3_ORIGIN}/dashboard.js" "403"
}

if ! command -v jq >/dev/null 2>&1; then
    echo "ERROR: jq is required for JSON policy validation."
    exit 1
fi

echo "============================================"
echo " ALPH CLOUD MONITOR"
echo " CloudFront Acceptance Test Suite"
echo "============================================"
echo "Distribution: $DIST_ID"
echo "OAC:          $OAC_ID"
echo "Domain:       $DOMAIN"
echo "Profile:      $PROFILE"
echo "============================================"

run_test "01 - Distribution deployed" \
    distribution_equals \
    'Distribution.Status' "Deployed"

run_test "02 - Distribution enabled" \
    distribution_equals \
    'Distribution.DistributionConfig.Enabled' "True"

run_test "03 - Origin Access Control attached" \
    distribution_equals \
    'Distribution.DistributionConfig.Origins.Items[0].OriginAccessControlId' \
    "$OAC_ID"

run_test "04 - OAC always signs requests" \
    oac_equals \
    'OriginAccessControl.OriginAccessControlConfig.SigningBehavior' \
    "always"

run_test "05 - OAC uses SigV4" \
    oac_equals \
    'OriginAccessControl.OriginAccessControlConfig.SigningProtocol' \
    "sigv4"

run_test "06 - Correct S3 regional origin" \
    distribution_equals \
    'Distribution.DistributionConfig.Origins.Items[0].DomainName' \
    "$S3_ORIGIN"

run_test "07 - HTTP redirects to HTTPS" \
    test_https_redirect

run_test "08 - HTTPS dashboard returns 200" \
    http_equals "https://${DOMAIN}/" "200"

run_test "09 - JavaScript returns 200" \
    http_equals "https://${DOMAIN}/dashboard.js" "200"

run_test "10 - Default root object configured" \
    distribution_equals \
    'Distribution.DistributionConfig.DefaultRootObject' \
    "index.html"

run_test "11 - S3 policy restricted to our distribution" \
    test_bucket_policy

run_test "12 - Direct anonymous S3 access denied" \
    test_direct_s3_denied

echo "============================================"
echo "Total tests : $TOTAL"
echo "Passed      : $PASSED"
echo "Failed      : $FAILED"
echo "Duration    : $((SECONDS - START_TIME)) seconds"
echo "============================================"

if [[ "$FAILED" -eq 0 ]]; then
    printf "${GREEN}CLOUDFRONT TEST SUITE PASSED${RESET}\n"
    exit 0
else
    printf "${RED}CLOUDFRONT TEST SUITE FAILED${RESET}\n"
    exit 1
fi
