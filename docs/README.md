---
summary: "The platform index links service repositories, API contracts, infrastructure setup, operational procedures and design records."
---

# Documentation

Documentation for the **duynhlab microservices platform** — 11 Go services + a React storefront + a back-office portal (Keycloak as the identity provider), with GitOps (Flux Operator), observability, databases, secrets, and the RFC/ADR design record.

---

## Learning Path

### Getting Started (New Users)

1. **[Repositories](#repositories)** - Polyrepo index: GitHub links, images, and CI badges
2. **[Platform hub](./platform/README.md)** - Deployed vs planned, doc map, Flux summary
3. **[Setup Guide](./platform/setup.md)** - Complete GitOps deployment guide
   - Quick start (3 commands, 5 minutes)
   - GitOps architecture with Flux Operator
   - Simplified structure (infra/ + apps/, refactored 2026-01-12)
   - Multi-environment support
   - Step-by-step instructions
   - Troubleshooting common issues

4. **[API area hub](./api/README.md)** - How the api docs fit together (routes / payloads / catalog / subsystems)

5. **[Shared API and communication guide](./api/api.md)** - URL model, audiences, common contracts, service index, and gRPC runtime

6. **[GKE internal & private DNS](./platform/gke-internal-dns.md)** - `cluster.local`, Cloud DNS private zones, multi-environment naming (reference — not homelab)

## Repositories

Polyrepo layout: application code lives in separate GitHub repositories; this
repo (`homelab`) is the Infrastructure & GitOps hub. API contracts:
[api/README.md § Service contracts](./api/README.md#service-contracts).

### Infrastructure and shared libraries

| Component | Repository | Description | CI |
|-----------|------------|-------------|-----|
| **Infrastructure** | [duynhlab/homelab](https://github.com/duynhlab/homelab) | GitOps, K8s manifests, docs | [![CI](https://github.com/duynhlab/homelab/actions/workflows/ci.yml/badge.svg)](https://github.com/duynhlab/homelab/actions) |
| **Helm Charts** | [duynhlab/helm-charts](https://github.com/duynhlab/helm-charts) | `duynh` (workloads) and `slo` (request SLOs) charts — OCI `ghcr.io/duynhlab/helm-charts/{duynh,slo}` | [![CI](https://github.com/duynhlab/helm-charts/actions/workflows/e2e.yml/badge.svg)](https://github.com/duynhlab/helm-charts/actions) |
| **Shared Workflows** | [duynhlab/gha-workflows](https://github.com/duynhlab/gha-workflows) | Reusable GitHub Actions | [![CI](https://github.com/duynhlab/gha-workflows/actions/workflows/pr-checks.yml/badge.svg)](https://github.com/duynhlab/gha-workflows/actions) |
| **Platform Images** | [duynhlab/images](https://github.com/duynhlab/images) | Platform-built OCI images (e.g. `clickhouse-ddl`) — `ghcr.io/duynhlab/images/<image>`, signed, pinned by digest | [![CI](https://github.com/duynhlab/images/actions/workflows/release.yml/badge.svg)](https://github.com/duynhlab/images/actions) |
| **Common Lib** | [duynhlab/pkg](https://github.com/duynhlab/pkg) | Shared Go packages — summary + bump ledger in [docs/api/pkg.md](./api/pkg.md) | [![CI](https://github.com/duynhlab/pkg/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/pkg/actions) |

### Microservices and frontend

| Service | Repository | Contract | Image | CI |
|---------|------------|----------|-------|-----|
| Auth (**Archived**) | [auth-service](https://github.com/duynhlab/auth-service) (archived) | [auth.md](./api/auth.md) | — (retired RFC-0024 P5) | — |
| User | [user-service](https://github.com/duynhlab/user-service) | [user.md](./api/user.md) | `ghcr.io/duynhlab/user-service/user-service` | [![CI](https://github.com/duynhlab/user-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/user-service/actions) |
| Product | [product-service](https://github.com/duynhlab/product-service) | [product.md](./api/product.md) | `ghcr.io/duynhlab/product-service/product-service` | [![CI](https://github.com/duynhlab/product-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/product-service/actions) |
| Inventory | [inventory-service](https://github.com/duynhlab/inventory-service) | [inventory.md](./api/inventory.md) | `ghcr.io/duynhlab/inventory-service/inventory-service` | [![CI](https://github.com/duynhlab/inventory-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/inventory-service/actions) |
| Cart | [cart-service](https://github.com/duynhlab/cart-service) | [cart.md](./api/cart.md) | `ghcr.io/duynhlab/cart-service/cart-service` | [![CI](https://github.com/duynhlab/cart-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/cart-service/actions) |
| Order | [order-service](https://github.com/duynhlab/order-service) | [order.md](./api/order.md) | `ghcr.io/duynhlab/order-service/order-service` | [![CI](https://github.com/duynhlab/order-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/order-service/actions) |
| Review | [review-service](https://github.com/duynhlab/review-service) | [review.md](./api/review.md) | `ghcr.io/duynhlab/review-service/review-service` | [![CI](https://github.com/duynhlab/review-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/review-service/actions) |
| Notification | [notification-service](https://github.com/duynhlab/notification-service) | [notification.md](./api/notification.md) | `ghcr.io/duynhlab/notification-service/notification-service` | [![CI](https://github.com/duynhlab/notification-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/notification-service/actions) |
| Shipping | [shipping-service](https://github.com/duynhlab/shipping-service) | [shipping.md](./api/shipping.md) | `ghcr.io/duynhlab/shipping-service/shipping-service` | [![CI](https://github.com/duynhlab/shipping-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/shipping-service/actions) |
| Checkout | [checkout-service](https://github.com/duynhlab/checkout-service) | [checkout.md](./api/checkout.md) | `ghcr.io/duynhlab/checkout-service/checkout-service` | [![CI](https://github.com/duynhlab/checkout-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/checkout-service/actions) |
| Payment | [payment-service](https://github.com/duynhlab/payment-service) | [payments.md](./api/payments.md) | `ghcr.io/duynhlab/payment-service/payment-service` | [![CI](https://github.com/duynhlab/payment-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/payment-service/actions) |
| Frontend | [frontend](https://github.com/duynhlab/frontend) | [frontend/](./frontend/README.md) — platform view; no API contract of its own | `ghcr.io/duynhlab/frontend/frontend` | [![CI](https://github.com/duynhlab/frontend/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/frontend/actions) |
| Commerce analytics | [analytics-service](https://github.com/duynhlab/analytics-service) | [analytics.md](./api/analytics.md) — staff-only ClickHouse read model, fed by PeerDB CDC from product-db ([Commerce CDC](./databases/cdc/README.md)) | `ghcr.io/duynhlab/analytics-service/analytics-service` | [![CI](https://github.com/duynhlab/analytics-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/analytics-service/actions) |
| Backoffice portal | [admin-service](https://github.com/duynhlab/admin-service) | [frontend/admin-portal/](./frontend/admin-portal/README.md) — operator SPA; the reads it calls are in each service's contract | `ghcr.io/duynhlab/admin-service/admin-service` | [![CI](https://github.com/duynhlab/admin-service/actions/workflows/build.yml/badge.svg)](https://github.com/duynhlab/admin-service/actions) |

Clone all repositories: [platform/setup.md](./platform/setup.md).

### Observability

- [Analytics telemetry and audit](./observability/analytics/) — RFC-0030 sampler, metrics, alerts and the Linux runtime qualification; the dashboard is still a candidate.

Cross-signal conformance review: **[Telemetry standards audit (2026-09-16)](./observability/audits/2026-09-16-telemetry-standards.md)** - logs, traces, metrics, profiling and the ClickHouse consumers.

Telemetry learning: [fundamentals](./observability/opentelemetry/fundamentals.md) → [Go implementation guide](./api/telemetry-implementation.md) → [application contract](./api/observability.md) → [Linux Kind verification](./observability/runbooks/telemetry-kind-verification.md).

Dashboard lookup: [current artifact](./observability/grafana/dashboard-reference.md) · [historical panel reference](./observability/grafana/dashboard-reference-legacy.md).

Documentation quality: [Telemetry documentation review](./observability/audits/2026-10-23-telemetry-documentation.md).

Implementation evidence: **[Telemetry implementation audit (2026-10-23)](./observability/audits/2026-10-23-telemetry-implementation.md)** — Go code paths, shared packages, configured releases and pipeline controls.

#### Metrics

1. **[Metrics Guide](./observability/metrics/README.md)** - Complete metrics documentation
   - 4 custom application metrics (RED method)
   - 40 data panels across 6 row groups in the Grafana dashboard
   - Path normalization, auto-discovery (VictoriaMetrics does not support exemplars — RFC-0014 D-14)

2. **[PromQL Guide](./observability/metrics/promql-guide.md)** - Complete guide to PromQL functions
   - `rate()` vs `increase()` functions
   - Counter resets handling
   - Time range vs rate interval
   - Best practices and troubleshooting

3. **[PostgreSQL metrics hub](./observability/metrics/postgresql/README.md)** - CNPG custom queries, workflows, signal guides

4. **[PostgreSQL alert runbooks](./observability/runbooks/postgresql/README.md)** - Per-alert CNPG investigation (41 alert files + a plan-regression guide)

4a. **[PostgreSQL query telemetry](./observability/metrics/postgresql/query-telemetry.md)** - Per-execution events from pg_stat_ch in ClickHouse: percentiles over time, errors, top statements

4b. **[Microservices alert runbooks](./observability/runbooks/microservices/README.md)** - Per-alert RED/Golden investigation (50 files) + cross-signal workflows and threshold tuning

5. **[Variables & Regex](./observability/grafana/variables.md)** - Dashboard variable patterns
   - Filter configurations
   - Multi-select patterns

4. **[Grafana Dashboard Guide](./observability/grafana/dashboard-reference.md)** - Complete dashboard reference for SRE/DevOps
    - All panels with query analysis and troubleshooting
    - PromQL patterns and best practices (Google SRE, Prometheus docs)
    - Before/After comparisons for updated panels (Status Code, Apdex, 4xx/5xx)
    - SRE runbooks and incident response scenarios
    - Grafana Annotations planning (planned feature)

#### Service Level Objectives (SLO)

1. **[SLO Documentation](./observability/slo/README.md)** - Complete SLO system overview
   - Architecture (Helm chart auto-generation)
   - SLI definitions and PromQL queries
   - SLO targets and error budgets

2. **[SLO Getting Started](./observability/slo/getting_started.md)** - Enable SLOs via Helm values
   - `slo.enabled: true` in HelmRelease
   - Per-service target overrides
   - Verification checklist

3. **[SLO Burn-Rate Alerts](./observability/alerting/slo-burn-rate-alerts.md)** - Alert configuration and runbooks
4. **[Error Budget Policy](./observability/slo/error_budget_policy.md)** - Budget management guidelines
5. **[Annotation-Driven Controller](./observability/slo/annotation-driven-slo-controller.md)** - Future approach for large-scale automation

#### Observability (4 Pillars)

1. **[Observability Overview](./observability/README.md)** - Master index, 4-pillar architecture
   - **[OTel fundamentals](./observability/opentelemetry/fundamentals.md)** - what OTel is: API vs SDK, signals, OTLP transport, propagation & baggage + the RFC-0014 old-vs-new migration story (start here if new)
   - **[OpenTelemetry (platform)](./observability/opentelemetry/README.md)** - Collector topology, sampling, operations (app policy → [api/observability.md](./api/observability.md))
   - **[OpenTelemetry Collector](./observability/opentelemetry/collector.md)** - component model, deployment patterns, the deployed pipelines
   - **[Histograms & temporality](./observability/metrics/histograms.md)** - bucket mechanics, explicit vs exponential, delta vs cumulative
    - Metrics, Tracing, Logging, Profiling
    - Component inventory and correlation workflow
    - Deployment and quick start

2. **[Distributed Tracing](./observability/tracing/README.md)** - the VictoriaTraces + ClickHouse fan-out, end to end
3. **[Tracing Architecture](./observability/tracing/architecture.md)** - Trace topology: VictoriaTraces (7d) + ClickHouse (90d)
4. **[Jaeger (archived)](./observability/tracing/jaeger.md)** - Frozen history: the in-memory store, and why the Jaeger *query API* outlived the deployment ([RFC-0027](./proposals/rfc/RFC-0027/README.md))
5. **[Tempo (archived)](./observability/tracing/tempo.md)** - Frozen history: why Tempo ran twice, what its metrics-generator did, and why it was retired ([RFC-0027](./proposals/rfc/RFC-0027/README.md))
6. **[Backend Comparison](./observability/tracing/backends-comparison.md)** - why VictoriaTraces + ClickHouse won, and what retiring Tempo cost
7. **[VictoriaTraces](./observability/tracing/victoriatraces.md)** - the fast trace path (7d), via the VM operator
8. **[Continuous Profiling](./observability/profiling/README.md)** - Pyroscope setup
9. **[ClickHouse OTel OLAP](./observability/clickhouse/README.md)** - Deployed supplementary OLAP; OTel logs/traces SQL + [Grafana chapter](./observability/clickhouse/README.md#grafana) (dashboard suite, Explore, linking) ([RFC-0019](./proposals/rfc/RFC-0019/))
    - [Internals learning path](./observability/clickhouse/internals/README.md) - twelve explanation-first chapters, architecture through scaling, each with a read-only evidence lab
    - [Fundamentals](./observability/clickhouse/fundamentals.md) - OLAP vs LogsQL, MergeTree, deployed 1×3
    - [Schema and queries](./observability/clickhouse/schema-and-queries.md) - ORDER BY, EXPLAIN granules, codecs
    - [Materialized views](./observability/clickhouse/materialized-views.md) - incremental `TO` trace-id table
    - [Parts, merges, and TTL](./observability/clickhouse/parts-merges-and-ttl.md) - insert lifecycle, merge debt, retention, and RustFS cold tier
    - [ClickHouse operations](./observability/clickhouse/operations.md) - symptom-first day-2 guide and alert evidence
    - [Profiling ClickHouse](./observability/clickhouse/profiling.md) - the built-in sampling profiler, `system.trace_log`, and flame graphs by SQL
10. **[Logging](./observability/logging/README.md)** - Hub: OTLP app logs (otelzap tee) + Vector for non-instrumented pods
    - [VictoriaLogs store](./observability/logging/victorialogs.md) - streams model, VLSingle, ingest contracts, retention
    - [Vector pipeline](./observability/logging/vector.md) - DaemonSet, transforms, PG plans/pgaudit, self-monitoring
    - [LogsQL guide](./observability/logging/logsql-guide.md) - streams on this platform, filters, pipes, recipes
11. **[Application logging](./api/logs.md)** - App-side logging contract (JSON fields, levels, middleware)
    - Platform ingest ops: [VictoriaLogs store](./observability/logging/victorialogs.md)

### API Reference

1. **[API area hub](./api/README.md)** - Start here for the learning path and all 12 service contracts

2. **[Shared API and communication guide](./api/api.md)** - URL naming, audiences, auth, errors, pagination, HTTP-vs-gRPC, current call graph, HTTP/2 load balancing, security, and observability

3. **[Microservices catalog](./api/microservices.md)** - Feature ownership, service dependencies, techniques, and known gaps

4. **[Identity and tokens](./api/identity.md)** - Realms, where a token is verified, and the `OIDC_*` env contract every service follows

4. **Service contracts** - [Auth](./api/auth.md), [User](./api/user.md), [Product](./api/product.md), [Inventory](./api/inventory.md), [Cart](./api/cart.md), [Order](./api/order.md), [Review](./api/review.md), [Notification](./api/notification.md), [Shipping](./api/shipping.md), [Checkout](./api/checkout.md), [Payment](./api/payments.md), and [Analytics](./api/analytics.md)

6. **[Temporal workflows](./api/temporal.md)** - all three workflows as built, saga vs 2PC theory, infrastructure, and operations

7. **[RFCs — research then decide](./proposals/rfc/)** — owner approves next `RFC-NNNN` → `research.md` (plain-language + Context7) → `README.md` → optional `docs/<area>/` spin-off
   - [RFC-0033 — Claude-native autonomous engineering organization](./proposals/rfc/RFC-0033/) — human-gated coordination, evidence, recovery, and Documentation Steward design

### Databases

1. **[Database area hub](./databases/README.md)** - Choose a learning,
   platform, operations, or historical-reference path.

2. **[PostgreSQL learning path](./databases/README.md#learn-postgresql)** -
   Internals, replication and HA, pooling, backup/recovery, and extensions.

   Platform follow-on: [CloudNativePG](./databases/cloudnativepg.md),
   [storage and capacity](./databases/storage-and-capacity.md),
   [security and access](./databases/security-and-access.md), and
   [maintenance and upgrades](./databases/runbooks/maintenance-and-upgrades.md).
   See the [dated platform review](./databases/reference/platform-review.md)
   for corrected claims and infrastructure follow-ups.

3. **[PostgreSQL Disaster Recovery](./databases/disaster-recovery.md)** - HA, DR, RPO/RTO, PITR, standby taxonomy, and restore evidence
    - [RPO/RTO Planning](./databases/reliability-targets.md) - per-tier targets vs as-built, mapped to clusters
    - [Restore & Failover Drills](./databases/runbooks/restore-and-failover-drills.md) - drill cadence, roles, and evidence log
    - [Cross-Region / Cross-Zone DR](./databases/cross-region-dr.md) - roadmap to independent failure domains
    - [Emergency Recovery](./databases/runbooks/emergency-recovery.md) - "start here when it's down" runbook
    - [GameDay drill record](./proposals/rfc/RFC-0021/gameday.md) - recorded drills: measured RTO, data-convergence evidence, falsified claims

### Runbooks & Troubleshooting

1. **[Alert lifecycle and runbook engineering](./observability/alerting/alert-lifecycle-and-runbooks.md)** - Signal contracts, validation levels, and safe on-call decisions
2. **[PostgreSQL Backup/Restore](./databases/runbooks/backup-restore.md)** - Backup and restore procedures (CNPG Barman)
3. **[Logging troubleshooting](./observability/logging/vector.md#troubleshooting)** - Missing/blank Kubernetes logs (Vector → VictoriaLogs → Grafana)
4. **[Add a service database](./databases/runbooks/add-service-database.md)** - RFC-0012 triplet flow on product-db
5. **[Rotate a service database password](./databases/runbooks/rotate-cnpg-service-password.md)** - Automatic OpenBAO rotation, forcing it, emergency rotation, migrators
6. **[Rotate the OpenBAO database administrator](./databases/runbooks/rotate-vault-rotator-credential.md)** - Pre-seed, converge, and prove revocation of `vault_rotator`
6. **[Pooler operations](./databases/runbooks/pooler-operations.md)** — day-2 ops for both poolers: PgDog (`pgdog-product`) and the CNPG PgBouncer `Pooler` (`platform-db-pooler-rw`)
7. **[Kind E2E audit](./platform/kind-e2e-audit.md)** — the cluster release gate: Flux delivery vs pins, admission, the real edge, cluster-only telemetry

---

## Quick Reference

### Key Concepts

- **GitOps** - Declarative infrastructure managed via Flux Operator
- **Flux Operator** - Kubernetes-native GitOps reconciliation engine
- **Kustomize** - Simplified structure (direct manifests in infra/ + apps/, refactored 2026-01-12)
- **OCI Registry** - `localhost:5050` (local), stores Kubernetes manifests as artifacts
- **Helm Charts** - `duynh` for every service workload and `slo` for its request SLOs ([duynhlab/helm-charts](https://github.com/duynhlab/helm-charts), OCI `ghcr.io/duynhlab/helm-charts/{duynh,slo}`)
- **HelmRelease CRDs** - Flux manages Helm deployments declaratively
- **40 Data Panels + 6 Row Groups** - Complete monitoring dashboard
- **4 Custom Metrics** - Application-level metrics (RED method)
- **11 Microservices** - Deployed service inventory; contracts are canonical in `docs/api/`
- **Monitoring Stack** - VictoriaMetrics Operator (VMAgent, VMSingle, VMAlert, VMAlertmanager) + prometheus-operator-crds + Grafana Operator + metrics-server
- **SLO System** - Sloth Operator with PrometheusServiceLevel CRDs
- **APM Stack** - VictoriaTraces + ClickHouse (tracing), OTel Collector (fan-out), Pyroscope (profiling), VictoriaLogs + Vector (logging)
- **Secrets Stack** - OpenBAO (HA Raft) + External Secrets Operator for centralized secret management
- **TLS / PKI** - cert-manager with **dual issuers**: Let's Encrypt (DNS-01 via Cloudflare) for the production edge (**planned** — no production cluster yet); self-signed `homelab-ca` signs the local (Kind) edge certificate and is distributed via trust-manager `homelab-ca-bundle`; it also signs the PostgreSQL server and pooler certificates, which every service database hop verifies (ADR-089); other internal TLS on it is **planned** (RFC-0020)
- **Bootstrap-only secrets** - Cloudflare API token (`secret/local/infra/cloudflare/api-token`) is operator-supplied (not in Git, not seeded by `openbao-bootstrap`); re-seed after every fresh cluster

---

## Additional Resources

- **[AGENTS.md](../AGENTS.md)** - AI agent guide for navigating the codebase
- **[duynhlab plugin](https://github.com/duynhlab/skills)** - The owner's working rules, runbooks, and the `git-pr` (branches, commits, PRs) and `git-worktrees` skills; its `platform-mode` router routes each task
- **[Homelab docs](../.agents/skills/homelab-docs/SKILL.md)** - How a page here is written, verified, edited and reviewed: page shapes, style rules, prose pass
- **[Page templates](./_templates/README.md)** - Tutorial, how-to, reference and explanation templates (the ADR-083 reader contracts); copy one for a new page
- **[Homelab proposals](../.agents/skills/homelab-proposals/SKILL.md)** - RFC and ADR lifecycle; research runs in the [proposals-researcher](../.agents/agents/proposals-researcher.md) sub-agent
- **[Homelab troubleshooting](../.agents/skills/homelab-troubleshooting/SKILL.md)** - Route an alert or symptom to its runbook, diagnose read-only first, tidy debug notes
- **[README.md](../README.md)** - Project overview and quick start
