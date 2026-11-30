# Terraform Remote State

Migration date: November 30, 2026.

## Backend configuration

- Backend: Amazon S3
- Bucket: alph-cloud-monitor-tfstate-789655958476
- Region: ap-northeast-1
- State key: dev/terraform.tfstate
- Native S3 locking: enabled
- Encryption: AES256
- Versioning: enabled
- Public access: blocked
- Object ownership: BucketOwnerEnforced
- Insecure transport: denied

The backend is provisioned separately from the
monitoring infrastructure.

## IAM permissions

Policy: ALPHCloudMonitorTerraformBackendPolicy

The deployment group can read and write the state,
and read, write and delete the lock file.

State deletion, version deletion, bucket administration
and unrelated state access are not granted.

## Migration verification

- Resource blocks preserved: 35
- Resource instances preserved: 40
- Resource contents: identical
- Terraform outputs: identical
- Terraform version: 1.14.0
- Infrastructure drift: zero
- Terraform apply: not executed

The remote state has a new lineage and serial 1.
The original local state had serial 66.

Resource contents and outputs were preserved exactly.
The metadata difference is an accepted migration
exception, not complete state metadata equivalence.

## Recovery

The original state and SHA256 checksum are retained
in the Git-ignored build/remote-state directory.

Do not restore or force-push the original state
without reviewing lineage, serial and live resources.

State files and backups must never be committed.

## Locking verification

Terraform planning completed successfully using
the remote backend with native S3 locking enabled.

Normal lock release was confirmed. No residual
lock object remained.

Independent concurrent lock contention testing
has not been performed.

## Local and CI usage

Backend configuration contains no AWS credentials
or hardcoded profile names.

Local execution uses the existing deployment profile.
Future GitHub Actions deployments will use OIDC
temporary credentials.

Local CI validation continues to initialize
Terraform with backend=false.
