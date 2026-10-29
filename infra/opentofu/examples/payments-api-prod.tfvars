service     = "payments-api"
environment = "prod"
team        = "payments-team"

# Three replicas at prod's larger requests (250m / 512Mi, 1Gi limit each), plus a rolling update's surge pod.
quota = {
  requests_cpu    = "1"
  requests_memory = "2Gi"
  limits_memory   = "4Gi"
  pods            = 4
}
