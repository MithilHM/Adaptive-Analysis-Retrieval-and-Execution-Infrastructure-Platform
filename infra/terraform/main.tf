terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.23.0"
    }
  }
}

provider "aws" {
  region = "us-west-2"
}

# --- EKS Cluster for Microservices ---
module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 19.0"

  cluster_name    = "aarex-production"
  cluster_version = "1.28"

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets

  eks_managed_node_groups = {
    standard_nodes = {
      min_size     = 2
      max_size     = 10
      desired_size = 3
      instance_types = ["t3.large"]
    }
    inference_nodes = {
      min_size     = 1
      max_size     = 5
      desired_size = 1
      instance_types = ["g4dn.xlarge"] # For local open-source LLMs if needed
    }
  }
}

# --- VPC & Networking ---
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"

  name = "aarex-vpc"
  cidr = "10.0.0.0/16"

  azs             = ["us-west-2a", "us-west-2b", "us-west-2c"]
  private_subnets = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
  public_subnets  = ["10.0.101.0/24", "10.0.102.0/24", "10.0.103.0/24"]

  enable_nat_gateway = true
  single_nat_gateway = true
}

# --- Managed Postgres (RDS) ---
resource "aws_db_instance" "aarex_postgres" {
  identifier        = "aarex-postgres"
  engine            = "postgres"
  engine_version    = "16"
  instance_class    = "db.t4g.large"
  allocated_storage = 100
  storage_type      = "gp3"
  
  db_name  = "aarex"
  username = "aarex_admin"
  password = var.db_password # Injected via variables/secrets

  vpc_security_group_ids = [aws_security_group.db_sg.id]
  db_subnet_group_name   = aws_db_subnet_group.default.name
  skip_final_snapshot    = true
}

resource "aws_db_subnet_group" "default" {
  name       = "aarex-db-subnet-group"
  subnet_ids = module.vpc.private_subnets
}

resource "aws_security_group" "db_sg" {
  name        = "aarex_db_sg"
  vpc_id      = module.vpc.vpc_id
}

variable "db_password" {
  type      = string
  sensitive = true
}
