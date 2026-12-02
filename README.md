# DevForge

Internal Developer Platform — a service catalog, golden-path templates and self-service provisioning
that turn "start a new production service" from a two-week copy-paste exercise into a form submission.

> **Status: 20 of 20 features working** (DF-01 … DF-20). The golden path is verified by
> generating a service and running it — see [Golden path](#golden-path-proof).

---

## Problem

Every team in an organisation independently recreates the same things, slightly differently each time:

- repository structure and build configuration
- Dockerfiles, usually with a different base image and a different set of mistakes
- CI pipelines — build, test, scan — reinvented per team
- Kubernetes manifests and Helm charts
- monitoring, dashboards and alerts, if they get done at all
- security configuration and secret handling
- deployment workflows

The cost is not just the duplicated effort. It is that **standards exist only in documentation nobody
reads**, so security scanning is missing from a third of services, observability is inconsistent, and
nobody can answer "which services are below our reliability bar" without asking each team.

## Purpose

Build an Internal Developer Platform with **golden paths**: an opinionated, supported route from idea
to a running, observable, scanned, deployed service — where the standard is the easiest option rather
than a policy document.

```
Developer Portal → Service Catalog → Template Engine
    → repo + Docker + CI + Helm + Terraform + dashboards
        → GitOps deployment → scorecard
```

This is the repository that argues for Lead/Staff scope: improving how *other teams* build, not
shipping one more service.

## Skills demonstrated

Platform engineering · Backstage · service catalog modelling · template and scaffolder engineering ·
Kubernetes and Helm · GitOps with Argo CD · CI/CD pipeline design · OpenTofu infrastructure as code ·
policy-as-code enforcement · security automation · developer experience · RBAC.

---

## Architecture

```mermaid
flowchart TB
    Dev[Developer] --> Portal[Backstage developer portal]
    Portal --> Catalog[(Service catalog<br/>ownership · lifecycle · dependencies)]
    Portal --> Scaffold[Template engine<br/>golden paths]

    Scaffold --> Repo[Repository structure]
    Scaffold --> Docker[Standard Dockerfile]
    Scaffold --> CI[CI pipeline<br/>build · test · scan]
    Scaffold --> Helm[Helm chart]
    Scaffold --> Tofu[OpenTofu modules]
    Scaffold --> Obs[Observability bootstrap<br/>OTel + Grafana dashboard]

    CI --> Scan[Security scanning<br/>Trivy · Semgrep · SBOM]
    Helm --> Argo[Argo CD<br/>GitOps]
    Tofu --> Argo
    Argo --> K8s[(kind cluster)]

    Policy[Policy-as-code] -.enforces.-> Scaffold
    Policy -.enforces.-> CI
    Catalog --> Score[Developer scorecard<br/>coverage · docs · vulnerabilities · SLO]
    K8s --> Score
    Scan --> Score
```

**The scorecard is what makes the platform honest.** A catalog that only lists services is a phone
book; the scorecard reads real signals — scan results, dashboard presence, deployment status — and
shows which services actually meet the standard.

---

## Technology & rationale

| Technology | Why it is here |
|---|---|
| Backstage | The developer portal (ADR-0004): the catalog, read from DevForge's own descriptor files, and services created from the golden-path template through two DevForge scaffolder actions |
| Catalog API (FastAPI) | Registers and discovers services by their Backstage-format catalog-info.yaml, with owners checked against an org model - the lightweight path beside Backstage (ADR-0001) |
| React + Vite | The lightweight portal (DF-20): self-service creation and the catalog, served by the catalog API. React because TenantSphere's console is Angular |
| Node 24 | Backstage's runtime (it takes 22 or 24), with Yarn 4 through corepack; it also builds the React portal |
| Java 21 + Spring Boot 4.1 | The golden-path service template — the thing being generated |
| Helm | Reusable, parameterised deployments |
| kind | Local Kubernetes without EKS or any cloud bill |
| Argo CD | GitOps — the cluster reconciles to git, so "what is deployed" has one answer |
| Gitea | The in-cluster git server Argo CD reads from, MIT |
| OpenTofu | Infrastructure as code, MPL-2.0 — replaces Terraform, no Terraform Cloud |
| Vault + External Secrets | Secrets stay in a secrets manager and reach a namespace through its SecretStore. External Secrets is Apache-2.0; Vault is BSL, and OpenBao, its MPL-2.0 fork, speaks the same API |
| GitHub Actions | CI, free for public repositories |
| Trivy | Container and dependency scanning, free |
| Semgrep | Static analysis (SAST) with its registry's Java rules, free |
| CycloneDX | SBOM generation |
| OpenTelemetry + Grafana | The observability the templates bootstrap automatically |

**Nothing paid, nothing cloud-mandatory.** Substitutions: EKS→kind, Terraform Cloud→OpenTofu CLI,
hosted Argo CD→self-hosted in kind.

---

## Feature matrix

| ID | Feature | Status | Evidence |
|---|---|---|---|
| DF-01 | Service catalog — register and discover services | ✅ done | **generated services registered by their own catalog-info.yaml; unknown owners, bad names and a hostile YAML tag refused; survives a restart. Backstage reads the same files: 3 teams, the golden-path template and the portal, every owner resolved to a team** |
| DF-02 | Spring service template | ✅ done | **generated, built and ran unedited** |
| DF-03 | Repository structure generation | ✅ done | 9 files from one command |
| DF-04 | Standard Dockerfile — multi-stage, non-root | ✅ done | in every generated service |
| DF-05 | CI pipeline with Trivy scanning | ✅ done | `--exit-code 1` on HIGH/CRITICAL |
| DF-06 | Kubernetes manifests — deployment, service, config | ✅ done | **deployed to kind; a config-only change rolled the pods** |
| DF-07 | Helm chart with three probes | ✅ done | `helm lint` clean |
| DF-08 | OpenTofu modules — infrastructure provisioning | ✅ done | **applied to kind: namespace, quota and defaults; the quota refused a fourth pod; destroy removed it all** |
| DF-09 | Environment provisioning — dev/test/prod abstraction | ✅ done | **dev, test and prod side by side on kind from one chart and one module; prod's values refused in dev's workspace** |
| DF-10 | GitOps deployment — Argo CD workflow | ✅ done | **a commit rolled out 0.2.0 in 50s; a hand-made change was undone in 5s; a ClusterRoleBinding by commit was refused** |
| DF-11 | Secret management — Vault / Secrets Manager integration | ✅ done | **a value written to Vault reached the pod and no generated file; a rotation reached the Secret in 50s; prod's store was refused dev's path** |
| DF-12 | Observability bootstrap — OTel enabled automatically | ✅ done | **a generated service's traces in Jaeger, with nothing configured** |
| DF-13 | Grafana dashboard generation — default service dashboard | ✅ done | **generated with the service; Grafana loads it and all 4 panels show its data** |
| DF-14 | Security scanning — SAST, dependency, container | ✅ done | **golden path passes all four scans; one planted problem each fails the image, dependency, secret and code scans** |
| DF-15 | Policy-as-code — enforce organisational rules | ✅ done | **generated chart passes; 5 planted violations fail with reasons; pod runs as uid 10001** |
| DF-16 | Developer scorecard — coverage, docs, vulns, SLO status | ✅ done | **golden path passes; a copy with no owner, no README, a critical CVE and 17% server errors fails all four; coverage honestly not measured** |
| DF-17 | RBAC — platform permissions | ✅ done | **a team deploys to its dev namespace; refused in prod, in another team's namespace, on its quota and on Secrets** |
| DF-18 | Deployment strategies — rolling, blue-green, canary | ✅ done | **on kind: 0 of 3,567 requests failed across a rolling update; blue-green switched and rolled back; a one-in-four canary answered 88 of 400** |
| DF-19 | Golden path — Java service | ✅ done | 1 of 3 paths |
| DF-20 | Developer portal UI — self-service provisioning | ✅ done | **a service created from the React portal: 18 files, registered in the catalog and scored; a duplicate name refused on screen. In Backstage: created from the template's form and in the catalog 106 s later with no refresh; byte-identical to DevForge's own scaffolder, built, and 21 of 21 policy tests passed** |

Legend: ⏳ planned · 🚧 in progress · ✅ done

---

## Build plan

### M1 — Catalog & first golden path (DF-01 … DF-05)

Backstage running locally with a catalog populated from `catalog-info.yaml` descriptors — ownership,
lifecycle, dependencies (a catalog API over those descriptors first, per ADR-0001, then Backstage over the same files, per ADR-0004). The first scaffolder template producing a complete Spring Boot 4.1 service:
repository layout, multi-stage Dockerfile with a non-root user and a pinned base image, and a GitHub
Actions workflow doing build, test and scan. **The generated service is the proof** — it must build and
run without a human editing it first.
*Verify*: scaffold a service from the portal, build the generated repo, run its container.

### M2 — Deployment path (DF-06 … DF-10)

Generated Kubernetes manifests and a parameterised Helm chart. OpenTofu modules for the supporting
infrastructure. An environment abstraction so dev/test/prod differ by values, not by hand-edited
copies. Argo CD in kind reconciling the generated chart from git.
*Verify*: scaffold → commit → Argo syncs → pod running in kind, shown with `kubectl get pods`.

### M3 — Standards enforced automatically (DF-11 … DF-15)

Secret management wired in so no template ever produces a hard-coded credential. OpenTelemetry enabled
in the generated service by default. A Grafana dashboard generated per service. Trivy, dependency
scanning and SBOM in every generated pipeline. Policy-as-code rejecting non-conforming manifests.

### M4 — Visibility & self-service (DF-16 … DF-20)

The developer scorecard, reading real signals rather than declared ones. Platform RBAC. Deployment
strategy variants — rolling, blue-green and canary — as chart options. Two further golden paths (Kafka
worker, plain REST API). The portal wired end to end so a developer provisions without a platform
engineer.

---

## Repository layout

```
devforge/
├── backstage/         the Backstage portal: the catalog, and services created from the golden path (ADR-0004)
├── portal/            the React portal (DF-20)
├── templates/
│   ├── java-service/  golden path 1 — Spring Boot service
│   ├── kafka-worker/  golden path 2
│   └── rest-api/      golden path 3
├── catalog/           the catalog API and the org model (DF-01)
├── policies/          policy-as-code rules
├── scaffolder/        renders a template into a service, for the catalog API and the React portal
├── scorecard/         the developer scorecard
├── infra/
│   ├── helm/  opentofu/  vault/  gitea/  argocd/  kind/
├── docs/
│   ├── adr/  diagrams/
│   └── screenshots/   ui · architecture · infrastructure · security
├── scripts/
└── .github/workflows/
```

## Local setup

**Prerequisites** — Java 21, Docker Desktop, and `kubectl` pointed at a local cluster (kind here). Helm and OpenTofu run
from their images (`alpine/helm:4.3.0`, `ghcr.io/opentofu/opentofu:1.12.6`) rather than being installed. Python 3.12 runs
the scaffolder, the scorecard and the catalog API; Node 20.19+ or 22.12+ builds the portal (DF-20), and Backstage takes Node
22 or 24 with Yarn through corepack.

**The catalog (DF-01).** A virtual environment for the platform's own Python services, then the API
(`.venv/bin/python` outside Windows):

```bash
python -m venv .venv
```

```bash
.venv/Scripts/python -m pip install -r requirements.txt
```

```bash
.venv/Scripts/python -m uvicorn catalog.api:app --port 7007
```

A generated service registers by its own descriptor:

```bash
curl -X POST localhost:7007/entities -H "content-type: application/yaml" --data-binary @generated/payments-api/catalog-info.yaml
```

| Surface | URL |
|---|---|
| Catalog API | http://localhost:7007/docs |
| Portal | http://localhost:7007 |
| Argo CD | no UI - the core install; `kubectl get applications -n argocd` |
| Grafana | http://localhost:3001 |
| Backstage | http://localhost:3000 |
| Backstage backend | http://localhost:7008 |

**Backstage (ADR-0004).** The portal reads DevForge's own files - `catalog/org.yaml`, the golden-path template and every
`generated/*/catalog-info.yaml` - so nothing is copied into it. Yarn comes through corepack (`corepack enable`, or with
`--install-directory <dir>` where the Node folder is not writable), and the install is large: 2,717 packages, 1.08 GiB.

```bash
cd backstage
```

```bash
yarn install
```

```bash
yarn workspace backend start
```

Every catalog call needs a token; locally, a guest one does:

```bash
curl "http://localhost:7008/api/auth/guest/refresh?env=development"
```

```bash
curl -H "Authorization: Bearer <token>" http://localhost:7008/api/catalog/entities
```

Measured locally: the backend ready in 12 s; the catalog held the 3 teams, the golden-path template and the portal
itself, every owner resolving to a team; a request without a token refused with 401.

The whole portal - the catalog and the Create page - comes up on http://localhost:3000, signing in as a guest:

```bash
yarn start
```

Create → Production Java service asks for a name, an owning team picked from the catalog, a description and a port. The
service is written to `generated/<name>` with the platform's policies in `policy/`, a name already taken is refused, and
the catalog lists the new service on its next pass over `generated/*`. Measured locally: a service created from the form
ran its three steps in about a second and was in the catalog 106 s later, with no refresh asked for. Created through the
scaffolder's API with the same values, a service was byte-identical to what DevForge's own scaffolder makes (18 of 18
files), built with Maven, and passed 21 of 21 of its own pipeline's policy tests.

**The portal (DF-20).** Built once, it is served by the catalog API at http://localhost:7007:

```bash
npm --prefix portal install
```

```bash
npm --prefix portal run build
```

Start (or restart) the catalog API after building. A service created from the form is generated under `generated/`,
registered in the catalog and scored, and shows up in the table; a name already taken is refused. For work on the portal
itself, `npm --prefix portal run dev` serves it with hot reload and passes API calls through to 7007.

**Deploying a generated service (DF-06).** Build its image, load it into the kind node, render the chart and apply it:

```bash
python scaffolder/scaffold.py java-service --name payments-api --owner payments-team --out ./generated
docker build -t payments-api:0.1.0 generated/payments-api
docker save payments-api:0.1.0 | docker exec -i fincore-control-plane ctr -n k8s.io images import -
docker run --rm -v "$PWD/generated/payments-api/helm:/chart" alpine/helm:4.3.0 template payments-api /chart > payments-api.yaml
kubectl create namespace devforge-demo
kubectl apply -n devforge-demo -f payments-api.yaml
```

`fincore-control-plane` is this machine's kind node; `docker save | ctr import` is what `kind load` does, for a machine
without the kind CLI. The chart holds a Deployment with three probes, a Service exposing only the application port,
and a ConfigMap whose hash is on the pod template, so a config-only change rolls the pods.

**Platform services, once per cluster (DF-11).** A development Vault - its root token generated at install and kept in
the cluster - and External Secrets, which brings values from it into namespaces:

```bash
kubectl create namespace vault
```

```bash
kubectl create secret generic vault-dev-token -n vault --from-literal=token="$(openssl rand -hex 24)"
```

```bash
kubectl apply -f infra/vault/vault-dev.yaml
```

```bash
kubectl create namespace external-secrets
```

```bash
docker run --rm --entrypoint sh alpine/helm:4.3.0 -c 'helm repo add es https://charts.external-secrets.io >/dev/null && helm template external-secrets es/external-secrets --version 2.10.0 -n external-secrets --set installCRDs=true' | kubectl apply --server-side -n external-secrets -f -
```

**Provisioning its environment (DF-08).** OpenTofu runs on the kind network so it reaches the API server by container
name, which takes a copy of the kubeconfig using that name - kept outside the repository, since it holds the cluster's
admin credentials:

```bash
kubectl config view --minify --raw --context kind-fincore | sed -E 's#server: https://127\.0\.0\.1:[0-9]+#server: https://fincore-control-plane:6443#' > ~/kubeconfig-kind
```

```bash
export VAULT_TOKEN="$(kubectl get secret vault-dev-token -n vault -o jsonpath='{.data.token}' | base64 -d)"
```

```bash
tofu() { docker run --rm -it --network kind -v "$PWD/infra/opentofu:/work" -w /work -v "$HOME/kubeconfig-kind:/kubeconfig:ro" -e KUBE_CONFIG_PATH=/kubeconfig -e VAULT_ADDR=http://fincore-control-plane:30820 -e VAULT_TOKEN ghcr.io/opentofu/opentofu:1.12.6 "$@"; }
```

```bash
tofu init
```

```bash
tofu workspace select -or-create=true payments-api-dev
```

```bash
tofu apply -var-file=examples/payments-api-dev.tfvars
```

That creates the `payments-api-dev` namespace with its quota, container defaults and the owning team's permissions
(DF-17): the team's group may deploy in dev and test, may only look in prod, and cannot touch the quota, RBAC or
Secrets anywhere - a boundary the platform keeps, not the team - and a SecretStore that can read
`secret/payments-api/dev` in Vault and nothing else (DF-11). Apply the chart into it with
`kubectl apply -n payments-api-dev -f payments-api.yaml`; `destroy` with the same var file removes the lot.

**Environments (DF-09).** dev, test and prod are one chart and one module with different values: `helm/values-<env>.yaml`
in the service, `infra/opentofu/examples/<service>-<env>.tfvars` here, and one OpenTofu workspace per service
environment, so each keeps its own state. prod runs three replicas at 250m / 512Mi with a 1Gi limit and traces one request
in ten; dev and test run the chart's defaults under their own names. For test, the same steps with `test` for `dev`:

```bash
tofu workspace select -or-create=true payments-api-test
```

```bash
tofu apply -var-file=examples/payments-api-test.tfvars
```

```bash
docker run --rm -v "$PWD/generated/payments-api/helm:/chart" alpine/helm:4.3.0 template payments-api /chart -f /chart/values-test.yaml > payments-api-test.yaml
```

```bash
kubectl apply -n payments-api-test -f payments-api-test.yaml
```

Applying one environment's variables in another's workspace fails at the plan - the workspace must be named
`<service>-<environment>` - so a slip cannot replace dev's namespace with prod's.

**GitOps (DF-10).** Gitea holds service repositories inside the cluster, and Argo CD - the core install, no UI - deploys
from them. Installed once; the Gitea password, like Vault's token, is generated at install and stays in the cluster:

```bash
kubectl create namespace git
```

```bash
kubectl create secret generic gitea-admin -n git --from-literal=password="$(openssl rand -hex 24)"
```

```bash
kubectl apply -f infra/gitea/gitea.yaml
```

```bash
kubectl create namespace argocd
```

```bash
kubectl apply --server-side -k infra/argocd
```

Push the generated service to Gitea - inside the cluster it is `http://gitea.git.svc:3000/`, and a first push as
`platform` creates the repository - then give the environment its address:

```bash
tofu apply -var-file=examples/payments-api-dev.tfvars -var repo_url=http://gitea.git.svc:3000/platform/payments-api.git
```

From then on the namespace follows `main`: a commit to `helm/` rolls out, a change made with kubectl is undone, and
anything the environment's Argo CD project does not list - any cluster-scoped object, for one - is refused.

## Demo credentials

**Synthetic only.**

```
platform-admin@example.local
developer@example.local
```

## API documentation

The catalog API generates OpenAPI at http://localhost:7007/docs. `POST /entities` registers a service from its
catalog-info.yaml, `GET /entities` discovers services (by `owner`, `type`, `lifecycle` or text in `q`),
`GET /entities/{name}` returns one, and `GET /teams` lists the org model. `POST /services` creates a service
from the golden path, registers it and scores it (DF-20); the React portal in `portal/` is its UI. Backstage serves the
same catalog, from the same files, on port 7008 (ADR-0004).

## Verification approach

**Automated tests are deferred** — see `docs/adr/ADR-0002-testing-deferred.md`. Verification here is
unusually concrete: generate a service, build it, run it and deploy it to kind. Scaffolding from the
portal (DF-20) and deploying through an Argo CD sync (DF-10) are both part of it. A template that produces something that
does not build is a failed feature.

## Golden path proof

```bash
python scaffolder/scaffold.py java-service --name payments-api --owner payments-team --description "Takes card payments." --out ./generated
cd generated/payments-api && mvn package && java -jar target/*.jar
```

Nothing edited in between. That is the whole test — a template whose output needs manual repair is a
snippet, not a golden path.

```
generated payments-api -> generated/payments-api (18 files)
BUILD SUCCESS

GET /                : {"version":"local","owner":"payments-team","environment":"local","service":"payments-api"}
readiness (9090)     : UP
liveness  (9090)     : UP
prometheus lines     : 195
/actuator on :8080   : 404      <- management port split is real, not just documented
traces in Jaeger     : http get /
helm lint            : clean
```

Every generated service gets a non-root container, graceful shutdown, three *distinct* probes and
Trivy scanning at `--exit-code 1` — **not as opt-ins**. A standard nobody has to remember is the only
kind that holds across an estate.

Traces are on from the first run as well (DF-12): OTLP to `localhost:4318` unless `OTLP_TRACES_ENDPOINT` points
elsewhere, every request sampled until an environment turns that down, and metrics left to Prometheus scraping
rather than pushed a second time.

And a Grafana dashboard comes with it (DF-13): `observability/dashboard.json` - requests per second by route, server
errors, p95 latency and heap - with every query filtered by the service's `application` tag, which the generated
configuration adds to every metric along with the request histograms the p95 panel needs. Point Grafana's file
provisioning at that directory, with a Prometheus datasource whose uid is `prometheus`, and it is there.

The platform's rules travel with every service too (DF-15). `policies/*.rego` is copied into the generated `policy/`
directory, and the generated CI renders the chart and runs conftest against it: probes, a memory request and limit,
a pinned image, `runAsNonRoot`, and no `LoadBalancer` or `NodePort` Services. The image runs as uid 10001 and the chart
says so, which is what lets Kubernetes enforce non-root instead of trusting a user name.

Scanning is four checks, and a finding in any of them fails the build (DF-14): Trivy on the image's OS packages and,
separately, on the libraries inside the built jar - split so each finding lands with whoever fixes it - Trivy's secret
scanner on the source tree, and Semgrep's Java rules on the code. A CycloneDX bill of materials is kept with every run.
The golden path had to pass them first: Boot 4.1.1 manages Tomcat 11.0.24, which carries three critical CVEs, so the
template pins 11.0.25; and the image runs `apk upgrade`, because its base lagged behind OpenSSL and libexpat fixes Alpine
had already published.

How a new version goes out is a chart value (DF-18): `strategy=rolling`, the default, replaces pods one surge pod at a
time; `strategy=canary` adds `canary.replicas` pods of `canary.tag` behind the same Service; `strategy=blueGreen` runs a
blue and a green slot and routes to `blueGreen.active`, so switching back is a rollback. Pods pause five seconds before
shutting down, which is what keeps a rolling update from failing the requests still on their way to them, and every pod
reports its version on `GET /`.

Secrets never pass through the repository (DF-11). The chart's `secrets` list names the keys; an ExternalSecret brings
their values from `secret/<service>/<environment>` in Vault, through the namespace's SecretStore, and the pod reads them as
environment variables. A rotated value reaches the Secret within the one-minute refresh interval, and pods pick it up when
they restart.

The scorecard (DF-16) says where a service stands, from signals it cannot talk its way past: a catalog entry with an
owner, a lifecycle and a description; a README with content; HIGH or CRITICAL findings in the built jar; and the share of
the last hour's requests that did not fail, from Prometheus, against the objective in `catalog-info.yaml`. Coverage is
reported as not measured while tests are deferred - never as a pass.

```bash
python scorecard/scorecard.py generated/payments-api --prometheus http://localhost:9091
```

Repository publishing is deliberately not wired up: it needs credentials and the authority to use
them, which is an operator decision, not something a scaffolder should assume.

## Screenshots

`docs/screenshots/` → `ui/ architecture/ infrastructure/ security/`. None exist yet.

## Architecture Decision Records

| ADR | Decision | Status |
|---|---|---|
| [ADR-0001](docs/adr/ADR-0001-catalog-api-and-react-portal.md) | A catalog API and a React portal now; Backstage later | decided 2026-09-14; its Backstage part carried out by ADR-0004 |
| [ADR-0002](docs/adr/ADR-0002-testing-deferred.md) | Automated tests deferred; verification by generating and running | decided 2026-09-09, written 2026-09-13 |
| [ADR-0003](docs/adr/ADR-0003-opentofu-and-kind.md) | OpenTofu over Terraform; kind over EKS | decided 2026-09-14 |
| [ADR-0004](docs/adr/ADR-0004-backstage-portal.md) | Backstage as the portal, reading the files DevForge already has | decided 2026-09-14 |

## Conventions

- **Git** — one feature ID per commit, conventional format, **never `git push`**. DevForge generates
  repository *content*; it never creates or pushes to a remote without an explicit instruction.
- **Comments** — template parameters, policy rules and anything a consuming team must understand to
  use a golden path correctly.
- **Truthfulness** — the scorecard reports measured signals. No service is marked compliant because a
  template claimed it would be.

---
