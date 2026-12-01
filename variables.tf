variable "project_name" {
  description = "Short resource prefix."
  type        = string
  default     = "landing-zone"
}

variable "environment" {
  description = "Environment name."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging or prod."
  }
}

variable "aws_region" {
  description = "AWS region."
  type        = string
  default     = "us-east-1"
}

variable "vpc_cidr" {
  description = "VPC CIDR. /16 is recommended for three AZs."
  type        = string
  default     = "10.60.0.0/16"
}

variable "single_nat_gateway" {
  description = "Use one NAT gateway (dev) or one per AZ (prod)."
  type        = bool
  default     = true
}

variable "enable_interface_endpoints" {
  description = "Create private interface endpoints for common AWS APIs."
  type        = bool
  default     = false
}

variable "alert_email" {
  description = "Email subscribed to security and budget alerts. Required for a useful setup."
  type        = string
  default     = "security@example.com"
}

variable "monthly_budget_usd" {
  description = "Monthly cost budget in USD."
  type        = number
  default     = 500
}

variable "cloudtrail_retention_days" {
  description = "CloudWatch retention for CloudTrail events."
  type        = number
  default     = 90
}

variable "log_retention_days" {
  description = "CloudWatch retention for VPC flow logs."
  type        = number
  default     = 30
}

variable "enable_vault_lock" {
  description = "Enable AWS Backup vault lock. This makes destroy harder, so it is off by default."
  type        = bool
  default     = false
}

variable "tags" {
  description = "Additional tags."
  type        = map(string)
  default     = {}
}
