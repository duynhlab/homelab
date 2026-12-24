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

How Flux delivers the observability stack and what releases each wave. Explained
in
[`observability/README.md` § Deployment](../../observability/README.md#deployment).

[![Flux waves that deliver the observability stack](delivery.svg)](delivery.svg)
Source: [`delivery.drawio`](delivery.drawio) · [PNG](img/delivery.png)

## Inside one ClickHouse replica

The engine layers (access, query processing, storage, orthogonal components) of
one replica, its disks and RustFS cold tier, and the peer replicas and Keeper it
replicates through. Explained in
[ClickHouse internals ch. 01 § Inside one replica](../../observability/clickhouse/internals/01-architecture.md#inside-one-replica--the-engines-layers).

[![Engine layers of one ClickHouse replica, its disks, RustFS cold tier, peers and Keeper](clickhouse-engine.svg)](clickhouse-engine.svg)
Source: [`clickhouse-engine.drawio`](clickhouse-engine.drawio) · [PNG](img/clickhouse-engine.png)
