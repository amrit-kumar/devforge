# ADR-0001: A catalog API and a React portal now; Backstage later

- Status: accepted; its "Backstage later" is carried out by ADR-0004
- Decided: 2026-09-14, with DF-01 - replacing the original plan to start from Backstage

## Context

The plan was Backstage for both the catalog (DF-01) and the portal (DF-20): for a developer platform the portal is the
product, and configuring the portal the industry uses shows more than building a bespoke one. Installing Backstage means a
very large Node/Yarn install, and the portfolio's owner asked for very large tasks to come last, with a frontend built only
where a feature needs one.

## Decision

- **DF-01 is a small catalog API** (`catalog/api.py`: FastAPI over SQLite). It registers and discovers services by the
  descriptor every generated service already carries - Backstage's `catalog-info.yaml` - and checks owners against an org
  model (`catalog/org.yaml`) written as Backstage Group entities.
- **DF-20 is a small React portal** over that API: the one DevForge feature that is a UI in itself. React because
  TenantSphere's console is Angular, and the portfolio shows one of each.
- **Backstage stays the upgrade path.** The descriptors and the org model are already in its formats, so it can read the
  same files later without a migration.

## Consequences

- No plugin ecosystem, no software-templates UI, no TechDocs: the catalog registers and discovers, and nothing more.
- The API validates the fields it needs; Backstage would accept, and use, more of the format.
- Until Backstage is installed, the README's Backstage entries describe the later path, not what runs.
