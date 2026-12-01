output "alerts_topic_arn" { value = aws_sns_topic.alerts.arn }
output "cloudtrail_arn" { value = aws_cloudtrail.this.arn }
output "logs_bucket" { value = aws_s3_bucket.logs.id }
output "logs_kms_key_arn" { value = aws_kms_key.logs.arn }
output "guardduty_detector_id" { value = aws_guardduty_detector.this.id }
