service     = "payments-api"
environment = "test"
team        = "payments-team"

# The test values' two replicas at the chart's default requests, plus a rolling update's surge pod.
quota = {
  requests_cpu    = "500m"
  requests_memory = "1Gi"
  limits_memory   = "2Gi"
  pods            = 3
}
