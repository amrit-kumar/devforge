# Secrets for this environment live in Vault at secret/<service>/<environment> (DF-11), never in a template or a values
# file. The service's account may read that one path. External Secrets logs in to Vault as that account, through the
# namespace's SecretStore, and keeps a Kubernetes Secret in step with what Vault holds.

variable "vault_address" {
  type        = string
  description = "Vault as workloads inside the cluster reach it."
  default     = "http://vault.vault.svc:8200"
}

resource "kubernetes_service_account_v1" "service" {
  metadata {
    name      = var.service
    namespace = kubernetes_namespace_v1.this.metadata[0].name
  }
}

resource "vault_policy" "service" {
  name   = local.namespace
  policy = <<-EOT
    path "secret/data/${var.service}/${var.environment}" {
      capabilities = ["read"]
    }
  EOT
}

# A login as the service account, from this namespace only, yields a ten-minute token carrying the policy above and
# nothing else.
resource "vault_kubernetes_auth_backend_role" "service" {
  backend                          = "kubernetes"
  role_name                        = local.namespace
  bound_service_account_names      = [kubernetes_service_account_v1.service.metadata[0].name]
  bound_service_account_namespaces = [kubernetes_namespace_v1.this.metadata[0].name]
  token_policies                   = [vault_policy.service.name]
  token_ttl                        = 600
}

resource "kubernetes_manifest" "secret_store" {
  manifest = {
    apiVersion = "external-secrets.io/v1"
    kind       = "SecretStore"
    metadata = {
      name      = "vault"
      namespace = kubernetes_namespace_v1.this.metadata[0].name
    }
    spec = {
      provider = {
        vault = {
          server  = var.vault_address
          path    = "secret"
          version = "v2"
          auth = {
            kubernetes = {
              mountPath         = "kubernetes"
              role              = vault_kubernetes_auth_backend_role.service.role_name
              serviceAccountRef = { name = kubernetes_service_account_v1.service.metadata[0].name }
            }
          }
        }
      }
    }
  }
}
