terraform {
  required_version = ">= 1.6.0"
  backend "s3" {
    bucket         = "autonomy-cloud-tfstate-dev"
    key            = "dev/terraform.tfstate"
    region         = "us-west-2"
    dynamodb_table = "autonomy-cloud-tflock"
    encrypt        = true
  }
}

provider "aws" {
  region = "us-west-2"
}

module "networking" {
  source      = "../../modules/networking"
  project     = "autonomy-cloud"
  environment = "dev"
}
