# GitOps (DF-10). Given the service's repository, the environment registers an Argo CD application that keeps the
# namespace in step with the chart on main, and a project confining it to the kinds of object the team may deploy by
# hand (DF-17) - so a commit cannot do what kubectl would not be allowed to.

variable "repo_url" {
  type        = string
  description = "The service's git repository. Left empty, the environment is deployed by hand."
  default     = ""
}

resource "kubernetes_manifest" "argocd_project" {
  count = var.repo_url == "" ? 0 : 1
  manifest = {
    apiVersion = "argoproj.io/v1alpha1"
    kind       = "AppProject"
    metadata = {
      name      = local.namespace
      namespace = "argocd"
    }
    spec = {
      sourceRepos  = [var.repo_url]
      destinations = [{ server = "https://kubernetes.default.svc", namespace = local.namespace }]
      # No cluster-scoped kind is listed, so none is allowed: no ClusterRoleBinding arrives by commit.
      namespaceResourceWhitelist = [
        { group = "apps", kind = "Deployment" },
        { group = "", kind = "Service" },
        { group = "", kind = "ConfigMap" },
        { group = "external-secrets.io", kind = "ExternalSecret" },
      ]
    }
  }
}

resource "kubernetes_manifest" "argocd_application" {
  count = var.repo_url == "" ? 0 : 1
  manifest = {
    apiVersion = "argoproj.io/v1alpha1"
    kind       = "Application"
    metadata = {
      name      = local.namespace
      namespace = "argocd"
    }
    spec = {
      project = kubernetes_manifest.argocd_project[0].manifest.metadata.name
      source = {
        repoURL        = var.repo_url
        targetRevision = "main"
        path           = "helm"
        helm           = { valueFiles = ["values-${var.environment}.yaml"] }
      }
      destination = {
        server    = "https://kubernetes.default.svc"
        namespace = kubernetes_namespace_v1.this.metadata[0].name
      }
      # Pruning and self-healing: git is the one way to change what runs here, and a change made any other way is undone.
      syncPolicy = { automated = { prune = true, selfHeal = true } }
    }
  }
}
