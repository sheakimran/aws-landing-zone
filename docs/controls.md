# Control mapping and evidence

This is an engineering control map, not a certification. It shows what is implemented, how to verify it, and what remains.

## Control matrix

| Area | Control | Implementation | How to verify | Residual risk |
|---|---|---|---|---|
| Audit | Management events recorded in all regions | Multi-region CloudTrail with log-file validation | `aws cloudtrail get-trail-status`; inspect S3 objects | Service outages can delay delivery |
| Audit | Logs encrypted and retained | KMS key, SSE-KMS bucket, Glacier IR after 90 days | `aws s3api get-bucket-encryption`; lifecycle config | KMS key deletion is delayed 30 days |
| Audit | Root logins detected | CloudWatch metric filter + alarm + SNS | Trigger a test login in a sandbox; confirm alarm | Console login from a federated role is not root |
| Config | Resource configuration history | Config recorder, all supported resources, global types | `aws configservice describe-configuration-recorder-status` | No rules means no compliance evaluation |
| Detection | GuardDuty findings | Detector with S3, EKS audit, EBS malware, RDS login | `aws guardduty get-detector`; generate sample finding | Finding quality depends on data sources |
| Posture | Security Hub standards | FSBP and CIS 1.4 subscriptions | `aws securityhub get-enabled-standards` | Findings need triage and suppression workflow |
| Identity | Strong account password policy | 14 chars, complexity, 90-day age, 24-history | `aws iam get-account-password-policy` | Root user is not governed by this policy |
| Identity | External access review | IAM Access Analyzer account analyzer | `aws accessanalyzer list-findings` | Only resource policies, not unused permissions |
| Data | S3 public access blocked account-wide | Account public access block | `aws s3control get-public-access-block` | A future bucket policy can still be reviewed |
| Data | EBS encrypted by default | Account EBS encryption setting | `aws ec2 get-ebs-encryption-by-default` | Existing unencrypted volumes are not retroactively encrypted |
| Network | Private subnets have no public IPs | `map_public_ip_on_launch = false` | Describe subnets | NAT provides egress, not inbound |
| Network | Flow visibility | VPC flow logs to CloudWatch | `aws ec2 describe-flow-logs` | Flow logs do not inspect packet payload |
| Resilience | Backup for tagged resources | AWS Backup plans + tag selection | `aws backup list-backup-jobs`; restore test | Untagged resources are unprotected |
| Cost | Budget guardrail | Monthly budget, 80% actual and 100% forecast | `aws budgets describe-budgets` | Budgets notify, they do not stop spend |
| Response | Findings reach a human | SNS email subscription | Confirm subscription; publish test message | Email is not an on-call pager |

## Recommended next Config rules

Add these as a small, reviewed set before adding dozens:

- `encrypted-volumes`
- `s3-bucket-public-read-prohibited`
- `s3-bucket-public-write-prohibited`
- `root-access-key-check`
- `iam-password-policy`
- `required-tags` (Project, Environment, Owner, backup)
- `cloud-trail-encryption-enabled`
- `cloud-trail-log-file-validation-enabled`
- `vpc-flow-logs-enabled`
- `guardduty-enabled-centralized` (organization scope)

Each rule should have an owner, a remediation path, and an exception process. A failing rule with no owner is noise.

## Exception process

1. Open a ticket describing the resource, control, business reason, and compensating control.
2. Record the exception in the repository (for example `docs/exceptions/YYYY-MM-DD-<control>.md`).
3. Security Hub suppression or Config remediation must reference the ticket.
4. Set an expiry date; review before it lapses.
5. Never suppress a finding without a compensating control and an owner.

## Evidence collection

The reporter in `tools/evidence-reporter` produces a point-in-time JSON report:

```bash
curl -s http://localhost:8080/report | python -m json.tool
```

For an audit, store the report with the commit SHA and the Terraform plan. The report is evidence of configuration state, not proof that every workload is compliant.

## Known gaps

- No SCPs, Organizations, or Control Tower.
- No custom Config rules or conformance pack.
- No automated remediation (SSM Automation, Lambda).
- No SIEM export; Security Hub findings stay in AWS.
- No cross-region backup copy or cross-account vault.
- No WAF, Shield Advanced, or network firewall.
- No vulnerability management for EC2/containers; project 04 covers the supply chain.
