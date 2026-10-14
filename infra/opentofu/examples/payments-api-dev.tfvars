service     = "payments-api"
environment = "dev"
team        = "payments-team"

# Enough for the golden-path chart's two replicas (100m / 256Mi requested, 512Mi limit each) and a rolling update's surge
# pod, and no more.
quota = {
  requests_cpu    = "500m"
  requests_memory = "1Gi"
  limits_memory   = "2Gi"
  pods            = 3
}
