---
type: diagrams
summary: "Diagrams show PostgreSQL client connections, backup and recovery paths and data flow into analytics."
---

# Database architecture diagrams

How clients reach PostgreSQL, how backups and recovery flow, and how commerce
data reaches analytics.

[Architecture index](../README.md)

## Connection and recovery paths

Which pooler or direct host each client uses, who manages the clusters, and how
WAL and backups reach the DR replica. Explained in
[`databases/architecture.md` § Current topology](../../databases/architecture.md#current-topology).

[![Database clients, poolers, CNPG clusters, backups to RustFS and the DR replica](topology.svg)](topology.svg)
Source: [`topology.drawio`](topology.drawio) · [PNG](img/topology.png)

## Commerce CDC path

How a committed order, checkout or payment row travels product-db → CDC pooler →
PeerDB → RustFS staging → ClickHouse → analytics-service, and which
control-plane pieces (Temporal, the PeerDB catalog) run it. Explained in
[`databases/cdc/README.md` § Architecture](../../databases/cdc/README.md#architecture).

[![Commerce CDC from product-db through the CDC pooler and PeerDB to ClickHouse and analytics-service](cdc.svg)](cdc.svg)
Source: [`cdc.drawio`](cdc.drawio) · [PNG](img/cdc.png)
