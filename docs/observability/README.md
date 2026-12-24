---
summary: "The observability index connects service and infrastructure telemetry to dashboards, alerts and investigation procedures."
---

# Observability

The observability stack connects metrics, logs, traces and profiles from 10 Go services, 2 workers and 5 PostgreSQL clusters on Kubernetes under Flux.

## Choose a reading path

| Task | Start here |
|---|---|
| Handle a firing alert | [Runbooks](runbooks/README.md) for diagnosis and [alert catalog](alerting/alert-catalog.md) for thresholds and gaps |
| Check how an alert reaches on-call | [Alerting](alerting/README.md) for threshold and SLO burn-rate rules |
| Set service targets and error budgets | [SLOs](slo/README.md) for Sloth and PrometheusServiceLevel CRDs |
| Find dashboards, variables and data sources | [Grafana](grafana/README.md) and the [dashboard reference](grafana/dashboard-reference.md) |
| Query logs and traces beyond seven days | [ClickHouse](clickhouse/README.md) for 90-day SQL and trace ID joins ([RFC-0019](../proposals/rfc/RFC-0019/), [ADR-023](../proposals/adr/ADR-023-clickhouse-observability-olap/)) |
| Investigate commerce analytics | [Analytics telemetry](analytics/README.md) for RFC-0030 sampler gauges, DB histogram, client spans, alerts and Linux qualification. The dashboard remains a candidate |

## The Four Pillars

| Pillar | Tool | Question It Answers | Platform docs | App contract |
|--------|------|---------------------|---------------|--------------|
| **Metrics** | VMSingle + VMAgent | "Is something wrong?" | [metrics/](metrics/README.md) | [api/metrics.md](../api/metrics.md) |
| **Traces** | **Two sinks** via OTel Collector: VictoriaTraces (7d, fast path) + ClickHouse `otel_traces` (90d SQL). Tempo and Jaeger retired — [RFC-0027](../proposals/rfc/RFC-0027/README.md) | "Where is it slow?" | [tracing/](tracing/README.md) | [api/tracing.md](../api/tracing.md) |
| **Logs** | VictoriaLogs 7d (OTLP tee; Vector for infra) **+ ClickHouse `otel_logs` 90d** | "Why is it broken?" | [logging/](logging/README.md) | [api/logs.md](../api/logs.md) |
| **Profiles** | Pyroscope | "Which code line is the bottleneck?" | [profiling/](profiling/README.md) | [api/profiling.md](../api/profiling.md) |

## Architecture

| Task | Start here |
|---|---|
| Learn OTLP, propagation and the RFC-0014 migration | [Fundamentals](opentelemetry/fundamentals.md) and [OpenTelemetry](opentelemetry/README.md) |
| Trace ingest, fan-out and retention | [Signal paths](../architecture/observability/README.md#signal-flow-and-retention), [fan-out diagram](../architecture/observability/README.md#collector-fan-out-and-direct-paths) and [Collector pipelines](opentelemetry/collector.md) |
| Follow one request through web, logic and core | [Service architecture and APM](../api/observability.md#3-layer-service-architecture--apm-integration) |
| Instrument and test a Go service | [Implementation guide](../api/telemetry-implementation.md) and [application contract](../api/observability.md) |
| Compare Compose and Kind | [Local stack parity matrix](../../local-stack/docs/observability.md) for vmagent, vmalert, ClickHouse engine health, Temporal scrape and file-provisioned dashboard twins |

## Verify telemetry

| Task | Evidence |
|---|---|
| Verify Linux delivery | [Kind telemetry checklist](runbooks/telemetry-kind-verification.md) and [K0–K6 gate](../platform/kind-e2e-audit.md) |
| Review cross-signal conformance | [2026-09-16 standards audit](audits/2026-09-16-telemetry-standards.md) including ClickHouse consumers |
| Check Go paths, reproductions, pins and pipeline gaps | [2026-10-23 implementation audit](audits/2026-10-23-telemetry-implementation.md) |
| Find documentation gaps | [2026-10-23 documentation review](audits/2026-10-23-telemetry-documentation.md) |

## Component Inventory

The monitoring stack also uses `prometheus-operator-crds`, Grafana Operator and metrics-server.

The VictoriaMetrics-owned components move as one reviewed release set. Core
metrics and logs use the defaults embedded in the pinned operator; the pre-GA
trace pilot remains explicit so a future operator bump cannot move it silently.

| Layer | Version | Pin source |
|-------|---------|------------|
| VM Operator | chart `0.68.1`, app `v0.75.0` | Flux `OCIRepository` |
| VictoriaMetrics (`VMSingle`, `VMAgent`, `VMAlert`) | cluster `v1.152.0`, local-stack `v1.154.0` | operator defaults on the cluster; the three compose images are pinned explicitly and still run **ahead** — see the skew note below |
| VictoriaLogs (`VLSingle`) | cluster `v1.52.0`, local-stack `v1.53.0` | operator default on the cluster; the compose image is pinned explicitly and runs ahead |
| VictoriaTraces (`VTSingle`) | `v0.11.1` | explicit CR and local-stack image |
| Grafana VM / VL datasources | `v0.26.1` / `v0.32.0` | Grafana CR and datasource CRs |
| VM / VL MCP charts | `0.3.0` / `0.1.0` | Flux `OCIRepository` |

**The local-stack VM images run ahead of the cluster on purpose.** The compose
pins take upstream bugfixes as soon as they are gated here (v1.150.0 carries a
vmagent persistent-queue corruption fix); the cluster follows whenever the VM
operator's defaults move. The operator bump to v0.75.0 (2026-10-16) moved the
cluster to VictoriaMetrics v1.152.0, two minors behind local-stack's v1.154.0,
and left VictoriaLogs at v1.52.0 while local-stack runs v1.53.0. The trace pilot
stays in lockstep instead: `VTSingle` is pinned by an explicit CR, so `v0.11.1`
is the version in both places whatever the operator's own default (also
v0.11.1 as of v0.75.0).

The standalone `victoria-metrics-operator-crds` chart targets the same
operator version as the operator chart, but is not installed here: the operator chart already
renders and upgrades its matching CRDs. Two Helm owners for the same
cluster-scoped CRDs would make upgrades ambiguous.

| Component | Namespace | Service | Port | Purpose |
|-----------|-----------|---------|------|---------|
| VMSingle | monitoring | `vmsingle-victoria-metrics` | 8428 | Metrics storage + Prometheus-compatible API |
| VMAgent | monitoring | `vmagent-victoria-metrics` | 8429 | OTLP metrics ingest (app push) + infra scraping (replaces Prometheus scraper) |
| VMAlert | monitoring | `vmalert-victoria-metrics` | 8080 | Rule evaluation (alerting + recording rules) |
| VMAlertmanager | monitoring | `vmalertmanager-victoria-metrics` | 9093 | Alert routing and notification |
| Grafana | monitoring | `grafana-service` | 3000 | Dashboards and visualization |
| VictoriaTraces | monitoring | `vtsingle-victoria-traces` | 10428 | Trace store, 7d — OTLP HTTP ingest + the **Jaeger query API** Grafana reads |
| OTel Collector | monitoring | `otel-collector-opentelemetry-collector` | 4317/4318 | OTLP ingress (gRPC + HTTP) — metrics (→ vmagent), logs (app tee → VictoriaLogs + ClickHouse), trace fan-out (VictoriaTraces + ClickHouse, incl. the edge's gRPC spans) — see [collector.md](opentelemetry/collector.md) |
| VictoriaLogs | monitoring | `vlsingle-victoria-logs` | 9428 | Log storage and query (LogsQL, 7d ops tier — ClickHouse `otel_logs` is the 90d second store) |
| Vector | kube-system | DaemonSet | -- | Log shipping for **non-instrumented** pods (DBs, PG plans, frontend) **+ the edge's runtime lines** ([ADR-061](../proposals/adr/ADR-061-edge-log-routing/)); app logs go OTLP, and the edge's access log is **ClickHouse-only** |
| Pyroscope | monitoring | `pyroscope` | 4040 | Continuous profiling |
| Sloth | monitoring | operator | -- | SLO-to-PrometheusRule generator |

## Correlation: Connecting the Pillars

The investigation flow from alert to root cause:

```mermaid
sequenceDiagram
    participant A as Alert fires
    participant M as Metrics (Grafana)
    participant T as Traces (VictoriaTraces / ClickHouse)
    participant L as Logs (VictoriaLogs)
    participant P as Profiles (Pyroscope)

    A->>M: 1. Check dashboard -- which service, which signal?
    M->>T: 2. Pivot by service + time window to traces
    T->>T: 3. Find slow span -- which operation?
    T->>L: 4. Copy trace_id -- search logs
    L->>L: 5. Read error context
    L->>P: 6. Check flamegraph -- which function?
    P->>P: 7. Identify hot code path
```

**Key correlation mechanisms:**

- **Metrics → Traces**: exemplars are **not available** (VictoriaMetrics won't-fix, RFC-0014 D-14) — pivot from a metric to traces by service + time window, or via the `trace_id` field now carried on logs (below)
- **Traces → Logs**: `trace_id` injected into every structured log line by `httpmw.Logging`
- **Logs → Traces**: **not wired** — the VictoriaLogs datasource carries no derived field, so copy the `trace_id` from the log line and search the trace store ([details](logging/victorialogs.md#grafana-datasource--trace-correlation))
- **Traces → Profiles**: Pyroscope labels match service name for time-correlated flamegraphs

## Deployment

| Task | Start here |
|---|---|
| Bring up Kind, publish OCI artifacts or check reconciliation | [Setup commands](../platform/setup.md#command-reference) for `make up`, `make flux-push`, `make flux-sync` and `make flux-status` |
| Check Flux dependencies and ClickHouse health checks | [Delivery order and gates](../architecture/observability/README.md#delivery-order) |

## Quick Start: Accessing the Stack

```bash
# Grafana (dashboards, alerts, explore)
kubectl port-forward svc/grafana-service -n monitoring 3000:3000

# VMSingle (metrics API, VMUI)
kubectl port-forward svc/vmsingle-victoria-metrics -n monitoring 8428:8428

# VictoriaTraces (trace store; Jaeger query API under /select/jaeger)
kubectl port-forward svc/vtsingle-victoria-traces -n monitoring 10428:10428

# Pyroscope (flamegraphs)
kubectl port-forward svc/pyroscope -n monitoring 4040:4040
```

## Index counts and scope

| Inventory | Recorded scope |
|---|---|
| [Microservices dashboard](grafana/dashboard-reference-legacy.md) | The root index counted 4 custom RED metrics and 40 data panels in 6 row groups. The observability index estimated 41 panels in 8 rows. Use the [pinned artifact](grafana/dashboard-reference.md) for the verified layout |
| [Grafana](grafana/README.md) | 25 dashboard CRs and 19 dashboards as code |
| [PostgreSQL](runbooks/postgresql/README.md) | 41 alert files plus a plan-regression guide |
| [Microservices](runbooks/microservices/README.md) | 50 alert files plus cross-signal workflows and threshold tuning |
| [Infrastructure runbooks](runbooks/README.md) | Envoy Gateway 13, GitOps 9, KEDA 4, Keycloak 5 (no README), Kubernetes 29, Kyverno 4 |
| [Platform runbooks](runbooks/README.md) | Stack self-monitoring 4, Temporal 9, Valkey 7, VictoriaMetrics 31 |
