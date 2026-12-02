# ADR-0004: Backstage as DevForge's portal, reading the files DevForge already has

- Status: accepted
- Decided: 2026-09-14, carrying out the "Backstage later" in ADR-0001

## Context

For a developer platform the portal is the product, and the plan named Backstage for it. ADR-0001 put that off because
the install is very large, and built DF-01 as a small catalog API and DF-20 as a small React portal - keeping every
descriptor in Backstage's formats, so that Backstage could read them later. The very large tasks have now come round.

## Decision

- **A Backstage app in `backstage/`**, created with `@backstage/create-app` 0.9.1 on Node 24, with Yarn 4.13 through
  corepack.
- **It reads DevForge's files where they live**: `catalog/org.yaml` for the teams, `templates/java-service/template.yaml`
  for the golden path, its own `catalog-info.yaml`, and `generated/*/catalog-info.yaml` for every generated service. No
  copies to drift. The generated example data went, and so did the GitHub integration: DevForge runs local-first.
- **Settings for a laptop, on purpose**: guest sign-in, SQLite in memory, the allow-all permission policy, and the
  backend on port 7008, so it runs beside the catalog API on 7007.
- **Two DevForge scaffolder actions** (`backstage/packages/backend/src/modules/devforgeActions.ts`), so that a service made
  in Backstage is the one DevForge's own scaffolder makes, byte for byte. `devforge:fetch:policies` copies the platform's
  policies in, because Backstage's `fetch:plain` refuses a template-relative path outside the template's folder;
  `devforge:publish:local` writes the service to `generated/<name>`, which the catalog reads, and refuses a name already
  taken. Publishing to a real repository stays an operator's decision.
- **The catalog API and the React portal stay.** They are the lightweight path, and nothing in them changes.

## Consequences

- 2,717 packages and 1.08 GiB of dependencies; the first install took 8 minutes 44 seconds here. One of them,
  `@scarf/scarf`, runs an install script that reports install analytics unless told not to. It ran during that first
  install, before anyone noticed; the root package.json now sets `scarfSettings.enabled` to false, which the script
  checks before reporting.
- Guest sign-in and allow-all permissions suit one person's machine, not a shared deployment, which would need a real
  identity provider and a permission policy. The production config lists no catalog locations until an image is built.
- The Kubernetes plugin came with the template and has no cluster configured, so it warns at startup; TechDocs has no
  documents to index yet.
- DevForge's actions are code in the Backstage backend, type-checked with the rest of it, and a template using them runs
  only in this Backstage.
- Two catalogs now describe the same services. The files are the source of truth for both, so they agree for as long as
  nothing writes to either catalog directly.
