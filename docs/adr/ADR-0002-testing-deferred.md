# ADR-0002: Automated tests deferred; verification by generating and running

- Status: accepted
- Decided: 2026-09-09, for the whole portfolio
- Written: 2026-09-13, after the fact

## Context

The portfolio specification asks for automated tests. The priority for now is working features, each shown running. For
a developer platform the product is what it generates, so the meaningful check is whether a generated service builds,
runs and deploys - not whether the generator's functions return the right strings.

## Decision

No unit, integration or end-to-end tests for now. A template or pipeline feature is verified by using it: generate a
service, build it, run it, lint or scan what was produced, and deploy it where the feature reaches that far. A template
whose output does not build is a failed feature.

## Consequences

Regressions in templates are not caught automatically; each template change means generating and building again by
hand. Generating a service and building it is also what an automated check would do, so the commands used for
verification now are the starting point when this is revisited.
