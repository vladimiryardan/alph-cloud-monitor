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

BUCKET="$(terraform -chdir="$ROOT_DIR/terraform" \
    output -raw dashboard_bucket_name)" || exit 1

if [[ -z "$BUCKET" ]]; then
    echo "ERROR: Dashboard bucket name is empty."
    exit 1
fi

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

test_bucket_exists() {
    aws_cli s3api head-bucket \
        --bucket "$BUCKET" > /dev/null
}

test_public_access_block() {
    local result

    result=$(aws_cli s3api get-public-access-block \
        --bucket "$BUCKET" \
        --query 'PublicAccessBlockConfiguration.[BlockPublicAcls,IgnorePublicAcls,BlockPublicPolicy,RestrictPublicBuckets]' \
        --output text) || return 1

    [[ "$result" == $'True\tTrue\tTrue\tTrue' ]]
}

test_ownership() {
    local result

    result=$(aws_cli s3api get-bucket-ownership-controls \
        --bucket "$BUCKET" \
        --query 'OwnershipControls.Rules[0].ObjectOwnership' \
        --output text) || return 1

    [[ "$result" == "BucketOwnerEnforced" ]]
}

test_encryption() {
    local result

    result=$(aws_cli s3api get-bucket-encryption \
        --bucket "$BUCKET" \
        --query 'ServerSideEncryptionConfiguration.Rules[0].ApplyServerSideEncryptionByDefault.SSEAlgorithm' \
        --output text) || return 1

    [[ "$result" == "AES256" ]]
}

test_bucket_not_public() {
    local result

    if result=$(aws_cli s3api get-bucket-policy-status \
        --bucket "$BUCKET" \
        --query 'PolicyStatus.IsPublic' \
        --output text 2>&1); then

        [[ "$result" == "False" ]]
    else
        [[ "$result" == *"(NoSuchBucketPolicy)"* ]]
    fi
}

test_object() {
    local key="$1"
    local expected_type="$2"
    local result size content_type

    result=$(aws_cli s3api head-object \
        --bucket "$BUCKET" \
        --key "$key" \
        --query '[ContentLength,ContentType]' \
        --output text) || return 1

    IFS=$'\t' read -r size content_type <<< "$result"

    [[ "$size" =~ ^[0-9]+$ ]] &&
    [[ "$size" -gt 0 ]] &&
    [[ "$content_type" == *"$expected_type"* ]]
}

test_anonymous_access_denied() {
    local key="$1"
    local status

    status=$(curl --silent --show-error \
        --connect-timeout 5 \
        --max-time 15 \
        --output /dev/null \
        --write-out "%{http_code}" \
        "https://${BUCKET}.s3.${REGION}.amazonaws.com/${key}") \
        || return 1

    [[ "$status" == "403" ]]
}

echo "============================================"
echo " ALPH CLOUD MONITOR"
echo " S3 Security Acceptance Test Suite"
echo "============================================"
echo "Bucket:  $BUCKET"
echo "Region:  $REGION"
echo "Profile: $PROFILE"
echo "============================================"

run_test "01 - Bucket exists" \
    test_bucket_exists

run_test "02 - All public access blocked" \
    test_public_access_block

run_test "03 - Bucket owner enforced" \
    test_ownership

run_test "04 - AES256 encryption enabled" \
    test_encryption

run_test "05 - Bucket policy is not public" \
    test_bucket_not_public

run_test "06 - HTML object exists and is valid" \
    test_object "index.html" "text/html"

run_test "07 - JavaScript object exists and is valid" \
    test_object "dashboard.js" "javascript"

run_test "08 - Anonymous HTML access denied" \
    test_anonymous_access_denied "index.html"

run_test "09 - Anonymous JavaScript access denied" \
    test_anonymous_access_denied "dashboard.js"

echo "============================================"
echo "Total tests : $TOTAL"
echo "Passed      : $PASSED"
echo "Failed      : $FAILED"
echo "Duration    : $((SECONDS - START_TIME)) seconds"
echo "============================================"

if [[ "$FAILED" -eq 0 ]]; then
    printf "${GREEN}S3 SECURITY TEST SUITE PASSED${RESET}\n"
    exit 0
else
    printf "${RED}S3 SECURITY TEST SUITE FAILED${RESET}\n"
    exit 1
fi
