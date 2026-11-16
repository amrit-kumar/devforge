# ${{ values.name }}

${{ values.description }}

Owned by ${{ values.owner }}. Generated from DevForge's java-service golden path, so it builds and runs as it is.

## Run it

    mvn package
    java -jar target/*.jar

`GET /` on port ${{ values.port }} answers with the service's name, owner, environment and version. Health, info and
Prometheus metrics are on the management port, 9090, which is never routed through the Service.

## What came with it

- `helm/` - the chart: a values file per environment, `strategy` for rolling, canary or blue-green, and `secrets` for
  the names the service reads from Vault at `secret/${{ values.name }}/<environment>`.
- `.github/workflows/ci.yml` - build, image, the platform's policy and four security scans.
- `observability/dashboard.json` - the service's Grafana dashboard.
- `catalog-info.yaml` - its catalog entry, including the availability it promises.
