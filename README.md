# AWS Landing Zone and Security Baseline

![terraform](https://github.com/sheakimran/aws-landing-zone/actions/workflows/terraform.yml/badge.svg)

An opinionated, single-account AWS foundation that a small platform team can actually operate: a three-AZ network, organization-grade logging, detective controls, backup, budget guardrails, and documented response procedures.

This is the account-level layer that sits underneath the EKS platform in project 01. It answers: **what must be true before anyone runs a workload in this account?**

## What this project proves

| Competency | Evidence |
|---|---|
| AWS account foundation | VPC, three AZs, public/private subnets, per-AZ NAT option, flow logs, gateway and interface endpoints |
| Audit logging | Multi-region CloudTrail with log-file validation, KMS encryption, S3 delivery and CloudWatch Logs |
| Configuration compliance | AWS Config recorder and delivery channel, managed-rule ready, S3 delivery with restrictive bucket policy |
| Threat detection | GuardDuty with S3, EKS audit, EBS malware and RDS login features; Security Hub FSBP and CIS standards |
| Identity hygiene | Account password policy, Access Analyzer, no long-lived CI keys |
| Data protection | Account-level S3 public-access block, EBS default encryption, KMS keys with scoped policies |
| Backup and restore | AWS Backup vault, daily and monthly plans, tag-based selection, vault notifications, optional vault lock |
| Cost governance | Monthly AWS Budget with actual and forecasted alerts |
| Detection routing | EventBridge rules and a root-login CloudWatch alarm publish to one SNS topic |
| Operations | Runbooks for trail gaps, Config failures, GuardDuty findings, restore tests and teardown |
| Runnable code | Containerized read-only evidence reporter with tests, least-privilege IAM policy and a non-root Dockerfile |

## Architecture

```mermaid
flowchart TB
  subgraph Account[AWS account]
    subgraph Network[Network]
      VPC[VPC 10.60.0.0/16] --> Pub[Public subnets x3]
      VPC --> Priv[Private subnets x3]
      Pub --> NAT[NAT gateway(s)]
      Priv --> EP[S3/DynamoDB + optional interface endpoints]
    end

    subgraph Security[Security and audit]
      CT[CloudTrail multi-region] --> Logs[(S3 log bucket + KMS)]
      CT --> CW[CloudWatch Logs]
      Config[AWS Config] --> Logs
      GD[GuardDuty] --> EB[EventBridge]
      SH[Security Hub] --> EB
      Config --> EB
      CW --> Alarm[Root login alarm] --> SNS[SNS security alerts]
      EB --> SNS
    end

    Backup[AWS Backup vault + plans] --> Vault[(KMS-encrypted vault)]
    Budget[AWS Budget] --> Email[Budget email]
  end

  Operator[Platform engineer] -->|Terraform| Account
  SNS --> Oncall[On-call email]
```

## Repository layout

```text
main.tf, variables.tf, outputs.tf   Root composition
modules/network/                    VPC, subnets, NAT, flow logs, endpoints
modules/security/                   CloudTrail, Config, GuardDuty, Security Hub, IAM baseline, alarms
modules/backup/                     Vault, plans, selection, notifications, optional lock
modules/budget/                     Monthly cost budget and alerts
bootstrap/                          Encrypted S3 state + DynamoDB lock
envs/dev|prod/                      Backend and tfvars examples
docs/                               Architecture, control mapping, operations
tools/evidence-reporter/            FastAPI control-evidence API, tests, non-root Dockerfile
.github/workflows/terraform.yml     fmt, init and validate on every PR
```

## Local validation

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform -chdir=bootstrap init -backend=false
terraform -chdir=bootstrap validate
./scripts/validate.sh
```

Terraform 1.9.8 and AWS provider 5.100.0 were used for the checks recorded at the bottom of this file. No AWS resources were created during validation.

## Deploy: complete guide

### Cost warning

Even with no workloads, this baseline creates billable services: CloudTrail S3 storage, CloudWatch Logs, Config recording and rule evaluations, GuardDuty, Security Hub, a KMS key per service, NAT gateways, and possibly interface endpoints. A dev stack with one NAT is roughly **$60-$120/month** before workload spend; production with three NATs, 365-day logs and interface endpoints is higher. The budget alert is a guardrail, not a hard cap.

### Prerequisites

- AWS CLI v2 authenticated to a dedicated account. Do not run this in an account that already has an organization trail, Security Hub, or account-level public-access settings without reading the conflicts section.
- Terraform >= 1.9.0.
- An email address for SNS and Budget alerts. The SNS email subscription must be confirmed.
- A region with three AZs. Examples use us-east-1.

```bash
aws sts get-caller-identity
aws configure get region
terraform version
```

### 1. Bootstrap state

```bash
cd bootstrap
terraform init
terraform apply
cd ..
```

Copy the outputs into envs/dev/backend.hcl. The bucket and DynamoDB table have prevent_destroy; that is deliberate.

```hcl
bucket         = "aws-landing-zone-tfstate-<account>-<suffix>"
key            = "landing-zone/dev/terraform.tfstate"
region         = "us-east-1"
dynamodb_table = "aws-landing-zone-tfstate-lock"
encrypt        = true
```

### 2. Configure

```bash
cp envs/dev/terraform.tfvars.example envs/dev/terraform.tfvars
# set alert_email to a mailbox you control
```

Use a unique project_name per environment if both stacks share an account; the S3 log bucket includes the account, region and a random suffix, but the trail, SNS topic and IAM role names are derived from project_name and environment.

### 3. Plan and apply

```bash
terraform init -backend-config=envs/dev/backend.hcl
terraform plan -var-file=envs/dev/terraform.tfvars -out=dev.tfplan
terraform apply dev.tfplan
```

Review the plan for account-wide changes: S3 account public-access block, EBS default encryption, IAM password policy, Security Hub standards and GuardDuty features. These are intentionally account-level and may already exist.

### 4. Confirm the alert channel

Check the inbox for the SNS subscription confirmation and the AWS Budgets confirmation. An unconfirmed SNS subscription receives nothing.

```bash
aws sns list-subscriptions-by-topic --topic-arn $(terraform output -raw security_alerts_topic_arn)
aws budgets describe-budgets --account-id $(aws sts get-caller-identity --query Account --output text)
```

### 5. Verify logging and detection

```bash
aws cloudtrail get-trail-status --name landing-zone-dev-trail
aws configservice describe-configuration-recorder-status
aws guardduty list-detectors
aws securityhub describe-hub
aws accessanalyzer list-analyzers
```

CloudTrail should report `IsLogging: true` and a recent `LatestDeliveryTime`. Config should report `recording: true`. GuardDuty and Security Hub should be enabled in the region.

### 6. Tag resources for backup

Only resources tagged `backup=daily` are selected. Apply the tag through your provisioning modules, not manually in the console.

```hcl
tags = {
  backup = "daily"
}
```

Then start an on-demand backup and verify it completes:

```bash
aws backup start-backup-job \
  --backup-vault-name landing-zone-dev-vault \
  --resource-arn arn:aws:ec2:us-east-1:<account>:volume/<volume-id> \
  --iam-role-arn $(terraform output -raw backup_role_arn)
aws backup list-backup-jobs --by-backup-vault-name landing-zone-dev-vault
```

### 7. Test a restore (required, not optional)

A backup that has never been restored is a hypothesis. Restore one non-production volume or database into an isolated VPC, validate the data, then delete the restored resource. Record the restore point ARN, elapsed time, and validation query in docs/operations.md.

## Runnable evidence API

The Terraform proves the controls exist; the reporter proves their current state. It is a small FastAPI service that calls read-only AWS APIs and returns one JSON report.

```bash
cd tools/evidence-reporter
python -m pip install -r requirements-dev.txt
PYTHONPATH=. pytest -q tests
docker build -t evidence-reporter:local .
docker run --rm -p 8080:8080 -e AWS_REGION=us-east-1 -e AWS_PROFILE=your-sso-profile -v "$HOME/.aws:/app/.aws:ro" evidence-reporter:local
curl -s http://localhost:8080/report | python -m json.tool
```

The container runs as UID 10001 with a health check. It checks CloudTrail, Config, GuardDuty, Security Hub, Access Analyzer, Backup and Budgets. The IAM policy is in tools/evidence-reporter/iam-policy.json; do not give it write permissions.

## Control mapping

| Control area | Implementation | Evidence |
|---|---|---|
| Audit | Multi-region CloudTrail, log validation, KMS, S3 + CloudWatch | trail status, S3 objects, log group |
| Config | Recorder with all supported resources and global types | recorder status, delivery channel |
| Threat detection | GuardDuty S3/EKS/malware/RDS features | detector features, sample finding |
| Posture | Security Hub FSBP + CIS 1.4 | standards subscriptions, findings |
| Network exposure | Private subnets, no public IPs by default, flow logs | subnet map, flow log records |
| Identity | 14-char password policy, reuse prevention, Access Analyzer | IAM policy, analyzer findings |
| Data protection | S3 account BPA, EBS default encryption, KMS | account settings, key policies |
| Resilience | AWS Backup daily/monthly, vault notifications | plan, completed job, restore test |
| Cost | Monthly budget with actual and forecast alerts | budget notifications |
| Response | SNS fan-in, root login alarm, runbooks | alarm history, incident notes |

Details and residual risk: docs/controls.md.

## Design decisions

| Decision | Why | Trade-off |
|---|---|---|
| Single account, not Control Tower | Reproducible in a personal AWS account and easy to review | No OU guardrails, central logging account, or cross-account roles; production should use Organizations + Control Tower |
| One S3 bucket with prefixes for CloudTrail and Config | Fewer buckets and one KMS key to audit | Bucket policy is more complex; a central log-archive account is better at scale |
| CloudTrail to S3 and CloudWatch | Durable archive plus fast metric filters/alarms | Duplicate storage cost; CloudWatch retention is intentionally short |
| Config recorder with all supported resources | Broad visibility without maintaining a resource list | Recording cost grows with account size; use a role and delivery channel per region |
| Security Hub FSBP + CIS | Two complementary views; recruiter-recognizable frameworks | Standards can produce noisy findings; tune with suppressions |
| Tag-based backup selection | New resources are covered automatically when tagged | Untagged resources are silently unprotected; enforce the tag in CI |
| Vault lock off by default | Destroy remains possible in a demo account | Production should enable it after retention requirements are agreed |
| Budget alerts by email | No extra SNS wiring; works in a fresh account | Email-only; add Slack/EventBridge for on-call routing |

## Account-wide conflicts and imports

These resources are singletons per account/region. If they already exist, Terraform will fail with `AlreadyExists`; import them instead of deleting the existing setting:

- aws_s3_account_public_access_block
- aws_ebs_encryption_by_default
- aws_iam_account_password_policy
- aws_securityhub_account
- aws_guardduty_detector
- aws_config_configuration_recorder

Example:

```bash
terraform import aws_s3_account_public_access_block.this <account-id>
terraform import aws_ebs_encryption_by_default.this default
terraform import aws_securityhub_account.this <account-id>
```

## Teardown

```bash
# 1. Disable the Config recorder before deleting its delivery bucket.
aws configservice stop-configuration-recorder --configuration-recorder-name landing-zone-dev-recorder

# 2. Empty the versioned log bucket (this destroys audit history; do it only in a demo account).
aws s3 rm s3://<log-bucket> --recursive
aws s3api delete-objects --bucket <log-bucket> --delete "$(aws s3api list-object-versions --bucket <log-bucket> --query '{Objects: Versions[].{Key:Key,VersionId:VersionId}}' --output json)"
aws s3api delete-objects --bucket <log-bucket> --delete "$(aws s3api list-object-versions --bucket <log-bucket> --query '{Objects: DeleteMarkers[].{Key:Key,VersionId:VersionId}}' --output json)"

# 3. Destroy the main stack.
terraform destroy -var-file=envs/dev/terraform.tfvars
```

If vault lock was enabled, the vault cannot be deleted until the grace period expires. If the state bucket is protected, remove the lifecycle block deliberately before destroying bootstrap state.

## Validation performed

| Check | Result |
|---|---|
| terraform fmt -check -recursive | pass |
| terraform init -backend=false + validate | pass (AWS provider 5.100.0) |
| bootstrap init + validate | pass |
| tflint --recursive | pass, 0 issues |
| evidence reporter pytest | 4 passed |
| hadolint | pass |
| actionlint | pass |
| shellcheck | pass |

These are static checks, not a deployment. No AWS apply was performed from this workspace; the deployment steps are instructions, not a claim of a live environment.

## Limitations and next steps

- No AWS Organizations, SCPs, Control Tower, or central log-archive account. Those are the correct next step for multi-account production.
- No custom Config rules or conformance packs; only the recorder is provisioned. Add managed rules such as encrypted-volumes, required-tags, and root-access-key-check.
- No Security Hub automation to suppress or ticket findings. Add EventBridge to Jira/PagerDuty.
- No cross-region backup copy. Add a second vault and plan rule for disaster recovery.
- No VPC endpoints for every service; interface endpoints are optional to control cost.
- The SNS topic is email-only. Production should route to PagerDuty/Slack and have an on-call rotation.

## Interview walkthrough

**Situation:** new AWS accounts were being created without a consistent audit, detection or backup baseline.
**Task:** codify the account foundation and make the controls verifiable.
**Action:** built reusable network, security, backup and budget modules; enabled multi-region CloudTrail, Config, GuardDuty and Security Hub; routed findings to SNS; added a restore procedure and teardown guide.
**Result:** one reviewed Terraform apply produces a documented baseline; findings reach a single alert channel; backups are tag-driven; the runbooks explain how to prove each control.

## License

MIT. See LICENSE.
