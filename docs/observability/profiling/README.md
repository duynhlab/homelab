---
summary: "Pyroscope collects continuous profiles from Go services with labels for correlating telemetry."
---

# Continuous profiling with Pyroscope

Continuous, always-on profiling for the platform's Go services with **Grafana
Pyroscope**, labelled to line up with traces (VictoriaTraces) and metrics
(VictoriaMetrics) so a slow span can be matched to the flame graph of the code
that ran during it.

| | |
|---|---|
| **Backend** | Grafana Pyroscope `2.5.1`, single-binary, v2 storage — official Helm chart |
| **Client** | `obsx.SetupProfiling()` (`duynhlab/pkg`), `pyroscope-go` SDK — push model |
| **Storage** | RustFS (S3) bucket `pyroscope-profiles`, 7-day retention (`limits.retention_period`); PVC for the v2 metastore |
| **Datasource** | Grafana `Pyroscope` (`uid: pyroscope`, `grafana-pyroscope-datasource`) |
| **Correlation** | Per-span `pyroscope.profile.id` (`otel-profiling-go`) + matching `service_name` label. One-click **Profiles for this span** through the `victoriatraces-tempo` datasource (VictoriaTraces' Tempo API) — see [Trace correlation](#trace-correlation-platform) |
| **Default** | On in the cluster **and** in local-stack (`PROFILING_ENABLED=true`) |

---

## What continuous profiling measures

Profiling is the **fourth observability pillar** here, alongside metrics, logs, and
traces (see [`../README.md`](../README.md)). Metrics tell you *that* a service is slow,
traces tell you *where* in the request path the time went, and **profiles tell you
*which line of code* burned the CPU or allocated the memory**. Every Go service pushes
pprof data to a central Pyroscope backend every 15 seconds; the data is queryable as
flame graphs in Grafana, time-travel to any point in the retention window, and is
linked from traces: one click from a span, or by service and time window.

## Purpose

- **Attribute cost to code, in production.** Find the function/line responsible for CPU
  burn, heap growth, goroutine leaks, or lock contention — on live traffic, not a staged
  microbenchmark.
- **Close the trace → profile loop.** From a slow span, reach the flame graph of the
  code that executed during it — one click on most spans, see
  [Trace correlation](#trace-correlation-platform).
- **Catch regressions over time.** Because profiles are continuous and labelled, you can
  diff "today vs last week" or "version A vs version B" for a service.
- **Budget overhead.** Profiling is enabled continuously here; measure CPU and
  memory impact against the [application budget](../../api/profiling.md#runtime-overhead)
  before claiming it is negligible for a workload.

## Continuous Profiling (concept)

Traditional profiling is *ad-hoc*: you reproduce a problem, attach a profiler, capture a
single snapshot, and analyze it offline. Continuous profiling adds two dimensions that
make it an observability signal rather than a debugging session:

- **Time** — data is collected continuously, so you can query the profile for *any past
  moment* (e.g. "CPU profile during yesterday's 14:05 latency spike"), not just now.
- **Metadata** — every profile is tagged with labels (`service_name`, namespace,
  environment, version), so you slice and compare the way you would a Prometheus query.

It is designed to run **always-on in production** at low overhead, turning "profile when
something breaks" into "the profile is already there when something breaks."

> **Service authors:** profile types, `obsx.SetupProfiling()`, env vars,
> per-service wiring, and span correlation are canonical in
> [**Application profiling**](../../api/profiling.md). This doc keeps the
> **platform view** — Pyroscope deployment, storage, Grafana, and runbooks.

See [**Application profiling**](../../api/profiling.md) for the client contract
(profile types table, `initProfiling` gate, mutex/block runtime sampling, and
`pyroscope.profile.id` on spans).

## Architecture

Pyroscope uses a **push model**: each service's Go SDK sends pprof data directly to the
Pyroscope server every 15s — there is no scrape and no sidecar agent.

```mermaid
flowchart LR
    subgraph svc[10 Go services + 2 workers + mockpay]
      SDK["obsx.SetupProfiling<br/>pyroscope-go SDK"]
    end
    SDK -- "push pprof / 15s<br/>(service_name + labels)" --> PYRO["Pyroscope :4040<br/>(ns monitoring, single-binary)"]
    PYRO -- "profile blocks" --> S3[("RustFS S3<br/>pyroscope-profiles · 7d")]
    PYRO -- "v2 metastore (raft)" --> PVC[("PVC 10Gi")]
    PYRO --> GRAF["Grafana<br/>Explore Profiles"]
    TEMPO["VictoriaTraces<br/>(jaeger + tempo datasources)"] -- "Profiles for this span<br/>(tempo datasource, span selector)" --> PYRO
    PYRO -->|"ServiceMonitor /metrics"| VM["VictoriaMetrics<br/>(PyroscopeDown alert)"]
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    classDef metric fill:#ffe8cc,color:#111,stroke:#e8590c;
    classDef trace fill:#c5f6fa,color:#111,stroke:#0c8599;
    classDef profile fill:#f3d9fa,color:#111,stroke:#9c36b5;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    class SDK service;
    class PYRO profile;
    class S3,PVC data;
    class GRAF platform;
    class TEMPO trace;
    class VM metric;
```

Pyroscope is deployed in **v2 single-binary mode** (one pod runs all components). The
chart also supports a microservices mode (separate distributor / segment-writer /
metastore / compaction-worker / query-frontend / query-backend deployments) for
horizontal scale — overkill for this platform. Profiles are stored as **blocks**
(Parquet tables + a TSDB index for series + a symbols table) on **object storage**; the
local PVC holds the v2 metastore (raft) and scratch. Persistent storage protects
committed state across ordinary pod replacement; it does not guarantee delivery
of every in-flight profile or survival of volume/object-store loss.

## Trace correlation (platform)

Grafana implements `tracesToProfiles` on the **Tempo** datasource type only. The
Jaeger type that VictoriaTraces is normally queried through supports
`tracesToLogsV2`, `tracesToMetrics`, `nodeGraph` and `traceIdTimeParams`, and
nothing else. Retiring Tempo ([RFC-0027](../../proposals/rfc/RFC-0027/README.md))
therefore removed the one-click link. It is back through a second datasource on
the same store:

| Datasource | uid | Type | Path | Role |
|---|---|---|---|---|
| VictoriaTraces | `victoriatraces` | `jaeger` | `/select/jaeger` | default trace view; logs and metrics links |
| VictoriaTraces (Tempo API) | `victoriatraces-tempo` | `tempo` | `/select/tempo` | **Profiles for this span**; logs link |

VictoriaTraces' Tempo HTTP API is **experimental** (v0.9.4 and later; the
platform runs v0.13.0). The Jaeger datasource stays the default, so a break in
that API costs only the profile link; row C17 of the local-stack gate probes it.

### One click from a span

1. Open the trace through **VictoriaTraces (Tempo API)** — Explore, or a trace
   ID pasted into that datasource.
2. Expand the service's **root server span** and select **Profiles for this
   span**. The link queries `process_cpu` for `service_name` with the span's
   `pyroscope.profile.id` as span selector, so the flame graph is **that
   request's** CPU, not every request in the window.

Verified on local-stack 2026-12-15 (Grafana 13.3.2, VictoriaTraces v0.13.0,
Pyroscope 2.5.1): a `product` server span opened a 20 ms CPU flame graph for
span `679c3758a641110c`.

Grafana shows the button only on spans that carry `pyroscope.profile.id`: the
root server span of the eight non-Temporal services.

**An empty graph is common on fast requests.** The Go CPU profiler samples at
100 Hz, one sample per 10 ms of CPU. A request that burns less than that
usually gets no sample, even though the link is right: on local-stack a 1.3 ms
`product` request returned 0 samples and a 50 ms one returned one 10 ms sample.
For a fast endpoint, use the manual pivot below, which sums every request in the
window.

### Manual pivot (Temporal, non-CPU types)

For the four Temporal identities (`order`, `order-worker`, `checkout`,
`checkout-worker`) and for memory, goroutine, mutex or block profiles, pivot by
hand (verified on Kind 2026-09-24):

1. In the trace, read the root server span's `service.name`, name and time range.
2. Explore → **Pyroscope** → profile type **process_cpu** → filter
   `service_name="<service>", span_name="<span name>"` and set the time range to
   **at least one upload interval around the span** (profiles are pushed in 15s
   chunks, so use ±30s — a window as short as the span usually matches nothing).
   The result is the CPU of **every request to that endpoint** in that window.
3. For the other profile types, drop `span_name` — only `process_cpu` carries it.

Two limits:

- **The Temporal identities** have no `span_name` and no
  `pyroscope.profile.id`: obsx cannot wrap their replay-safe tracer provider
  ([`docs/api/profiling.md` § Trace correlation](../../api/profiling.md#trace-correlation-app-side)).
  Pivot on `service_name` and the time window only.
- **`pyroscope.profile.id` on a span is evidence, not proof.** The tracer wrapper
  stamps it whenever the profiling flag is on, even if the profiler never started —
  mockpay's spans carried it while Pyroscope had no `mockpay` series at all,
  until payment v2.4.1 started its profiler. An empty flame graph from the
  button means: check the series exists.

## What this platform applies

Verified inventory of the actual deployment:

| Area | Applied |
|---|---|
| **Backend** | Grafana Pyroscope `2.5.1` (Helm chart `2.5.1`), single-binary, `fullnameOverride: pyroscope`, ns `monitoring`; the chart's Alloy is off because every service pushes through its SDK (`kubernetes/infra/controllers/profiling/pyroscope/helmrelease.yaml`) |
| **Block storage** | RustFS S3 `rustfs-svc.rustfs.svc.cluster.local:9000`, bucket `pyroscope-profiles`, `force_path_style` + `insecure` (plain HTTP in-cluster), `limits.retention_period: 168h` (7d, matches VM/VictoriaTraces). On v2 storage the metastore drops partitions older than this, after a 6h cleanup grace. The v1 key `compactor_blocks_retention_period` has no effect on v2 and left the 31d default in force until this setting replaced it |
| **Metastore** | PVC `10Gi` (`standard`) for the v2 raft metastore — survives restarts |
| **Credentials** | `pyroscope-rustfs` `ClusterExternalSecret` → `pyroscope-rustfs-credentials` (from OpenBAO); bucket created at bring-up by the run-once `rustfs-setup-buckets-init` Job (idempotently kept present by the `*/30` RustFS bucket CronJob) |
| **Security** | `runAsNonRoot`, `runAsUser: 10001`, `allowPrivilegeEscalation: false`, drop `ALL` caps, `seccompProfile: RuntimeDefault` |
| **Self-monitoring** | `serviceMonitor.enabled: true`; `PyroscopeDown` alert — `up{job=~".*pyroscope.*"} == 0` for 5m |
| **Resources** | requests `100m` / `256Mi`, limit `512Mi` |
| **Access** | Grafana datasource `uid: pyroscope` (`http://pyroscope.monitoring.svc.cluster.local:4040`); the `pyroscope` HTTPRoute `pyroscope.duynh.me` |
| **Client** | `obsx.SetupProfiling` in all 10 services + both workers; **on by default** (`PROFILING_ENABLED=true`, `PYROSCOPE_ENDPOINT=http://pyroscope.monitoring.svc.cluster.local:4040`) |
| **local-stack** | `grafana/pyroscope:2.5.1` container + Grafana Pyroscope datasource; `PROFILING_ENABLED: "true"` in the `x-svc-env` anchor; storage is a named volume (`pyroscope-data`, removed by `down -v`), no S3, default 31d retention. Series carry only `service_name` and `deployment_environment=local`: compose sets no `service.namespace` or `service.version` (measured 2026-12-15) |

> Migrated from a hand-vendored raw manifest (`pyroscope/pyroscope:latest`, `emptyDir`
> with 24h TTL so profiles vanished on restart, an unmounted legacy ConfigMap, no
> `securityContext`, no `ServiceMonitor`) to the official Helm chart with durable S3
> storage, a persistent metastore, PSS-restricted security, and self-monitoring.

## Comparison

**Continuous vs traditional (ad-hoc) profiling**

| | Traditional (pprof on demand) | Continuous (Pyroscope) |
|---|---|---|
| When | Reproduce, then capture a snapshot | Always-on, every 15s |
| History | Only "now" | Query any point in the 7d window |
| Context | Bare profile | Labelled (`service_name`, ns, env, version) |
| Correlation | Manual | One click from a span (span selector), labels match traces |
| Prod use | Risky / manual | Designed for it, low overhead |

**SDK push (what we use) vs eBPF auto-instrumentation**

| | SDK push (pyroscope-go) | eBPF agent (Grafana Alloy / Beyla) |
|---|---|---|
| Setup | Import the SDK, set 2 env vars | DaemonSet, kernel privileges |
| Granularity | Rich Go runtime profiles (alloc/mutex/block/goroutine) | Mostly CPU, language-agnostic |
| Code change | Yes (one helper) | Zero |
| Fit here | ✅ Go-only fleet, already wired via `obsx` | Better for polyglot / unowned binaries |

**ClickHouse needs neither.** The one non-Go server on the platform ships its own
sampling profiler, writing per-`query_id` CPU and memory stacks to
`system.trace_log` — attribution an eBPF agent cannot give. How to read it:
[Profiling ClickHouse](../clickhouse/profiling.md).

**Single-binary vs microservices mode** — we run single-binary (one pod, simplest to
operate); microservices mode scales the read/write paths independently and is the choice
once ingest or query volume outgrows one pod.

## Benefits

- **Production bottleneck hunting** — pinpoint the exact function burning CPU or leaking
  memory on live traffic.
- **Trace-to-flame correlation** — one click from a slow span to the CPU of that request
  (see [Trace correlation](#trace-correlation-platform)).
- **Durable history** — 7-day, S3-backed profiles survive pod restarts (no data loss like
  the old `emptyDir`); the metastore is PVC-backed.
- **Low, constant overhead** — sampling-based; safe to leave on everywhere.
- **Unified identity** — `OTEL_SERVICE_NAME` ties profiles to the same service's traces,
  logs, and metrics.
- **Regression & cost analysis** — diff profiles across time or versions.

## Operations

### Enable / disable in a service

Per-service env vars and the `PROFILING_ENABLED` toggle:
[**Application profiling § Configuration**](../../api/profiling.md#configuration).

### Viewing profiles

- **Grafana → Explore → Profiles** (Drilldown) — all-services overview → service → flame
  graph → diff/comparison → top functions. The primary tool.
- **Direct UI** — `kubectl port-forward -n monitoring svc/pyroscope 4040:4040` →
  http://localhost:4040, or the `pyroscope.duynh.me` ingress.
- **local-stack** — http://localhost:4040 (Pyroscope) and Grafana's Explore → Pyroscope;
  a checkout generates profiles for all services.

### Investigations — which profile answers what

| Symptom that brings you here | Profile type (Pyroscope) | What to read | Usual next step |
|---|---|---|---|
| p95/p99 latency up, CPU up | `process_cpu` (+ `span_name` for one endpoint) | the widest self-time frames; compare with a quiet window (diff view) | the hot function, then the trace of a slow request through it |
| memory climbs until OOMKilled or restart | `memory:inuse_space` / `inuse_objects` | who *holds* live bytes now — a frame that only grows is the leak | diff two windows an hour apart |
| GC CPU high, latency jittery, memory flat | `memory:alloc_space` / `alloc_objects` | who *allocates* most, even if freed — churn, not leak | cut the allocation in the hottest frame |
| goroutine count keeps rising, requests hang | `goroutine` | stacks piling up at one point: a channel nobody reads, a lock, a call with no deadline | fix the missing timeout/cancel on that stack |
| throughput flat while CPU stays low | `mutex:delay` (then `contentions`) | which lock goroutines wait on and for how long | shrink the critical section or shard the lock |
| same, but no lock shows up | `block:delay` (then `contentions`) | time parked on channels, `select`, `sync.Cond`, I/O | the producer/consumer on the other side |

Mutex and block are sampled (fraction and rate set centrally by `obsx`), so they
show *where* contention is and its share, not an exact count. Every type is
labelled with the same four identity labels, so a question can start from the
**Business** or **RED** board, move to the trace, and land here without renaming
anything.

### Runbook — profiles not appearing

1. **Flag on?** Check the service env `PROFILING_ENABLED` and its startup log
   `Profiling initialized`. Upload failures are not in the JSON log stream:
   `obsx` prints them with the standard `log` package as plain
   `pyroscope: …` lines on stderr. Search the container output for them.
2. **Backend healthy?**
   ```bash
   kubectl get pods -n monitoring -l app.kubernetes.io/name=pyroscope
   kubectl logs  -n monitoring -l app.kubernetes.io/name=pyroscope --tail=100
   ```
3. **Endpoint reachable?** `PYROSCOPE_ENDPOINT` resolves to `pyroscope.monitoring.svc.cluster.local:4040`.
4. **Storage/creds?** Secret `pyroscope-rustfs-credentials` exists in `monitoring`
   (ClusterExternalSecret `pyroscope-rustfs`) and the `pyroscope-profiles` bucket exists on RustFS
   (created at bring-up by the run-once `rustfs-setup-buckets-init` Job in namespace `rustfs`;
   the `*/30` RustFS bucket CronJob only keeps it present thereafter).
5. **Datasource healthy?** Grafana `Pyroscope` (Connections → Data sources).
6. **Alert** — `PyroscopeDown` fires when `up{job=~".*pyroscope.*"} == 0` for 5m.

## References

- [Grafana Pyroscope docs](https://grafana.com/docs/pyroscope/latest/)
- [Pyroscope v2 architecture & deployment modes](https://grafana.com/docs/pyroscope/latest/reference-pyroscope-v2-architecture/)
- [Available profile types](https://grafana.com/docs/pyroscope/latest/configure-client/profile-types/)
- [pyroscope-go SDK](https://github.com/grafana/pyroscope-go)
- [otel-profiling-go (span profiles)](https://github.com/grafana/otel-profiling-go)
- [Traces to profiles](https://grafana.com/docs/grafana/latest/datasources/pyroscope/configure-traces-to-profiles/)
