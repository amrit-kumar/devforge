# DevForge

An internal developer platform that runs on one machine. A developer enters a service name, an owning team and a port,
in a small React portal or in Backstage, and gets a Spring Boot service that already has a Dockerfile, a CI pipeline
with security scans and policy checks, a Helm chart with dev, test and prod values, tracing, a Grafana dashboard and a
catalog entry. The platform then gives the service an environment on Kubernetes with OpenTofu, deploys it with Argo CD
from a Git server inside the cluster, supplies its secrets from Vault, and scores it against the platform's standards.

## Why

When every team sets up new services by hand, each one ends up with a slightly different Dockerfile, pipeline and
chart, and the standards only exist in a wiki. DevForge moves those standards into the template and the platform, so a
new service meets them from the start, and a scorecard shows which services still do.

## How it fits together

```mermaid
flowchart TB
    dev[Developer] --> portal[React portal]
    dev --> backstage[Backstage]
    portal --> api[Catalog API]
    api --> scaffolder[scaffold.py]
    backstage --> actions[Backstage scaffolder with DevForge actions]
    scaffolder --> svc[Generated service]
    actions --> svc
    svc -.->|catalog-info.yaml| api
    svc -.->|catalog-info.yaml| backstage
    svc --> gitea[Gitea in the cluster]
    gitea --> argo[Argo CD]
    tofu[OpenTofu module] --> env[Service environment on kind]
    argo --> env
    vault[Vault] --> eso[External Secrets] --> env
    svc --> score[Scorecard]
```

Services describe themselves in a Backstage-format `catalog-info.yaml`. The FastAPI catalog and Backstage both read
those files and the team list in `catalog/org.yaml`, so both portals see the same catalog. Services come from one
golden-path template, rendered either by `scaffolder/scaffold.py` (behind the catalog API and the React portal) or by
Backstage's own scaffolder with two DevForge actions. Each environment on Kubernetes comes from one OpenTofu module,
and Argo CD keeps it in step with the service's repository.

## The golden path

`templates/java-service` renders a service in 18 files:

| Part | What the service gets |
|---|---|
| `pom.xml`, `src/`, `README.md` | Spring Boot 4.1 app with Actuator on a separate management port, graceful shutdown and OpenTelemetry tracing |
| `Dockerfile` | multi-stage build on Temurin 21, Alpine packages upgraded at build time, runs as uid 10001 |
| `.github/workflows/ci.yml` | build, image scan, dependency scan, secret scan, Semgrep, a policy check on the rendered chart, CycloneDX SBOM |
| `helm/` | Deployment with three probes, Service, ConfigMap, ExternalSecret, values for dev, test and prod, rollout strategies |
| `observability/dashboard.json` | Grafana dashboard: requests per second by route, server errors, p95 latency, heap |
| `catalog-info.yaml` | catalog entry with owner, lifecycle and an availability objective |
| `policy/kubernetes.rego` | the platform's policies, copied in when the service is generated |

Generated, built and started with nothing edited in between:

```bash
python scaffolder/scaffold.py java-service --name payments-api --owner payments-team --description "Takes card payments." --out ./generated
cd generated/payments-api && mvn package && java -jar target/*.jar
```

```
generated payments-api -> generated/payments-api (18 files)
BUILD SUCCESS

GET /                : {"version":"local","owner":"payments-team","environment":"local","service":"payments-api"}
readiness (9090)     : UP
liveness  (9090)     : UP
prometheus lines     : 195
/actuator on :8080   : 404
traces in Jaeger     : http get /
helm lint            : clean
```

Actuator only answers on the management port; on the application port it is a 404.

## What the platform does

### Catalog

- `catalog/api.py` registers a service from its own `catalog-info.yaml` and checks the owner against the three teams in
  `catalog/org.yaml`. A bad descriptor is refused with every problem listed, YAML with a hostile tag is refused, and
  entries survive a restart.
- Backstage 1.54 reads the same files. With it running, the catalog held the three teams, the golden-path template and
  the portal itself, with every owner resolved to a team.

### Creating services

- The React portal calls the catalog API's `POST /services`, which generates the service, registers it and scores it.
  A service created through the form came out as 18 files, registered and scored, and a name already in use was
  refused on screen.
- In Backstage the same template runs in Backstage's scaffolder, with the owning team picked from the catalog. Two
  custom actions, `devforge:fetch:policies` and `devforge:publish:local`, copy in the platform's policies and write the
  service to `generated/<name>`, refusing a name that is taken. A service created through Backstage was byte-identical
  to the Python scaffolder's output (18 of 18 files with the same SHA-256), built with Maven, passed 21 of 21 policy
  tests, and appeared in the catalog 106 s after its files were written, with no manual refresh.

### Environments

- One OpenTofu module creates a service environment: namespace, resource quota, container defaults (a LimitRange), the
  owning team's Role and RoleBinding, a service account, a Vault policy and Kubernetes auth role, a SecretStore, and an
  Argo CD project and application.
- dev, test and prod come from the same chart and module with different values (`helm/values-<env>.yaml` in the
  service, `infra/opentofu/examples/<service>-<env>.tfvars` here), and each service environment has its own OpenTofu
  workspace. prod runs 3 replicas with 250m CPU and 512Mi requested, a 1Gi limit, and one trace sampled in ten.
- Checked on kind: all three environments ran side by side, the quota refused a fourth pod, prod's variables applied in
  dev's workspace failed at the plan, and `destroy` removed everything.

### GitOps

Gitea runs inside the cluster, and Argo CD (the core install, without its UI) deploys each environment from the
service's repository. A commit rolled out version 0.2.0 in 50 s, a change made by hand with kubectl was reverted in
5 s, and a ClusterRoleBinding added through Git was refused, because the environment's Argo CD project doesn't allow
cluster-scoped objects.

### Secrets

Values live in Vault under `secret/<service>/<environment>` and reach the pod through External Secrets and the
namespace's SecretStore; the chart only lists key names. A value written to Vault reached the pod without appearing in
any generated file, a rotated value reached the Kubernetes Secret within 50 s, and prod's SecretStore was refused
access to dev's path.

### Security scanning and policy

- The pipeline fails on a finding from any of four scans: Trivy on the image's OS packages, Trivy on the libraries in
  the built jar, Trivy's secret scanner on the source, and Semgrep's Java rules. A CycloneDX SBOM is kept with every
  run. The golden path passes all four, and one planted problem each made every scan fail.
- conftest checks the rendered chart against `policies/kubernetes.rego`: readiness and liveness probes, a memory
  request and limit, pinned image tags, `runAsNonRoot`, and no LoadBalancer or NodePort Services. The generated chart
  passes, and five planted violations failed with their reasons.
- Scanning the golden path found Tomcat 11.0.24, managed by Spring Boot 4.1.1, with three critical CVEs, so the template
  pins 11.0.25. The image also upgrades its Alpine packages, because the base image was behind fixes Alpine had already
  published.

### Team permissions

A team's group can deploy to its own dev and test namespaces, can only read in prod, and can't change quotas, RBAC or
Secrets anywhere. Checked on kind: allowed in dev; refused in prod, in another team's namespace, on its quota and on
Secrets.

### Rollouts

The chart's `strategy` value picks a rolling update (the default), a canary, or blue-green. On kind, 0 of 3,567
requests failed during a rolling update, blue-green switched over and back, and a canary running one pod in four
answered 88 of 400 requests. Pods wait five seconds before shutting down, so requests already on their way still land.

### Observability

Generated services send traces over OTLP with nothing to configure, and a generated service's requests showed up in
Jaeger. Grafana loaded the generated dashboard with data in all four panels.

### Scorecard

`scorecard/scorecard.py` checks things a service can't just declare: a catalog entry with an owner, lifecycle and
description; a README with content; HIGH or CRITICAL findings in the built jar; and the share of successful requests
over the last hour, from Prometheus, against the objective in `catalog-info.yaml`. Test coverage is reported as not
measured. The golden path passed, and a copy with no owner, no README, a critical CVE and 17% server errors failed all
four checks.

## A run, end to end

One command generates a service, and nothing in it is edited afterwards:

```
python scaffolder/scaffold.py java-service --name billing-api --owner payments-team \
  --description "Issues invoices and tracks what is owed." --out ./generated

generated billing-api -> generated/billing-api (18 files)
mvn -q package      exit 0, target/billing-api-0.1.0-SNAPSHOT.jar

GET /                 {"service":"billing-api","environment":"local","owner":"payments-team","version":"local"}
readiness on :9090    {"status":"UP"}
liveness  on :9090    {"status":"UP"}
GET /actuator on :8080   404          <- the management split is real, not a note in a file
/actuator/prometheus     369 lines
```

Its chart renders and passes the platform's own policies, which the scaffolder copied into the service:

```
helm template billing-api helm/          95 lines of manifests
conftest test --policy policy manifests.yaml
  21 tests, 21 passed, 0 warnings, 0 failures, 0 exceptions
```

It registers itself in the catalog by the descriptor it was generated with, and appears in the portal:

```
POST /entities  (content-type: application/yaml, its own catalog-info.yaml)
  {"name":"billing-api","result":"registered"}
```

![The DevForge portal, with the new service in the catalog](docs/screenshots/portal.png)

![The catalog API's generated documentation](docs/screenshots/catalog-api-docs.png)

Then the scorecard, which is the part that refuses to be talked round:

```
billing-api (owner: payments-team)
  catalog          pass          owner, lifecycle and description set
  docs             pass          README.md, 11 lines beyond headings
  vulnerabilities  fail          5 HIGH/CRITICAL, 0 critical: CVE-2026-68497, CVE-2026-89407, CVE-2026-89425
  slo              not measured  no Prometheus to ask
  coverage         not measured  no JaCoCo report - automated tests are deferred in this portfolio (ADR-0002)
  overall          fail
```

That `fail` is the scorecard working, not the platform breaking. The golden path passed its scans when it was
written; months later the same jar carries five HIGH or CRITICAL advisories that have been published since, and the
scorecard says so without being asked. A platform that only ever reports green is one nobody should trust. The fix
is to bump the template's managed versions and regenerate, which is the loop this is meant to drive.

## Tech stack

| Area | Used |
|---|---|
| Portals | Backstage 1.54 (Node, Yarn 4), React 19 with Vite and TypeScript |
| Platform tools | Python 3.12, FastAPI, PyYAML |
| Golden path | Java 21, Spring Boot 4.1, Maven, Docker, Helm, GitHub Actions |
| Kubernetes | kind, Argo CD, Gitea, Vault in dev mode, External Secrets Operator |
| Infrastructure as code | OpenTofu |
| Security | Trivy, Semgrep, conftest with Rego policies, CycloneDX |
| Observability | OpenTelemetry, Jaeger, Prometheus, Grafana |

## Running it

Needs Docker, kubectl with a kind cluster, Java 21 and Maven, Python 3.12, and Node 22 or 24. Helm and OpenTofu run
from their container images (`alpine/helm:4.3.0` and `ghcr.io/opentofu/opentofu:1.12.6`), so neither needs installing.

### Catalog API and React portal

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # .venv/bin/python outside Windows
npm --prefix portal install
npm --prefix portal run build
.venv/Scripts/python -m uvicorn catalog.api:app --port 7007
```

The portal is served at http://localhost:7007 and the API docs at http://localhost:7007/docs. A service can also
register itself:

```bash
curl -X POST localhost:7007/entities -H "content-type: application/yaml" --data-binary @generated/payments-api/catalog-info.yaml
```

### Backstage

Yarn comes through corepack. The install is large: 2,717 packages, about 1.1 GB.

```bash
cd backstage
yarn install
yarn start
```

The app runs on http://localhost:3000 (sign in as a guest) and the backend on port 7008. Choose Create, then the
Production Java service template, and fill in the name, owning team, description and port.

### Deploying a generated service to kind

The commands use this setup's kind cluster, `fincore`, which the FinCore project in this portfolio deploys to as well.
`docker save | ctr import` does what `kind load docker-image` does, without needing the kind CLI.

```bash
docker build -t payments-api:0.1.0 generated/payments-api
docker save payments-api:0.1.0 | docker exec -i fincore-control-plane ctr -n k8s.io images import -
docker run --rm -v "$PWD/generated/payments-api/helm:/chart" alpine/helm:4.3.0 template payments-api /chart > payments-api.yaml
kubectl create namespace devforge-demo
kubectl apply -n devforge-demo -f payments-api.yaml
```

### Platform services, once per cluster

Vault's root token and Gitea's admin password are generated at install time and stay in the cluster.

```bash
kubectl create namespace vault
kubectl create secret generic vault-dev-token -n vault --from-literal=token="$(openssl rand -hex 24)"
kubectl apply -f infra/vault/vault-dev.yaml

kubectl create namespace external-secrets
docker run --rm --entrypoint sh alpine/helm:4.3.0 -c 'helm repo add es https://charts.external-secrets.io >/dev/null && helm template external-secrets es/external-secrets --version 2.10.0 -n external-secrets --set installCRDs=true' \
  | kubectl apply --server-side -n external-secrets -f -

kubectl create namespace git
kubectl create secret generic gitea-admin -n git --from-literal=password="$(openssl rand -hex 24)"
kubectl apply -f infra/gitea/gitea.yaml

kubectl create namespace argocd
kubectl apply --server-side -k infra/argocd
```

### An environment with OpenTofu

OpenTofu runs on the kind Docker network so it can reach the API server by container name, which needs a copy of the
kubeconfig using that name. The copy holds admin credentials, so keep it outside the repository.

```bash
kubectl config view --minify --raw --context kind-fincore \
  | sed -E 's#server: https://127\.0\.0\.1:[0-9]+#server: https://fincore-control-plane:6443#' > ~/kubeconfig-kind
export VAULT_TOKEN="$(kubectl get secret vault-dev-token -n vault -o jsonpath='{.data.token}' | base64 -d)"
tofu() { docker run --rm -it --network kind -v "$PWD/infra/opentofu:/work" -w /work -v "$HOME/kubeconfig-kind:/kubeconfig:ro" -e KUBE_CONFIG_PATH=/kubeconfig -e VAULT_ADDR=http://fincore-control-plane:30820 -e VAULT_TOKEN ghcr.io/opentofu/opentofu:1.12.6 "$@"; }

tofu init
tofu workspace select -or-create=true payments-api-dev
tofu apply -var-file=examples/payments-api-dev.tfvars
```

For GitOps, push the service to Gitea (inside the cluster it is `http://gitea.git.svc:3000/`, and a first push as
`platform` creates the repository), then give the environment its address:

```bash
tofu apply -var-file=examples/payments-api-dev.tfvars -var repo_url=http://gitea.git.svc:3000/platform/payments-api.git
```

From then on the namespace follows `main`. For test or prod, use the matching workspace, tfvars file and
`helm/values-<env>.yaml`.

### Scorecard

```bash
python scorecard/scorecard.py generated/payments-api --prometheus "$PROMETHEUS_URL"
```

Add `--json` for machine-readable output.

## Things that went wrong

- Generated services picked up a `target/` folder that a local build had left inside the template, because the
  scaffolders copied everything in the skeleton. Both now skip it.
- Backstage rejected the template: an unquoted `parseEntityRef({ ... })` expression parsed as a nested YAML mapping, and
  with no template loaded every scaffolder task returned 404. The expression is quoted now.
- Services created in Backstage were missing the platform's policies, so their first CI run would have failed.
  Backstage's `fetch:plain` refuses paths outside the template's folder and the policies live two levels up, which is
  why `devforge:fetch:policies` exists.

## Limits

- Only the Java service template is built so far.
- Generated services are written to disk and pushed to Gitea by hand. Nothing is published to a hosted Git provider,
  since that needs credentials and someone with the authority to use them.
- The template's GitHub Actions workflow has not run on GitHub. Its scans and policy check were run locally against
  generated services.

## Design decisions

- [ADR-0001](docs/adr/ADR-0001-catalog-api-and-react-portal.md): a catalog API and a React portal first, Backstage later
- [ADR-0002](docs/adr/ADR-0002-testing-deferred.md): automated tests deferred; verification by generating, building,
  running and deploying
- [ADR-0003](docs/adr/ADR-0003-opentofu-and-kind.md): OpenTofu over Terraform, kind over a cloud cluster
- [ADR-0004](docs/adr/ADR-0004-backstage-portal.md): Backstage as the portal, reading the files DevForge already has

## Testing

There is no automated test suite in this repository yet (see ADR-0002). Each feature was checked by generating a
service, building and running it and deploying it to kind, and the results above come from those runs.

## Project layout

```
devforge/
├── backstage/        Backstage app; the DevForge scaffolder actions are in packages/backend
├── portal/           React portal
├── catalog/          catalog API and the team list
├── scaffolder/       renders the template into a service
├── scorecard/        the developer scorecard
├── templates/
│   └── java-service/ the golden path
├── policies/         Rego policies for Kubernetes manifests
├── infra/
│   ├── opentofu/     the service environment module and example variables
│   ├── argocd/       Argo CD core install
│   ├── gitea/        Git server for the cluster
│   └── vault/        development Vault
└── docs/adr/
```

## Skills

- Platform engineering and developer experience: golden paths, self-service provisioning, a service catalog
- Backstage: catalog setup, software templates and custom scaffolder actions in TypeScript
- React 19 with Vite and TypeScript
- Python and FastAPI for the catalog API, scaffolder and scorecard
- Kubernetes and Helm: probes, rollout strategies (rolling, canary, blue-green), RBAC, quotas and limit ranges
- GitOps with Argo CD and Gitea
- Infrastructure as code with OpenTofu, one workspace per environment
- Secrets management with Vault and the External Secrets Operator
- DevSecOps: Trivy, Semgrep, secret scanning, CycloneDX SBOMs, policy as code with conftest and Rego
- CI pipeline design with GitHub Actions
- Observability bootstrap with OpenTelemetry, Prometheus and Grafana
- Java 21 and Spring Boot 4.1
