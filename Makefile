.PHONY: init fmt validate plan apply destroy security
ENV ?= dev

init:
	terraform init -backend-config=envs/$(ENV)/backend.hcl

fmt:
	terraform fmt -recursive

validate:
	terraform init -backend=false
	terraform validate

plan:
	terraform plan -var-file=envs/$(ENV)/terraform.tfvars

apply:
	terraform apply -var-file=envs/$(ENV)/terraform.tfvars

destroy:
	terraform destroy -var-file=envs/$(ENV)/terraform.tfvars

security:
	./scripts/validate.sh
