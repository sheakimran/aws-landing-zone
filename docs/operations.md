# Operations

## Daily checks

```bash
aws cloudtrail get-trail-status --name landing-zone-dev-trail \
  --query '{Logging:IsLogging,Latest:LatestDeliveryTime,Error:LatestDeliveryError}'
aws configservice describe-configuration-recorder-status \
  --query 'ConfigurationRecordersStatus[0].{recording:recording,lastStatus:lastStatus}'
aws guardduty list-detectors
aws securityhub get-enabled-standards --query 'StandardsSubscriptions[].StandardsArn'
aws backup list-backup-jobs --by-backup-vault-name landing-zone-dev-vault --max-results 10
```

The evidence reporter packages these checks into one JSON document.

## Alert triage

### GuardDuty finding

1. Open the finding in GuardDuty; record severity, resource, actor, and first/last seen.
2. Do not terminate an instance before capturing volatile evidence if the finding is high severity.
3. Isolate the resource with a restrictive security group or remove its IAM permissions.
4. Rotate credentials if the finding involves exposed keys or anomalous API activity.
5. Follow the account incident-response plan; preserve CloudTrail and VPC flow logs.
6. Document the timeline and root cause; add a preventive control.

### Root account login

1. Confirm whether the login was authorized and MFA was used.
2. If not authorized: rotate the root password, rotate MFA, review CloudTrail for all root actions, and contact AWS Support.
3. Root access keys should not exist. Check `aws iam list-access-keys --user-name root` is not valid for root; use the credential report or console.

### Security Hub finding

1. Identify the standard and control ID.
2. Decide: remediate, suppress with an approved exception, or accept the risk with an owner.
3. Do not bulk-disable a standard to reduce noise; fix the underlying resource or document the exception.

### Config not recording

```bash
aws configservice describe-configuration-recorders
aws configservice describe-delivery-channels
aws configservice describe-configuration-recorder-status
aws iam get-role --role-name landing-zone-dev-config
```

Common causes: the role lost S3 permissions, the bucket policy was changed, or the recorder was stopped manually. Restart with:

```bash
aws configservice start-configuration-recorder --configuration-recorder-name landing-zone-dev-recorder
```

### CloudTrail stopped or delivery errors

```bash
aws cloudtrail get-trail-status --name landing-zone-dev-trail
aws cloudtrail describe-trails --trail-name-list landing-zone-dev-trail
aws s3api get-bucket-policy --bucket <log-bucket>
```

Check the bucket policy, KMS key policy, and CloudWatch Logs role. Re-apply Terraform if drift is the cause. Do not create a second trail with the same name.

### Backup job failed

```bash
aws backup list-backup-jobs --by-backup-vault-name landing-zone-dev-vault \
  --query 'BackupJobs[?State==`FAILED`].[BackupJobId,ResourceArn,StatusMessage]'
aws backup describe-backup-job --backup-job-id <id>
```

Common causes: the resource is unsupported, the backup role lacks permissions, KMS key policy blocks the role, or the resource was deleted. Fix the role/key, then run an on-demand job. Do not assume the next schedule will succeed.

### Restore test

1. Choose a non-production recovery point.
2. Restore into an isolated VPC/subnet with no production routes.
3. Validate data integrity and application access.
4. Record restore duration and any manual steps.
5. Delete the restored resource after validation.

```bash
aws backup start-restore-job \
  --recovery-point-arn <arn> \
  --metadata file://restore-metadata.json \
  --iam-role-arn <backup-role-arn>
aws backup describe-restore-job --restore-job-id <id>
```

`restore-metadata.json` is resource-specific; see the AWS Backup documentation for the resource type. A restore that has not been tested is not a backup.

### Budget alert

1. Open Cost Explorer and group by service and tag.
2. Identify the top delta versus the prior month.
3. Check for forgotten NAT gateways, interface endpoints, EKS clusters, idle load balancers, and CloudWatch log ingestion.
4. If spend is expected, raise the budget with an owner and an expiry; do not silently ignore it.

### SNS email not arriving

```bash
aws sns list-subscriptions-by-topic --topic-arn <topic-arn>
aws sns get-subscription-attributes --subscription-arn <subscription-arn>
```

Confirm the subscription. Check spam and the AWS notification email settings. For production, replace email with PagerDuty or Slack via Chatbot.

## Change management

- All changes through a pull request with `terraform plan` output.
- Account-wide settings (S3 BPA, EBS encryption, password policy, Security Hub) require a second reviewer.
- Do not run `terraform apply` from a laptop against production; use a protected CI environment with short-lived credentials.
- Record the apply time, commit SHA, and plan artifact in the change ticket.

## Incident severity

| Severity | Example | Response |
|---|---|---|
| SEV1 | Active credential compromise, root login by an attacker | Immediate containment, AWS Support, executive notification |
| SEV2 | GuardDuty high-severity finding, CloudTrail stopped | On-call within 15 minutes, contain and preserve evidence |
| SEV3 | Config delivery failing, backup job failed | Fix within one business day, verify next run |
| SEV4 | Budget threshold, non-urgent Security Hub finding | Triage in the next sprint |

## Teardown checklist

1. Disable Config recorder.
2. Delete backup recovery points and vault (vault lock may delay this).
3. Empty the versioned log bucket, including delete markers.
4. `terraform destroy`.
5. Destroy bootstrap state only if you intentionally want to lose history.
