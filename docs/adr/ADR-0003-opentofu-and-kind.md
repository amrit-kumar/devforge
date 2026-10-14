# ADR-0003: OpenTofu over Terraform; kind over EKS

- Status: accepted
- Decided: 2026-09-14, with DF-08

## Context

DevForge provisions what a generated service runs in - for now an environment's namespace, resource quota and container
defaults - and deploys the service into it. Every project in this portfolio runs on one PC with no cloud account, and the
configuration should still be the kind a team would apply to a real cluster.

## Decision

**OpenTofu rather than Terraform.** OpenTofu is the open-source fork of Terraform, started after Terraform moved to the
Business Source License in 2023. The language, the `hashicorp/kubernetes` provider and the module layout are the same, so
the configuration reads as Terraform to anyone who knows Terraform. It runs from a pinned image
(`ghcr.io/opentofu/opentofu:1.12.6`) rather than being installed.

**kind rather than EKS.** The cluster is the kind cluster already on this machine. The configuration takes its kubeconfig
from the environment (`KUBE_CONFIG_PATH`) and nothing in the modules is kind-specific, so pointing them at EKS is a change
of kubeconfig. Creating an EKS cluster itself - VPC, node groups, IAM - is not built: it needs an AWS account, which the
portfolio does not assume.

## Consequences

- No cloud bill and no cloud credentials; an `apply` can be followed by a `destroy` a minute later.
- State is local and gitignored. A team would keep it in a remote backend with locking; that is a backend block, left out
  until more than one person applies.
- What kind cannot show - cloud load balancers, IAM, managed node pools, zones - nothing here claims.
