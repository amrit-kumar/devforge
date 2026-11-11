# Provisions the supporting infrastructure for a service's environment (DF-08). Each service environment is its own
# workspace, and so has its own state (DF-09):
#
#   tofu init
#   tofu workspace select -or-create=true payments-api-dev
#   tofu apply -var-file=examples/payments-api-dev.tfvars
#
# The Kubernetes provider reads KUBE_CONFIG_PATH (and KUBE_CTX) from the environment, so the same configuration applies
# to the local kind cluster or to any other cluster without an edit here.

terraform {
  required_version = ">= 1.8"
}

provider "kubernetes" {}

# VAULT_ADDR and VAULT_TOKEN come from the environment as well (DF-11) - an operator's token, never a file here.
provider "vault" {}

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

variable "repo_url" {
  type        = string
  description = "The service's git repository, for Argo CD (DF-10). Left empty, the environment is deployed by hand."
  default     = ""
}

module "environment" {
  source      = "./modules/service-environment"
  service     = var.service
  environment = var.environment
  team        = var.team
  quota       = var.quota
  repo_url    = var.repo_url
}

output "namespace" {
  value = module.environment.namespace

  # One environment's variables applied in another's workspace would replace that environment's namespace, and everything
  # running in it. A mismatch fails the plan, so nothing is applied.
  precondition {
    condition     = terraform.workspace == "${var.service}-${var.environment}"
    error_message = "Workspace ${terraform.workspace} is not ${var.service}-${var.environment}. Run: tofu workspace select -or-create=true ${var.service}-${var.environment}"
  }
}
