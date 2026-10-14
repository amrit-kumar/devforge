# Provisions the supporting infrastructure for a service's environment (DF-08).
#
#   tofu init
#   tofu apply -var-file=examples/payments-api-dev.tfvars
#
# The Kubernetes provider reads KUBE_CONFIG_PATH (and KUBE_CTX) from the environment, so the same configuration applies
# to the local kind cluster or to any other cluster without an edit here.

terraform {
  required_version = ">= 1.8"
}

provider "kubernetes" {}

variable "service" {
  type = string
}

variable "environment" {
  type = string
}

variable "team" {
  type = string
}

variable "quota" {
  type = object({
    requests_cpu    = string
    requests_memory = string
    limits_memory   = string
    pods            = number
  })
}

module "environment" {
  source      = "./modules/service-environment"
  service     = var.service
  environment = var.environment
  team        = var.team
  quota       = var.quota
}

output "namespace" {
  value = module.environment.namespace
}
