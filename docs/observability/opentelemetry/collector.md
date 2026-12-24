---
summary: "The Collector accepts application telemetry at one OTLP endpoint and routes signals through processing pipelines."
---

# OpenTelemetry Collector

> The **otel-collector** is the single door all application telemetry walks
> through: one OTLP endpoint in, governed processing in the middle, fan-out to
> four storage backends on the way out. This doc explains how a Collector works —
> components, pipelines, deployment patterns — and then walks the **configured local-cluster pipelines**.

| | |
|---|---|
| **Manifest** | `kubernetes/infra/controllers/tracing/otel-collector/otel-collector.yaml` (HelmRelease, ns `monitoring`) |
| **Distribution** | `otel/opentelemetry-collector-contrib:0.165.0` |
| **Mode** | Gateway — `deployment`, 1 replica (SPOF — single replica accepted for the homelab) |
| **Receivers** | OTLP only — gRPC `:4317`, HTTP `:4318`; Vector-only HTTP `:4319` |
| **Pipelines** | `traces`, `logs`, `logs/clickhouse`, `logs/vector`, `metrics`, `metrics/spanmetrics` — see [table below](#the-deployed-pipelines) |
| **Self-telemetry** | `:8888` (scraped) · health `:13133` · zpages `:55679` |
| **Resources** | requests 50m/256Mi · memory limit **1Gi**, no CPU limit; limiter soft 600MiB / hard 800MiB |

---

## How the Collector processes telemetry

The Collector is a standalone service that does three jobs, in order:
**receive** telemetry (natively OTLP; other formats translatable), **process**
it (batch, guard memory, normalize, filter, enrich), and **export** it to one
or more backends. It is optional in OTel's design — an SDK can export straight
to a backend — but at platform scale it earns its place fast:

- **Decoupling** — every service points at one endpoint; backends can be added
  or swapped (Loki → VictoriaLogs, the ClickHouse OLAP path) with zero app
  changes.
- **Offload** — the gateway supplies backend-specific queues/retries in addition to SDK
  batching and export in each application process.
- **Governance** — one place to normalize temporality, guard against memory
  blowups, and remove selected sensitive attributes before data leaves the
  cluster.

> **Service authors:** you never talk to the Collector directly — `pkg/obsx`
> points at it via `OTEL_COLLECTOR_ENDPOINT`. This doc is the platform view;
> the app contract is [`docs/api/observability.md`](../../api/observability.md).

## Component model

A Collector config has five component types; **pipelines** wire the first
three together per signal:

| Component | Role | Deployed here |
|-----------|------|---------------|
| **Receiver** | How data gets in — push (listen on a port) or pull (scrape a target) | `otlp` (gRPC `:4317`, HTTP `:4318`); `otlp/vector` (HTTP `:4319`) |
| **Processor** | Transformations between receive and export; run **in the order listed** | Limiter, privacy transforms, filtering/enrichment, `delta_to_cumulative`, batching |
| **Exporter** | How data leaves — per backend, with its own retry/queue | **6 defined, 5 wired** (only `debug` is unwired — see below) |
| **Extension** | Cross-cutting services outside the data path | `health_check` `:13133`, `zpages` `:55679` |
| **Connector** | Joins the *exporter* end of one pipeline to the *receiver* end of another (e.g. deriving span metrics from traces) | `span_metrics`: traces → derived metrics |

This diagram answers where each configured input goes; the table below owns
processor order. All nodes are inside the local cluster.

```mermaid
flowchart LR
    subgraph Cluster["Kind cluster"]
        APPS["Services + workers"]
        EDGE["Envoy Gateway"]
        VECTOR["Vector"]
        subgraph COL["Collector gateway ×1"]
            OTLP["OTLP :4317 / :4318"]
            VR["Vector OTLP :4319"]
            T["traces pipeline"]
            L["logs: excludes edge"]
            LC["logs/clickhouse + logs/vector"]
            M["metrics: delta_to_cumulative"]
            SM["span_metrics → metrics/spanmetrics"]
            OTLP --> T & L & M
            OTLP -->|"all OTLP logs"| LC
            VR -->|"Vector logs"| LC
            T --> SM
        end
        VMA["vmagent"]
        VM[("VictoriaMetrics")]
        VL[("VictoriaLogs")]
        VT[("VictoriaTraces")]
        CH[("ClickHouse")]
        APPS -->|"HTTP :4318"| OTLP
        EDGE -->|"gRPC :4317"| OTLP
        VECTOR --> VR
        VECTOR -->|"direct logs"| VL
        T --> VT & CH
        L --> VL
        LC --> CH
        M --> VMA --> VM
        SM -->|"remote write"| VM
    end
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef collector fill:#e0f2fe,color:#0c4a6e,stroke:#1971c2;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    class APPS service;
    class EDGE edge;
    class VECTOR,OTLP,VR,T,L,LC,M,SM,VMA collector;
    class VM,VL,VT,CH data;
```

Legend: cyan = application; blue = edge; pale blue = collection/processing;
green cylinders = stores. Profiles bypass this Collector for Pyroscope.


## Deployment patterns — and which one this platform runs

| Pattern | Shape | Buys you | Costs you |
|---------|-------|----------|-----------|
| **Agent** | One Collector per node (DaemonSet) or per pod (sidecar) | Host metadata enrichment, host metrics, early sampling close to the source | A collector's worth of CPU/memory on every node; config sprawl |
| **Gateway** | Central Deployment/fleet behind one Service | One choke point for governance and egress; cheap | Single point of failure until replicated; no host-local metadata |
| **Hybrid** | Agents forward to a gateway fleet | Both of the above | Both operational surfaces |

This platform runs a **single gateway** (`mode: deployment`, 1 replica) —
right-sized for a Kind lab: applications already attach their own Kubernetes
identity via the Downward API (`K8S_NAMESPACE_NAME`, `K8S_POD_NAME`), which
removes the main reason to run node agents. The costs are accepted and
documented: the collector is a SPOF for *telemetry* (not for serving traffic —
`obsx` setup failure is non-fatal by contract), and a restart drops whatever
sat in in-memory queues. Scaling needs a component-by-component review:
`delta_to_cumulative` needs stable series routing for delta producers, and
`span_metrics` owns aggregation state. Current Go metrics are cumulative;
the connector's default `collector.instance.id` distinguishes writers, but
consumer aggregation and reset behavior still need checking. Tail sampling is
not configured. Adding replicas alone is not a validated scaling procedure.

## The deployed pipelines

| Pipeline | Receivers | Processors (ordered) | Exporters |
|----------|-----------|----------------------|-----------|
| `traces` | `otlp` | `memory_limiter` → `transform/privacy` → `batch` | `otlp_http/victoriatraces` · `clickhouse` · **`span_metrics`** (a *connector*, not a store — it feeds the pipeline below) |
| `logs` | `otlp` | `memory_limiter` → `filter/drop_edge_logs` → `transform/privacy` → `k8sattributes` → `resource/cluster` → `batch` | `otlp_http/victorialogs` (the edge's access log is filtered out here — ClickHouse-only, [ADR-061](../../proposals/adr/ADR-061-edge-log-routing/)) |
| `logs/clickhouse` | `otlp` | `memory_limiter` → `transform/privacy` → `k8sattributes` → `resource/cluster` → `batch` | `clickhouse` (everything, edge included) |
| `logs/vector` | `otlp/vector` | `memory_limiter` → `transform/privacy` → `resource/cluster` → `batch` | `clickhouse` (Vector supplies its own VictoriaLogs leg) |
| `metrics` | `otlp` | `memory_limiter` → `delta_to_cumulative` → `batch` | `otlp_http/victoriametrics` |
| `metrics/spanmetrics` | `span_metrics` | `memory_limiter` → `batch` | `prometheus_remote_write` |

A `debug` exporter is **defined but wired into no pipeline** — attach it
temporarily when debugging ingest, never leave it on.

One component here is neither a receiver nor an exporter: **`span_metrics` is a
connector**. Connectors are the only component type that changes a signal's
*type* — this one is listed as an **exporter** on the `traces` pipeline and as the
**receiver** of the `metrics/spanmetrics` pipeline, which is how spans become
`spanmetrics_calls_total` and `spanmetrics_duration_milliseconds_*` series in
VictoriaMetrics ([ADR-057](../../proposals/adr/ADR-057-span-metrics-in-collector/)).
Its `aggregation_temporality` defaults to cumulative, so this pipeline needs no
`delta_to_cumulative` — the app pipeline accepts delta inputs defensively, although current Go producers also emit cumulative data. Beyond the built-in
dimensions it declares `http.route` and **both** method names: the services
write the stable `http.request.method`, the edge still writes the older
`http.method`, and a span carries only one of them, so no series doubles
(ADR-057 amendment, 2026-09-24).

Service-graph metrics are **not** produced here. `servicegraph` is a separate
connector and this collector does not run it; the service map comes from
VictoriaTraces' own background task instead
([ADR-059](../../proposals/adr/ADR-059-retire-tempo/)).

### Processors, and why the order is law

Processors execute **in the order they are listed** — this chain is a
deliberate sequence, not a set:

1. **`memory_limiter`** (`check_interval: 1s`, `limit_mib: 800`,
   `spike_limit_mib: 200`) — always **first**, so backpressure triggers
   *before* downstream processors allocate more memory. At the soft limit the
   collector starts **refusing incoming data** (clients retry) instead of
   dying. The soft limit is **800 − 200 = 600MiB** and the hard limit is
   800MiB. The 1Gi container limit provides headroom; rapid growth can still
   outrun periodic checks, so this is not an OOM guarantee.
2. **`delta_to_cumulative`** (`max_stale: 5m`, metrics only) — defensive
   temporality normalization. The Go SDK exports cumulative by default
   (RFC-0017 D-7), but a delta sample that ever slipped into VictoriaMetrics
   needs conversion before cumulative storage. Conversion is stateful and
   requires suitable stream affinity if the gateway scales.
3. **`transform/privacy`** (traces and both logs pipelines) — the ADR-071 deny
   list for every producer: deletes `client.address`, `network.peer.address`,
   `network.peer.port`, `user_agent.original` and `user.id` from spans (otelgin
   and otelhttp put the first four on every HTTP server span), the edge's own
   `peer.address` and `user_agent`, and the edge access log's `client` IP and
   `user_agent`. It runs before anything is stored or turned into span metrics.
   The shared package strips logs at the source; this is the backstop for spans
   and for the edge and Keycloak, which obsx never sees. Exact-key deletion
   does not sanitize arbitrary exception messages or span status descriptions;
   audit F02 remains an implementation gap.
4. **`k8sattributes`** (logs pipelines only) — adds what only the API server
   knows: `k8s.pod.uid`, `k8s.deployment.name`, `k8s.node.name` and
   `k8s.container.name`, filling the `k8s.*` columns `otel_logs`
   materialises. A record is matched to its pod by the `k8s.pod.name` +
   `k8s.namespace.name` the SDK already sends, else by the connection IP (the
   edge sends no pod name). A value the sender set is never
   overwritten. A pod with one container gets its name for free; service pods
   also carry the `migrate` init container, so they declare
   `k8s.container.name` in `OTEL_RESOURCE_ATTRIBUTES` — SDK-side, so it also
   rides their spans and RED series, as one label constant per service. The
   processor is kept off `traces` and `metrics` because the span-metrics
   exporter turns every resource attribute into a label. RBAC: get/list/watch on
   **pods** only — with this extraction set it never lists namespaces,
   ReplicaSets or nodes. Two things to expect: a Temporal worker's
   `k8s.deployment.name` is the controller's versioned Deployment
   (`order-fulfillment-2-8-0-54b4`), not the WorkerDeployment name; and the
   edge's records get no `k8s.container.name`, because its pod has two
   containers and sends no name.
5. **`resource/cluster`** (logs pipelines only) — inserts `k8s.cluster.name:
   homelab`, which the API server cannot supply. `insert`, so a sender's own
   value wins; an overlay that runs this collector on another cluster patches
   the value.
6. **`batch`** (`send_batch_size: 512`, `send_batch_max_size: 1024`,
   `timeout: 5s`) — always **last**, groups exports for compression
   efficiency.

On local-stack there is no API server, so `k8s.cluster.name`,
`k8s.container.name`, `k8s.deployment.name`, `k8s.node.name` and
`k8s.pod.uid` stay empty there — expected, not a fault.

The 2026-09-24 Kind verification recorded all seven `k8s.*` columns populated
in the inspected logs. This historical observation does not imply every
producer supplies every field; the edge container-name exception above still
applies.

### Exporters and durability

Backend-facing exporters own their own resilience — retry and queueing moved
into exporters (the old dedicated retry processor is long deprecated):

- The ClickHouse exporter shows the full shape: `retry_on_failure`
  (5s → 30s backoff, 300s max elapsed) + `sending_queue` (4 consumers,
  queue 1000), `async_insert`, lz4. The 90-day TTL lives in the committed DDL now, not in the exporter's `ttl:` option.
- OTLP-HTTP exporters to the Victoria family use gzip; the metrics exporter
  targets **vmagent `:8429`** (not VMSingle) so relabeling and any
  streaming-aggregation stay at one choke point.
- Logs to VictoriaLogs carry `VL-Stream-Fields: service.name` — one stream
  per service.
- The span-metrics series go through `prometheus_remote_write` with
  `resource_to_telemetry_conversion`, so every resource attribute becomes a
  label. Since contrib 0.164.0 label names keep a leading underscore and
  repeated underscores (`_foo` stays `_foo`, not `key_foo`; `a__b` is no longer
  collapsed), and the old behaviour cannot be switched back. No key the fleet
  or the edge sets has either shape today; a new one that does will appear
  under its literal name.
- All queues are **in-memory**: a collector restart loses whatever is queued.
  Durable buffering would require a storage extension — not deployed,
  accepted for a lab.

### Startup coupling — removed, and worth knowing why

The ClickHouse exporter *used to* run `create_schema` DDL **in `start()`**: if
ClickHouse was unreachable the whole collector failed to start, taking the traces
*and* logs pipelines with it. Replication made that worse rather than better,
because `CREATE ... ON CLUSTER` waits for every host.

Since RFC-0028 the exporter runs `create_schema: false` and a bootstrap Job owns
the DDL, so the collector executes no DDL at all and a restart during a
ClickHouse outage costs only the ClickHouse sink. `tracing-local` now declares
`dependsOn: clickhouse-schema-local` — a stricter gate, because the collector can
no longer create a schema it finds missing.

## Operations

```bash
kubectl -n monitoring get pods -l app.kubernetes.io/name=opentelemetry-collector
kubectl -n monitoring logs deploy/otel-collector-opentelemetry-collector --tail=50
# live pipeline introspection (zpages)
kubectl -n monitoring port-forward svc/otel-collector-opentelemetry-collector 55679:55679
# → http://localhost:55679/debug/pipelinez , /debug/tracez
```

Health: liveness/readiness probe the `health_check` extension on `:13133`.
Self-metrics on `:8888` feed the
[`OtelMetricsPipelineExportFailures`](../runbooks/microservices/OtelMetricsPipelineExportFailures.md)
alert — watch `otelcol_exporter_send_failed_*` and `otelcol_processor_refused_*`.
These self-metrics carry **no `_total` suffix** (for example
`otelcol_exporter_send_failed_metric_points`), and a failure series appears
only after the first failure, so a query that adds `_total` matches nothing.

### Runbook — common failures

| Symptom | Cause | Fix |
|---------|-------|-----|
| Log: `Memory usage is above soft limit`, clients see refusals | `memory_limiter` backpressure — collector or a backend is overloaded | Check exporter queue metrics for the slow backend; raise limits/replicas only after the backend is healthy. Never reorder the limiter later in the chain |
| Export errors: `context deadline exceeded` | Backend unreachable or too slow before the exporter timeout | Verify endpoint/NetworkPolicy; exporters buffer + retry with backoff, so transient blips self-heal — persistent ones need the backend fixed or `timeout` raised |
| `tls: first record does not look like a TLS handshake` | Exporter speaks TLS to a plaintext endpoint (or vice versa) | Match the exporter `tls.insecure` setting to the backend — in-cluster hops here are plaintext |
| Startup: `unknown type: "…"` | Component not in the running distribution | This platform ships **contrib**; check spelling, then confirm the component exists in `0.164.0` |
| Collector crash-loops at startup, ClickHouse also down | Historically the `create_schema` DDL coupling (above); **the old DDL path is disabled in current values** — if you see it, check whether `create_schema` was set back to `true` | Restore ClickHouse first; confirm `create_schema: false` in the collector values |

## References

- [Resilience](https://opentelemetry.io/docs/collector/resiliency/) · [Scaling stateful components](https://opentelemetry.io/docs/collector/scaling/)
- [Collector docs](https://opentelemetry.io/docs/collector/) · [Configuration](https://opentelemetry.io/docs/collector/configuration/) · [Deployment patterns](https://opentelemetry.io/docs/collector/deployment/)
- In-house: [OTel fundamentals](fundamentals.md) (incl. the [RFC-0014 migration story](fundamentals.md#how-this-platform-got-here--rfc-0014-in-pictures)) · [OpenTelemetry (platform)](README.md) · [Logging pipeline](../logging/README.md) · [ClickHouse](../clickhouse/README.md) · [ClickHouse fundamentals](../clickhouse/fundamentals.md)
