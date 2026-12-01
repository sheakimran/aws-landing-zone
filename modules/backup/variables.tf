variable "name" { type = string }
variable "account_id" { type = string }
variable "partition" { type = string }
variable "alert_topic_arn" { type = string }
variable "enable_vault_lock" { type = bool }
variable "tags" { type = map(string) }
