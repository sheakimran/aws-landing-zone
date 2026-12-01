variable "name" { type = string }
variable "aws_region" { type = string }
variable "account_id" { type = string }
variable "partition" { type = string }
variable "alert_email" { type = string }
variable "cloudtrail_retention_days" { type = number }
variable "tags" { type = map(string) }
