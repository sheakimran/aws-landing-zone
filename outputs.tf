output "vpc_id" { value = module.network.vpc_id }
output "private_subnet_ids" { value = module.network.private_subnet_ids }
output "public_subnet_ids" { value = module.network.public_subnet_ids }
output "cloudtrail_arn" { value = module.security.cloudtrail_arn }
output "security_alerts_topic_arn" { value = module.security.alerts_topic_arn }
output "backup_vault_arn" { value = module.backup.vault_arn }
output "budget_name" { value = module.budget.budget_name }
