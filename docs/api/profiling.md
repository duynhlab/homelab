---
summary: "Go services and workers configure continuous profiling through obsx.SetupProfiling."
---

# Application profiling

Continuous profiling contract for every Go service and worker in the platform service catalog — `obsx.SetupProfiling`, profile types, environment variables, and trace correlation.

| Attribute | Value | RFC / ADR |
|-----------|-------|-----------|
| **Client** | `obsx.SetupProfiling()` (`duynhlab/pkg`), `pyroscope-go` SDK — push every 15s. Service `main` branches pin `obsx` v0.49.0 (pyroscope-go v1.5.0) since 2026-12-15; a running image moves with its service's next release | — |
| **Default** | On in cluster and local-stack (`PROFILING_ENABLED=true`) | — |
| **Correlation** | `pyroscope.profile.id` on the root server span via `otel-profiling-go` — not on the four Temporal identities ([§ Trace correlation](#trace-correlation-app-side)) | — |
| **Platform backend** | [Profiling (platform)](../observability/profiling/README.md) — Pyroscope Helm, RustFS, Grafana | — |
| **Cross-cutting** | [Application observability](./observability.md) | — |
| **Design record** | — | **[RFC-0031](../proposals/rfc/RFC-0031/) (Implemented 2026-09-25)** → [ADR-074](../proposals/adr/ADR-074-continuous-profiling-contract/) (profile identity, labels) |

---

## Go profiling with Pyroscope

Every Go service pushes pprof data to Pyroscope via the shared **`obsx.SetupProfiling()`** helper — not bespoke profiler code per service. Profiles answer *which line of code* burned CPU or allocated memory during live traffic.

Shared bootstrap and cross-signal label rules: [Application observability](./observability.md).

> **As-built — RFC-0031** (`Implemented` 2026-09-25, deployed fleet-wide 2026-09-24;
> [ADR-074](../proposals/adr/ADR-074-continuous-profiling-contract/) (profile identity, labels)).
> The profile label set is closed to exactly **`service_name`, `service_namespace`,
> `deployment_environment`, `service_version`** (plus `span_name` on span-scoped CPU
> profiles and the SDK constant `pyroscope_spy`), derived from the **same OTel
> resource** the tracer, meter and logger provider use (since `obsx` v0.44.0). Measured on Kind 2026-09-24: all four labels are non-empty on all 13
> identities — the 10 services, `order-worker`, `checkout-worker` and `mockpay`
> (profiling since payment v2.4.1). The SDK's eleventh type `goroutine_leak` is
> excluded by decision; the mutex and block sampling rates are set centrally in
> `pkg/obsx`, never per service ([§ Runtime overhead](#runtime-overhead));
> `PROFILING_ENABLED` is a per-service input.

---

## Profile types

`obsx.SetupProfiling()` registers **10 Go profile types**:

| Profile type | pprof source | Answers |
|---|---|---|
| `ProfileCPU` | CPU | Which functions burn CPU time? |
| `ProfileAllocObjects` | alloc | What allocates the most *objects* (GC pressure)? |
| `ProfileAllocSpace` | alloc | What allocates the most *bytes*? |
| `ProfileInuseObjects` | heap | What is holding live objects (leaks)? |
| `ProfileInuseSpace` | heap | What is holding live bytes (resident heap)? |
| `ProfileGoroutines` | goroutine | Where are goroutines piling up (leaks/stalls)? Uploaded as `goroutine` since pyroscope-go v1.5.0 (`obsx` v0.49.0); older builds wrote `goroutines`, so a query across that release needs both type IDs. |
| `ProfileMutexCount` / `ProfileMutexDuration` | mutex | Lock contention (count + wait time) |
| `ProfileBlockCount` / `ProfileBlockDuration` | block | Where goroutines block (chan/IO/sync) |

CPU, alloc, and inuse are on by default in the SDK; goroutine, mutex, and block are explicitly enabled. **Mutex/block** require Go runtime sampling (below) — without it, those four ship empty.

---

## Setup (`pkg/obsx/profiling.go`)

- **Identity** = the OTel resource `obsx` builds for every signal (`resourceAttributes(ConfigFromEnv())`): `service.name` → the Pyroscope application name (`service_name`), and exactly three labels — `service.namespace` → `service_namespace`, `deployment.environment.name` → `deployment_environment`, `service.version` → `service_version`. Empty values are omitted; no other resource attribute (pod, instance id, Kubernetes identity) becomes a profile label.
- **Runtime sampling** after successful start — `runtime.SetMutexProfileFraction(100)` and `runtime.SetBlockProfileRate(100_000_000)` (blocking events ≥ 100 ms). Only on success avoids overhead when misconfigured.
- **Strict helper validation** — empty `PYROSCOPE_ENDPOINT` returns an error; `sync.Once` guards startup and **caches the error permanently** (a second call after a failed first call returns the same error without retrying).
- **Upload cadence** — the SDK default: profiles are pushed every 15 s (`UploadRate` is not set). Before each heap upload the SDK checks whether a GC has run in that window and calls `runtime.GC()` itself if none has, so an idle service pays one small forced GC per 15 s and a busy one pays nothing extra (`DisableGCRuns` stays `false`; read from the SDK source, 2026-12-15).
- **Upload errors** go to the standard `log` package as plain `pyroscope: …` lines on stderr — not through the service's `slogx` JSON logger, so they carry no level, `trace_id` or `service.name` field.
- Verified signature (`duynhlab/pkg`, 2026-07-29): `obsx.SetupProfiling() (func(context.Context) error, error)` — no arguments; the returned stop function flushes and stops the profiler (its context is currently ignored).

## Failure, readiness, and shutdown policy

`obsx.SetupProfiling` performs strict configuration validation and returns an
error when profiling cannot be initialized.

Profiling is non-critical to the application data path. Unless a service
contract explicitly records a stricter requirement, the process logs a
sanitized warning and continues without profiling. A profiling failure does
not make application readiness false — core app dependencies still determine
readiness.

Canonical wiring (the contract shape every service and worker converges on —
gated on `cfg.Profiling.Enabled` from `PROFILING_ENABLED`, bounded stop, stop
error always logged):

```go
func initProfiling(cfg *config.Config, logger *slogx.Logger) func(context.Context) error {
    ctx := context.Background()
    if !cfg.Profiling.Enabled {
        logger.Info(ctx, "Profiling disabled (PROFILING_ENABLED=false)")
        return nil
    }

    stop, err := obsx.SetupProfiling()
    if err != nil {
        logger.Warn(ctx, "Failed to initialize profiling", slogx.Err(err))
        return nil
    }

    logger.Info(ctx, "Profiling initialized", slog.String("endpoint", cfg.Profiling.Endpoint))
    return stop // the caller runs it at shutdown and logs any error
}
```

Do not log a profiler URL containing credentials or query secrets at startup
(the `endpoint` field is the credential-free cluster DNS address).

---

## Profile label policy

Allowed profile labels — a **closed** set, enforced by `profilingTags` in
`pkg/obsx/profiling.go`:

- `service_name`, `service_namespace`, `deployment_environment`, `service_version`;
- `span_name` (span-scoped CPU profiles) and `pyroscope_spy`, both added by the SDK;
- two workload labels set with `runtime/pprof` by shared code (ADR-074, amended
  2026-12-15), on CPU and goroutine samples only:

| Label | Set by | Value | Where |
|---|---|---|---|
| `temporal_activity` | `temporalx.NewWorker` interceptor (`temporalx` v0.46.0) | registered activity type name, e.g. `ReserveInventory` | `order-worker`, `checkout-worker` |
| `k6_test_run_id` | `httpmw.Tracing` (`httpmw` v0.5.0), `grpcx.NewServer` (`grpcx` v0.39.0) | baggage member `k6.test_run_id`, `^[A-Za-z0-9_-]{1,64}$` | only with `PROFILING_K6_RUN_LABEL=true`: local-stack and Kind |

Service `main` branches pin these module versions since 2026-12-15; a running
image gets the labels with its service's next release.

Both labels follow the goroutine, not the request: a goroutine started while
the label is set keeps it for life. A database or HTTP connection first dialled
inside `ReserveInventory` keeps attributing its background I/O to
`ReserveInventory`, and in a k6 diff a pooled connection opened in run A stays
labelled run A. `span_name` behaves the same way. Read `temporal_activity` as
"work begun under this activity", not an exact split.

Query them like any label: `process_cpu{service_name="order-worker",
temporal_activity="ReserveInventory"}`. To compare two k6 runs, open
Pyroscope's diff view and select `k6_test_run_id="<run A>"` on one side and
`"<run B>"` on the other; `make e2e` prints nothing about the ID, so read it
from `K6_TEST_RUN_ID` (`e2e-<UTC timestamp>` unless you set it).

Forbidden profile labels:

- user, order, payment, session, or workflow IDs;
- email, phone, or address;
- tokens or secrets;
- request paths with embedded IDs;
- arbitrary user input.

Full classification: [cross-signal data policy](./observability.md#cross-signal-data-and-privacy-policy).

---

## Runtime overhead

The shared helper enables CPU, allocation, in-use, goroutine, mutex, and block
profiles. Mutex and block profiles add runtime sampling overhead — treat them
as higher-cost signals than CPU-only profiling.

- Disable profiling with `PROFILING_ENABLED=false` when investigating overhead.
- Revisit profile-type selection if CPU or allocation overhead exceeds the
  service's budget — do not claim a numeric overhead target unless benchmarked
  for the specific workload.
- Mutex/block sampling rates are fixed by the shared helper (verified:
  `SetMutexProfileFraction(100)`, `SetBlockProfileRate(100_000_000)` — blocking
  events ≥ 100 ms) and are applied only after a successful profiler start.

---

## Trace correlation (app side)

1. **`obsx.TracerProviderWithProfiles`** wraps the OTel `TracerProvider` with `otel-profiling-go` so spans carry **`pyroscope.profile.id`** — applied automatically inside `SetupObservability` (to the global provider) when both tracing and profiling are enabled.
2. **CPU profiles are span-scoped** — the wrapper labels CPU samples with the
   request's **local root span** (the first span started in this process) (`span_name`, e.g. `GET /product/v1/public/products/:id/details`);
   only that span carries `pyroscope.profile.id`, child spans do not.
3. **Heap, goroutine, mutex, and block profiles are service/time scoped** — they have no per-span correlation. Goroutine samples do carry `temporal_activity` and `k6_test_run_id`.
4. **Not on the four Temporal identities** (`order`, `order-worker`, `checkout`,
   `checkout-worker`). They install the replay-safe tracer provider through
   `WithTracerProviderFactory`, and obsx skips the wrapper there because it would
   change the global's concrete type that Temporal's interceptors assert on.
   Their profiles are collected normally but carry no `span_name` (worker activities
   carry `temporal_activity` instead), and their spans
   no `pyroscope.profile.id` (measured on Kind 2026-09-24: 0 of their server spans;
   the other eight services 100%).
5. Grafana's **Profiles for this span** (on the VictoriaTraces Tempo-API datasource) selects the CPU profile by `pyroscope.profile.id`; the Temporal identities need the manual pivot:
   [Profiling (platform) § Trace correlation](../observability/profiling/README.md#trace-correlation-platform).

---

## Configuration

On by default. Injected by app ResourceSets and worker manifests:

| Env | Purpose | Default |
|-----|---------|---------|
| `PROFILING_ENABLED` | Toggle — **per-service** since 2026-09-18: the domain ResourceSets render it from the `profiling_enabled` input (default `"true"`); the two worker manifests and `mockpay` carry their own literal | `true` |
| `PYROSCOPE_ENDPOINT` | Pyroscope server | `http://pyroscope.monitoring.svc.cluster.local:4040` |
| `OTEL_SERVICE_NAME` | Identity (`service_name`) | service name |
| `OTEL_RESOURCE_ATTRIBUTES` | Labels (`service.namespace`, `service.version`) | set by ResourceSet |
| `DEPLOYMENT_ENVIRONMENT` | `deployment.environment.name` → `deployment_environment` label | `production` |
| `PROFILING_K6_RUN_LABEL` | Copy the `k6.test_run_id` baggage member into the `k6_test_run_id` label (HTTP and gRPC entry). Set only in local-stack and the Kind domain ResourceSets (`profiling_k6_run_label` input); never in a long-lived environment | unset (off) in `pkg` |

Opt one service out with `profiling_enabled: "false"` on its `ResourceSetInputProvider`
(`kubernetes/apps/services/<name>.yaml`) — a GitOps commit, per service. Before
2026-09-18 the value was a literal in the domain ResourceSet, so turning profiling off
meant every service in that domain (RFC-0031 Task 1.4). Disabling it changes no other
signal and never affects readiness.

Full env table: [Application observability § Environment variables](./observability.md#environment-variables).

### Verification (service side)

1. Check startup log: `Profiling initialized` (with the `endpoint` field), or `Failed to initialize profiling` when setup failed, or `Profiling disabled (PROFILING_ENABLED=false)`
2. Confirm env: `PROFILING_ENABLED=true`, `PYROSCOPE_ENDPOINT` reachable

Backend troubleshooting (Pyroscope pods, RustFS, Grafana datasource): [Profiling (platform) § Runbook — profiles not appearing](../observability/profiling/README.md#runbook--profiles-not-appearing).

---

## References

- [Application observability](./observability.md)
- [Application tracing](./tracing.md)
- [Profiling (platform)](../observability/profiling/README.md)
- [pyroscope-go SDK](https://github.com/grafana/pyroscope-go)
- [otel-profiling-go](https://github.com/grafana/otel-profiling-go)
