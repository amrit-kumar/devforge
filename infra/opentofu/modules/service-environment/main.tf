# One environment for one service: its namespace, the resources it may claim, and the defaults its containers get when a
# manifest leaves them out (DF-08). Environments differ by the variables passed in, never by copies of this module.

terraform {
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.35"
    }
    vault = {
      source  = "hashicorp/vault"
      version = "~> 5.11"
    }
  }
}

variable "service" {
  type        = string
  description = "Service name, lowercase-kebab; it becomes part of the namespace."
}

variable "environment" {
  type        = string
  description = "dev, test or prod."

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "The environment must be dev, test or prod."
  }
}

variable "team" {
  type        = string
  description = "Owning team, recorded on the namespace."
}

variable "quota" {
  type = object({
    requests_cpu    = string
    requests_memory = string
    limits_memory   = string
    pods            = number
  })
  description = "The most the whole namespace may claim."
}

locals {
  namespace = "${var.service}-${var.environment}"
  labels = {
    "app.kubernetes.io/part-of" = var.service
    "devforge/environment"      = var.environment
    "devforge/team"             = var.team
  }
}

resource "kubernetes_namespace_v1" "this" {
  metadata {
    name   = local.namespace
    labels = local.labels
  }
}

# A ceiling for the namespace as a whole, so one environment cannot starve the others on a shared cluster.
resource "kubernetes_resource_quota_v1" "this" {
  metadata {
    name      = "quota"
    namespace = kubernetes_namespace_v1.this.metadata[0].name
  }
  spec {
    hard = {
      "requests.cpu"    = var.quota.requests_cpu
      "requests.memory" = var.quota.requests_memory
      "limits.memory"   = var.quota.limits_memory
      "pods"            = tostring(var.quota.pods)
    }
  }
}

# Defaults for a container that arrives without requests or limits. The platform policy (DF-15) rejects such manifests
# in CI, but a namespace should not rely on every deploy having gone through CI - and under the quota above, a container
# without them would be refused outright.
resource "kubernetes_limit_range_v1" "this" {
  metadata {
    name      = "defaults"
    namespace = kubernetes_namespace_v1.this.metadata[0].name
  }
  spec {
    limit {
      type = "Container"
      default_request = {
        cpu    = "100m"
        memory = "128Mi"
      }
      default = {
        memory = "256Mi"
      }
    }
  }
}

# What the owning team may do here (DF-17). In dev and test it deploys directly. In prod it sees everything it runs - pods,
# logs, events - but changes arrive through the platform's deploy path, not from someone's laptop. The quota, the
# defaults, RBAC itself and Secrets are not the team's to touch in any environment.
locals {
  team_verbs = var.environment == "prod" ? ["get", "list", "watch"] : ["get", "list", "watch", "create", "update", "patch", "delete"]
}

resource "kubernetes_role_v1" "team" {
  metadata {
    name      = "team"
    namespace = kubernetes_namespace_v1.this.metadata[0].name
  }
  rule {
    api_groups = ["apps"]
    resources  = ["deployments"]
    verbs      = local.team_verbs
  }
  rule {
    api_groups = [""]
    resources  = ["services", "configmaps"]
    verbs      = local.team_verbs
  }
  # Which secrets the service receives (DF-11), not their values. The SecretStore, and with it the Vault path, stays the
  # platform's.
  rule {
    api_groups = ["external-secrets.io"]
    resources  = ["externalsecrets"]
    verbs      = local.team_verbs
  }
  rule {
    api_groups = ["apps"]
    resources  = ["replicasets"]
    verbs      = ["get", "list", "watch"]
  }
  rule {
    api_groups = [""]
    resources  = ["pods", "pods/log", "events"]
    verbs      = ["get", "list", "watch"]
  }
}

# On a real cluster the group comes from the identity provider's groups claim (Keycloak over OIDC). On kind, impersonation
# stands in for a signed-in member.
resource "kubernetes_role_binding_v1" "team" {
  metadata {
    name      = "team"
    namespace = kubernetes_namespace_v1.this.metadata[0].name
  }
  role_ref {
    api_group = "rbac.authorization.k8s.io"
    kind      = "Role"
    name      = kubernetes_role_v1.team.metadata[0].name
  }
  subject {
    kind      = "Group"
    name      = var.team
    api_group = "rbac.authorization.k8s.io"
  }
}

output "namespace" {
  value = kubernetes_namespace_v1.this.metadata[0].name
}
