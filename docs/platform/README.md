---
summary: "The delivery index covers GitOps setup, ResourceSets, edge routing, CI/CD and ongoing operations."
---

# Platform delivery

Flux delivers infrastructure and applications to local Kind from OCI artifacts using Kustomize and Helm.

## Set up and verify Kind

| Page | When to read |
|---|---|
| [`setup.md`](setup.md) | First bring-up, Makefile commands, hosts, seed data, full Flux graph, project tree |
| [`kind-e2e-audit.md`](kind-e2e-audit.md) | **The Kind cluster gate** — K0–K6 runbook proving Flux delivered the pinned images, admission, the real edge, and cluster-only telemetry. Twin of the [Compose E2E audit](../../local-stack/docs/e2e-audit.md) |
| [`application-delivery.md`](application-delivery.md) | Add a service, ResourceSet contract, image pins, domain labels |

## Operate the cluster

| Page | When to read |
|---|---|
| [`envoy-gateway.md`](envoy-gateway.md) | The edge: resource model, policy attachment, both provider modes, failure modes |
| [`keycloak.md`](keycloak.md) | The identity provider: deployment, realm import, database, reset procedure, signals |
| [`kyverno.md`](kyverno.md) | Admission policy tiers, Audit→Enforce, PolicyExceptions |
| [`worker-autoscaling.md`](worker-autoscaling.md) | Who owns `replicas`, the backlog signal and how to read it, the alert traps a Kind drill exposed |
| [`mcp-servers.md`](mcp-servers.md) | VictoriaMetrics/Logs/Flux/Grafana MCP servers for AI-assisted ops |

## Plan and release changes

| Page | When to read |
|---|---|
| [Track platform work](work-tracking.md) | Issue intake, priorities, Project views, and evidence before completion |
| [CI/CD](ci-cd/README.md) | Application-repo pipelines: standard, pipeline, branching and release, testing and quality gates, rulesets, workflow templates |
| [Git commits and PRs](https://github.com/duynhlab/skills) | Branch names, commit and squash messages, PR titles and descriptions: the duynhlab plugin's `git-pr` skill |

## Compare historical and external designs

| Page | When to read |
|---|---|
| [`kong-gateway.md`](kong-gateway.md) | **Archived** — the previous gateway's guide, kept for reference |
| [`gke-internal-dns.md`](gke-internal-dns.md) | **Reference only** — GKE + Cloud DNS patterns; not homelab topology |

Workflow templates (not prose docs): [`ci-cd/templates/`](ci-cd/templates/check.yml).

## Delivery facts

| Component | Deployment |
|---|---|
| **Deployed today** | Kind cluster — `kubernetes/clusters/local/` (32 declared Flux Kustomizations; `mcp-local` commented out, so 31 apply) |
| **Applications** | 10 Go microservices + React frontend + back-office portal + Temporal workers (`order-worker`, `checkout-worker`) + `mockpay` |
| **GitOps** | Flux Operator + OCI artifacts + Kustomize — [`setup.md`](setup.md) |
| **App onboarding** | Domain ResourceSets + InputProviders — [`application-delivery.md`](application-delivery.md) |
| **Edge** | Envoy Gateway on the Gateway API — [`envoy-gateway.md`](envoy-gateway.md) |
| **Worker scaling** | KEDA per worker version — [`worker-autoscaling.md`](worker-autoscaling.md) |
| **Release flow** | `dev` → `main` promotion, and a tag that promotes the tested image — [ADR-091](../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md), [ADR-092](../proposals/adr/ADR-092-promote-the-tested-image-on-release/README.md); Kind runs `dev` images. See [CI/CD](ci-cd/README.md) |
| **Planned (not in homelab yet)** | Prod cluster overlay (`kubernetes/clusters/production/` stub) |
| Bootstrap | `make up` creates Kind and the local OCI registry (`localhost:5050`) and installs Flux Operator through OpenTofu |
| Manifests | Direct Kustomize manifests in `infra/` and `apps/` since the 2026-01-12 refactor. Flux manages Helm deployments through HelmRelease CRDs |
| Setup | [Quick start](setup.md) in 3 commands (5 minutes) |
| Ownership | Service repositories own handlers and logic. Homelab owns manifests, pins, routes and the docs index |
| Policy targets | Production TLS and a `uat` promotion stage are **planned** |

## Flux dependency summary

Flux reconciles infrastructure before applications in [dependency order](setup.md#project-architecture).

`make flux-sync` (inside `make sync`) reconciles only a **subset** of Kustomizations
— see [`setup.md`](setup.md) for the caveat. After infra-only changes, reconcile the
specific Kustomization or run `make sync`.

---

## Document map

| Doc | When to read |
|-----|----------------|
| [Track platform work](work-tracking.md) | Issue intake, priorities, Project views, and evidence before completion |
| [`setup.md`](setup.md) | First bring-up, Makefile commands, hosts, seed data, full Flux graph, project tree |
| [`kind-e2e-audit.md`](kind-e2e-audit.md) | **The Kind cluster gate** — K0–K6 runbook proving Flux delivered the pinned images, admission, the real edge, and cluster-only telemetry. Twin of the [Compose E2E audit](../../local-stack/docs/e2e-audit.md) |
| [`application-delivery.md`](application-delivery.md) | Add a service, ResourceSet contract, image pins, domain labels |
| [`envoy-gateway.md`](envoy-gateway.md) | The edge: resource model, policy attachment, both provider modes, failure modes |
| [`worker-autoscaling.md`](worker-autoscaling.md) | Who owns `replicas`, the backlog signal and how to read it, the alert traps a Kind drill exposed |
| [`kong-gateway.md`](kong-gateway.md) | **Archived** — the previous gateway's guide, kept for reference |
| [`keycloak.md`](keycloak.md) | The identity provider: deployment, realm import, database, reset procedure, signals |
| [CI/CD](ci-cd/README.md) | Application-repo pipelines: standard, pipeline, branching and release, testing and quality gates, rulesets, workflow templates |
| [Git commits and PRs](https://github.com/duynhlab/skills) | Branch names, commit and squash messages, PR titles and descriptions: the duynhlab plugin's `git-pr` skill |
| [`kyverno.md`](kyverno.md) | Admission policy tiers, Audit→Enforce, PolicyExceptions |
| [`mcp-servers.md`](mcp-servers.md) | VictoriaMetrics/Logs/Flux/Grafana MCP servers for AI-assisted ops |
| [`gke-internal-dns.md`](gke-internal-dns.md) | **Reference only** — GKE + Cloud DNS patterns; not homelab topology |

Workflow templates (not prose docs): [`ci-cd/templates/`](ci-cd/templates/check.yml).

---

## References

- [`kubernetes/clusters/local/`](../../kubernetes/clusters/local/) — Flux Kustomization CRs
- [`kubernetes/infra/`](../../kubernetes/infra/) — controllers + configs
- [`kubernetes/apps/`](../../kubernetes/apps/) — ResourceSets and InputProviders
- [`terraform/README.md`](../../terraform/README.md) — Flux Operator bootstrap
