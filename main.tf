locals {
  name = "${var.project_name}-${var.environment}"
  azs  = slice(data.aws_availability_zones.available.names, 0, 3)

  tags = merge(
    {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "terraform"
      Owner       = "cloud-platform"
      CostCenter  = "engineering"
    },
    var.tags,
  )
}

module "network" {
  source = "./modules/network"

  name                       = local.name
  cidr_block                 = var.vpc_cidr
  azs                        = local.azs
  single_nat_gateway         = var.single_nat_gateway
  enable_interface_endpoints = var.enable_interface_endpoints
  log_retention_days         = var.log_retention_days
  tags                       = local.tags
}

module "security" {
  source = "./modules/security"

  name                      = local.name
  aws_region                = var.aws_region
  account_id                = data.aws_caller_identity.current.account_id
  partition                 = data.aws_partition.current.partition
  alert_email               = var.alert_email
  cloudtrail_retention_days = var.cloudtrail_retention_days
  tags                      = local.tags
}

module "backup" {
  source = "./modules/backup"

  name              = local.name
  account_id        = data.aws_caller_identity.current.account_id
  partition         = data.aws_partition.current.partition
  alert_topic_arn   = module.security.alerts_topic_arn
  enable_vault_lock = var.enable_vault_lock
  tags              = local.tags
}

module "budget" {
  source = "./modules/budget"

  name               = local.name
  monthly_budget_usd = var.monthly_budget_usd
  alert_email        = var.alert_email
  tags               = local.tags
}
