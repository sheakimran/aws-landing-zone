bucket         = "aws-landing-zone-tfstate-REPLACE"
key            = "landing-zone/dev/terraform.tfstate"
region         = "us-east-1"
dynamodb_table = "aws-landing-zone-tfstate-lock"
encrypt        = true
