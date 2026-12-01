# Architecture

## Scope

This repository provisions the account foundation, not workloads. It is deliberately single-account so it can be applied in a personal AWS account for demonstration. A production organization should add AWS Organizations, service control policies, a central log-archive account, and cross-account roles.

## Module graph

```text
root
├── modules/network
│   ├── VPC, 3 public + 3 private subnets
│   ├── internet gateway, NAT gateway(s), route tables
│   ├── VPC flow logs -> CloudWatch Logs
│   └── S3/DynamoDB gateway endpoints + optional interface endpoints
├── modules/security
│   ├── KMS key + S3 log bucket + bucket policy
│   ├── CloudTrail (multi-region, validation, CloudWatch Logs)
│   ├── AWS Config recorder + delivery channel + role
│   ├── GuardDuty detector + S3/EKS/malware/RDS features
│   ├── Security Hub + FSBP and CIS standards
│   ├── Access Analyzer, password policy, EBS encryption, S3 account BPA
│   ├── SNS topic + email subscription
│   └── EventBridge rules + root-login metric filter/alarm
├── modules/backup
│   ├── KMS key + vault
│   ├── daily and monthly plans
│   ├── tag-based selection
│   └── vault notifications + optional vault lock
└── modules/budget
    └── monthly cost budget with actual and forecast notifications
```

## Data flow

1. CloudTrail writes management events to the S3 bucket under the `cloudtrail/` prefix and to a KMS-encrypted CloudWatch log group.
2. AWS Config writes configuration snapshots and history to the `config/` prefix using its service role.
3. GuardDuty, Security Hub and Config publish events to the default EventBridge bus.
4. EventBridge rules forward matching events to the security SNS topic.
5. A CloudWatch metric filter turns root console logins into an alarm that also publishes to SNS.
6. AWS Backup writes recovery points to the KMS-encrypted vault; job events publish to the same SNS topic.
7. The evidence reporter calls read-only AWS APIs and returns a JSON control report; it does not write to AWS.

## Trust boundaries

| Boundary | Control |
|---|---|
| Internet to AWS APIs | TLS-only bucket policy; IAM; no public S3 access |
| AWS service to log bucket | Service-principal bucket policy scoped by prefix and ACL condition |
| CloudTrail/Config to KMS | Key policy conditions on encryption context |
| Operator to account | AWS SSO/MFA recommended; Terraform state role; no static keys |
| Reporter to AWS | Read-only IAM policy, private network placement, optional shared token |
| Backup to vault | Service role with AWS managed backup/restore policies; optional vault lock |

## State

State is stored in S3 with KMS encryption, versioning, public-access block, and a DynamoDB lock table. The bootstrap stack has `prevent_destroy` on the bucket and table. Each environment uses a distinct key (`landing-zone/dev/...`, `landing-zone/prod/...`).

## Why these choices

### Single account vs Organizations

Organizations with Control Tower is the correct enterprise answer, but it requires multiple accounts, root email addresses, and a longer setup. This project shows the control implementation itself, then documents the multi-account migration path. The security module is written so it can become a delegated-administrator baseline later.

### One bucket vs separate buckets

One bucket with prefixes keeps the KMS and bucket policy in one place and lowers cost. The trade-off is a more complex policy and a shared blast radius. A central log archive account with separate buckets per source is stronger at scale.

### CloudTrail to S3 and CloudWatch

S3 is the durable, cheap archive. CloudWatch enables low-latency metric filters and alarms. Retention is intentionally different: CloudWatch for 90 days (dev 30), S3 archived to Glacier IR after 90 days with noncurrent versions expiring after a year.

### Config recorder only

The recorder captures configuration history but no rules are provisioned. Managed rules are account- and region-specific, and a poor rule choice creates noise. docs/controls.md lists the first rules to add. This is a deliberate scope boundary, not an claim of full compliance.

### Security Hub standards

FSBP and CIS 1.4 give two recognizable views. Both can be noisy; production should suppress accepted risks with documented exceptions. Security Hub pricing is per finding/check, so cost grows with the account.

### Backup strategy

Selection is tag-based (`backup=daily`) so new resources are covered when provisioning applies the tag. Daily recovery points expire after 35 days; monthly points move to cold storage after 30 days and expire after 365. Vault lock is off by default because it blocks teardown; production should turn it on after retention sign-off.

## Failure domains

- A single NAT gateway is a cost-saving dev choice and a shared egress failure. Production uses one per AZ.
- CloudTrail is multi-region, but the S3 bucket is regional. A regional S3 outage can delay delivery; CloudTrail buffers and retries.
- Config and GuardDuty are regional services. Enable them in every region used, or use Organizations delegated administration.
- The SNS topic is regional. Cross-region alerting requires a second subscription or a central event bus.

## Multi-account migration

1. Create a log-archive account and a security-tooling account.
2. Register the log-archive bucket as the organization trail destination; use a bucket policy with `aws:PrincipalOrgID`.
3. Delegate GuardDuty, Security Hub and Config administration to the security account.
4. Replace the per-account SNS topic with a central event bus or PagerDuty integration.
5. Add SCPs for region deny, root user deny, and public S3 deny.
6. Keep this repository as the workload-account baseline module called by each account's pipeline.
