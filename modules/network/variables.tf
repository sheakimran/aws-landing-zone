variable "name" { type = string }
variable "cidr_block" { type = string }
variable "azs" { type = list(string) }
variable "single_nat_gateway" { type = bool }
variable "enable_interface_endpoints" { type = bool }
variable "log_retention_days" { type = number }
variable "tags" { type = map(string) }
