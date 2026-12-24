---
type: diagrams
summary: "Diagrams map telemetry storage, stack delivery and the internals of a ClickHouse replica."
---

# Observability architecture diagrams

How telemetry flows and is stored, how the stack is delivered, and what runs
inside one ClickHouse replica.

[Architecture index](../README.md)

## Signal flow and retention

Which OTel Collector pipeline carries each signal, which backend stores it and
for how long, and the paths that bypass the collector. Explained in
[`observability/README.md` § Architecture](../../observability/README.md#architecture).

[![Telemetry signals from producers through the OTel Collector to their stores and retention](signal-flow.svg)](signal-flow.svg)
Source: [`signal-flow.drawio`](signal-flow.drawio) · [PNG](img/signal-flow.png)

## Delivery order

The [observability inventory](../../observability/README.md#component-inventory) lists the services that each Flux wave brings up.

[![Flux waves that deliver the observability stack](delivery.svg)](delivery.svg)
Source: [`delivery.drawio`](delivery.drawio) · [PNG](img/delivery.png)

Flux reconciles the stack in this order.

1. **Controllers** -- operators, CRDs (VictoriaMetrics Operator, Prometheus CRDs, Grafana Operator, Sloth)
2. **Configs** -- monitoring stack (VMSingle, VMAgent, VMAlert, Grafana, VictoriaLogs, etc.)
3. **Tracing / Profiling** -- the OTel Collector (`tracing-local`) and Pyroscope (`profiling-local`), each split out of the controllers wave to avoid a dependency deadlock. Pyroscope needs the ESO-managed RustFS credentials Secret and RustFS itself; the collector needs **ClickHouse** up first — not to create tables (the `clickhouse-schema` Job owns the DDL since RFC-0028) but because its ClickHouse sink has nowhere to write until the schema exists, and the *Secret*, since `CLICKHOUSE_PASSWORD` comes from a non-optional `secretKeyRef` on the ESO-managed `clickhouse-credentials`. It does **not** need RustFS: that edge went with Tempo
4. **Apps** -- microservices (push OTLP metrics to the collector; no ServiceMonitor scrape for app services)

**`clickhouse-keeper-local` and
`clickhouse-local` omit `wait` on purpose.** The objects worth gating on are
StatefulSets the Altinity operator creates *later*, so they are never in the
wave's own applied set and `wait: true` would report Ready with zero
StatefulSets in existence. Listing them under `healthChecks` is the only thing
that holds the next wave back — and because `wait` and `healthChecks` are
mutually exclusive with `wait` winning, adding `wait` back would silently
disable them (RFC-0028 / ADR-065).

## Collector fan-out and direct paths

Since RFC-0014 the 10 Go services plus order-worker and checkout-worker
**push** all three signals over OTLP to one OpenTelemetry Collector, which fans
each out to its backend. Vector
is the side path for everything without an OTel SDK (databases,
Postgres query plans, the frontend). Profiles push straight to Pyroscope.

```mermaid
flowchart TB
    subgraph Cluster["Kind cluster · homelab"]
        subgraph workloads["Instrumented workloads"]
            Services["10 Go services<br/>HTTP + gRPC"]
            Workers["order-worker<br/>checkout-worker"]
        end

        subgraph nonSdk["Workloads without an OTel SDK"]
            Infra["Databases · frontend<br/>PG plans · edge runtime lines"]
            Edge["Envoy Gateway edge<br/>telemetry: tracing + accessLog"]
        end

        subgraph collectorNode["OpenTelemetry Collector"]
            Receiver[/"OTLP receiver<br/>HTTP :4318 · gRPC :4317"/]
            Processors[/"memory_limiter<br/>delta_to_cumulative · batch"/]
            VectorReceiver[/"Vector OTLP :4319<br/>logs/vector pipeline"/]
            Receiver --> Processors
        end

        Vector["Vector DaemonSet"]

        subgraph backends["Signal backends"]
            VMAgent[/"VMAgent :8429<br/>OTLP ingest + infra scrape"/]
            VMSingle[("VictoriaMetrics :8428")]
            VLogs[("VictoriaLogs :9428")]
            VT[("VictoriaTraces :10428<br/>7d fast path")]
            CH[("ClickHouse :9000<br/>otel_logs · otel_traces")]
            Pyro[("Pyroscope :4040")]
        end

        subgraph alerting["Alert evaluation and routing"]
            Sloth["Sloth"]
            VMAlert["VMAlert"]
            VMAM["VMAlertmanager"]
            Sloth -->|"generated burn-rate rules"| VMAlert
            VMAlert --> VMAM
        end

        Grafana{{"Grafana"}}
    end
    style Cluster fill:#f1f5f9,stroke:#64748b,stroke-width:2px,color:#1e293b

    Services & Workers -->|"OTLP metrics · logs · traces"| Receiver
    Services & Workers -->|"pprof push"| Pyro
    Infra -->|"stdout / files"| Vector
    Edge -->|"OTLP/gRPC :4317<br/>spans + access logs"| Receiver
    Processors -->|"metrics"| VMAgent
    Processors -->|"app logs<br/>(edge filtered — ADR-061)"| VLogs
    Processors -->|"all logs + traces"| CH
    Processors -->|"traces"| VT
    Vector -->|"JSON line ingest"| VLogs
    Vector -->|"OTLP/HTTP :4319"| VectorReceiver
    VectorReceiver -->|"privacy + cluster + batch"| CH
    VMAgent -->|"remote write"| VMSingle
    VMAlert -->|"PromQL"| VMSingle

    VMSingle --> Grafana
    VLogs --> Grafana
    VT --> Grafana
    CH --> Grafana
    Pyro --> Grafana

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
    classDef metric fill:#ffe8cc,color:#111,stroke:#e8590c;
    classDef log fill:#d3f9d8,color:#111,stroke:#2f9e44;
    classDef trace fill:#c5f6fa,color:#111,stroke:#0c8599;
    classDef profile fill:#f3d9fa,color:#111,stroke:#9c36b5;
    classDef collector fill:#e0f2fe,color:#0c4a6e,stroke:#1971c2;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    class Services service;
    class Workers worker;
    class Receiver,VectorReceiver,Processors collector;
    class VMAgent,VMSingle metric;
    class Vector,VLogs log;
    class VT trace;
    class CH data;
    class Pyro profile;
    class Sloth,VMAlert,VMAM,Grafana platform;
    class Edge edge;
    class Infra external;
```

```mermaid
graph LR
    subgraph Legend["Observability diagram legend"]
        Edge["Edge / gateway"]:::edge
        Service["Go service"]:::service
        Worker["Worker"]:::worker
        Collector["Collector / processor"]:::collector
        Metric["Metrics path"]:::metric
        Log["Logs path"]:::log
        Trace["Traces path"]:::trace
        Profile["Profiles path"]:::profile
        Platform["Control / query plane"]:::platform
        External["External / non-SDK workload"]:::external
        Data["Multi-signal store"]:::data
    end

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
    classDef metric fill:#ffe8cc,color:#111,stroke:#e8590c;
    classDef log fill:#d3f9d8,color:#111,stroke:#2f9e44;
    classDef trace fill:#c5f6fa,color:#111,stroke:#0c8599;
    classDef profile fill:#f3d9fa,color:#111,stroke:#9c36b5;
    classDef collector fill:#e0f2fe,color:#0c4a6e,stroke:#1971c2;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
```

## Inside one ClickHouse replica

The engine layers (access, query processing, storage, orthogonal components) of
one replica, its disks and RustFS cold tier, and the peer replicas and Keeper it
replicates through. Explained in
[ClickHouse internals ch. 01 § Inside one replica](../../observability/clickhouse/internals/01-architecture.md#inside-one-replica--the-engines-layers).

[![Engine layers of one ClickHouse replica, its disks, RustFS cold tier, peers and Keeper](clickhouse-engine.svg)](clickhouse-engine.svg)
Source: [`clickhouse-engine.drawio`](clickhouse-engine.drawio) · [PNG](img/clickhouse-engine.png)
