<div align="center">

<a name="readme-top"></a>

<h1>duynhlab - homelab</h1>

<p><em>Infrastructure, GitOps, and observability for the duynhlab microservices platform.</em></p>

<p>
  <a href="kubernetes/">Kubernetes</a>
  &middot;
  <a href="terraform/">OpenTofu</a>
</p>

<p>
  <a href="https://kind.sigs.k8s.io/"><img src="https://img.shields.io/badge/Kind-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white" alt="Kind"></a>&nbsp;
  <a href="https://fluxcd.io/"><img src="https://img.shields.io/badge/GitOps-Flux-5468ff?style=for-the-badge&logo=flux&logoColor=white" alt="Flux"></a>&nbsp;
  <a href="https://opentofu.org/"><img src="https://img.shields.io/badge/OpenTofu-7B42BC?style=for-the-badge&logo=opentofu&logoColor=white" alt="OpenTofu"></a>&nbsp;
</p>

<p>
  <a href="https://helm.sh/"><img src="https://img.shields.io/badge/Helm-0F1689?style=for-the-badge&logo=helm&logoColor=white" alt="Helm"></a>&nbsp;
  <a href="https://gateway.envoyproxy.io/"><img src="https://img.shields.io/badge/Envoy-Gateway-AC6199?style=for-the-badge&logo=envoyproxy&logoColor=white" alt="Envoy Gateway"></a>&nbsp;
  <a href="https://www.postgresql.org/"><img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL"></a>&nbsp;
  <a href="https://grafana.com/"><img src="https://img.shields.io/badge/Grafana-F46800?style=for-the-badge&logo=grafana&logoColor=white" alt="Grafana"></a>&nbsp;
  <a href="https://www.keycloak.org/"><img src="https://img.shields.io/badge/Keycloak-4D4D4D?style=for-the-badge&logo=keycloak&logoColor=white" alt="Keycloak"></a>&nbsp;
  <a href="https://go.dev/"><img src="https://img.shields.io/badge/Go-00ADD8?style=for-the-badge&logo=go&logoColor=white" alt="Go"></a>&nbsp;
</p>

</div>

---

## Overview

Platform delivery hub: Kubernetes manifests (Flux + Kustomize + OCI), observability
stack, database and secrets infra, and Kyverno policies. Deploys **10 Go
microservices** across five domains (identity, catalog, checkout, fulfillment,
comms), **two Temporal workers**, a React storefront, and a back-office portal
on **Kind** — with **Keycloak** for identity and **Envoy Gateway** as the only
edge. Application source lives in separate repositories.

---

## Topology

How a request travels once the platform is up, and what each hop talks to. The
primary flow (requests) moves in the diagram.

<p align="center">
  <a href="docs/img/topology.svg"><img src="docs/img/topology.svg" alt="Request-path topology: browser, Envoy Gateway, applications, workflows, data, secrets and observability inside the Kind cluster" width="100%"></a>
</p>

<p align="center"><sub>From the <a href="https://knowledge-base.duyne.workers.dev/docs/platform/diagrams/">platform diagrams</a> page, where the Draw.io source lives</sub></p>

---

## Repository layout

| Path | Role |
|------|------|
| `kubernetes/clusters/` | Flux bootstrap + per-cluster `Kustomization` dependency chain |
| `kubernetes/infra/` | Controllers and configs — monitoring, databases, secrets, Envoy Gateway, Kyverno |
| `kubernetes/apps/` | Domain ResourceSets and per-service InputProviders |
| `terraform/` | OpenTofu bootstrap of Flux Operator + `FluxInstance` |
| `local-stack/` | Docker Compose e2e stack (no cluster required) |
| `scripts/` | Kind, Flux, and validation helpers (Makefile targets) |
| `docs/` | Signpost to the documentation site, and the topology image above |

---

## Documentation

The guides, alert runbooks, API contracts and design records are on the
**[docs site](https://knowledge-base.duyne.workers.dev/docs/)**.
[`docs/README.md`](docs/README.md) says where each kind of page is.

| Start with | |
|------------|---|
| [Setup](https://knowledge-base.duyne.workers.dev/docs/platform/setup/) | Bring the platform up on Kind |
| [Flux waves](https://knowledge-base.duyne.workers.dev/docs/platform/flux-waves/) | The order Flux applies the platform in |
| [Runbooks](https://knowledge-base.duyne.workers.dev/docs/runbooks/) | One page per alert name |
| [Services](https://knowledge-base.duyne.workers.dev/docs/services/) | API contracts and how services talk |
| [Decisions](https://knowledge-base.duyne.workers.dev/docs/decisions/) | ADRs and RFCs |

---

## GitOps delivery

Manifests are built with Kustomize, published as OCI artifacts, and reconciled by
the Flux Operator. Infra must reconcile before apps (`dependsOn` in
`kubernetes/clusters/local/`).

```mermaid
flowchart LR
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;

    Git["Git (homelab)"] --> Push["make flux-push<br/>OCI registry"]
    subgraph Cluster ["Kind cluster · homelab"]
        Flux["Flux Operator"]:::platform
        Infra["kubernetes/infra"]:::platform
        Apps["kubernetes/apps"]:::service
    end
    style Cluster fill:#f1f5f9,stroke:#64748b,stroke-width:2px,color:#1e293b
    Push --> Flux
    Flux --> Infra
    Infra --> Apps
```

---

## Quick start

```bash
make prereqs                  # check kind, kubectl, flux, helm, docker, tofu
make hosts                    # *.duynh.me → 127.0.0.1 (sudo scripts/setup-hosts.sh)
make up                       # Kind + OCI push + Flux bootstrap
make flux-status              # watch reconciliation (~5–10 min first time)
```

Other targets: `make validate`, `make sync`, `make down`, `make help`.

---

## Local access

Kind maps host `80`/`443` to the Envoy Gateway NodePorts (`30080`/`30443`).
TLS is a wildcard `*.duynh.me` cert — self-signed `homelab-ca` on local Kind
(browser warning); Let's Encrypt on prod.

| URL | Purpose |
|-----|---------|
| https://local.duynh.me | Storefront SPA |
| https://backoffice.duynh.me | Back-office portal |
| https://gateway.duynh.me | API gateway |
| https://id.duynh.me | Keycloak (OIDC) |
| https://grafana.duynh.me | Grafana dashboards |
| https://vmui.duynh.me | VictoriaMetrics VMUI (metrics) |
| https://vmalert.duynh.me | VMAlert (alerting + recording rules) |
| https://karma.duynh.me | Karma (Alertmanager dashboard) |
| https://logs.duynh.me | VictoriaLogs (LogsQL) |
| https://victoriatraces.duynh.me | VictoriaTraces (traces) |
| https://pyroscope.duynh.me | Pyroscope (profiling) |
| https://slo.duynh.me | Sloth UI (SLOs) |
| https://temporal.duynh.me | Temporal UI |
| https://ui.duynh.me | Flux Operator UI |
| https://source.duynh.me | RustFS (S3 object store) |
| https://openbao.duynh.me | OpenBAO UI |
| https://kyverno.duynh.me | Policy Reporter UI (Kyverno) |

Demo login: `alice` / `password123` (by username).

---

## Local stack

Without Kubernetes, validate the exact source candidate before creating a
release tag:

```bash
cd local-stack && docker compose up -d --build
```

SPA at http://localhost:3001, gateway at http://localhost:8080.

---

**Built with ❤️.**
