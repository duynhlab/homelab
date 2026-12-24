# PostgreSQL Clusters

## Cluster Summary

| Cluster | Operator | Namespace | Instances | Replication | Pooler | Pooler Endpoint | Direct Endpoint |
|---------|----------|-----------|-----------|-------------|--------|-----------------|-----------------|
| **platform-db** | CloudNativePG | platform | 3 (1 Primary + 1 Sync + 1 Async Replica) | Sync (ANY 1) | PgBouncer (`platform-db-pooler-rw`, ADR-026) | `platform-db-pooler-rw.platform.svc:5432` | `platform-db-rw.platform.svc:5432` |
| **product-db** | CloudNativePG | product | 3 (1 Primary + 1 Sync + 1 Async Replica) | Sync (ANY 1) | PgDog (`pgdog-product`) | `pgdog-product.product.svc:6432` | `product-db-rw.product.svc:5432` |
| **product-db-replica** | CloudNativePG | product | 1 (Designated Primary; 3 on promotion) | WAL recovery from object store | — | — | `product-db-replica-rw.product.svc:5432` |

---

## Detailed Cluster Documentation

For detailed architecture, configuration, and components of each cluster, please refer to their respective directories:

- **[platform-db](platform-db/)**: Consolidated CNPG cluster hosting User,
  Notification, Shipping, Review, Keycloak, and Temporal databases. It has
  three-instance HA with a CNPG PgBouncer pooler, Barman backup, and monitoring;
  Temporal and Keycloak connect directly to `platform-db-rw`.
- **[product-db](product-db/)**: Consolidated CNPG cluster hosting Product,
  Cart, Order, Checkout, Inventory, and Payment databases. It has a PgDog
  pooler, backup, and monitoring; the payment app connects directly over TLS.
- **[product-db-replica](product-db-replica/)**: DR replica cluster; continuously recovers from product-db WAL archive. Promotable to standalone primary. Deployed via Flux **`configs/databases-cnpg-dr`** (`databases-cnpg-dr-local` depends on `databases-local` and `apps-local`, so it is the last wave).

### DR replica troubleshooting

See **[PostgreSQL DRP](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/disaster-recovery/)** for the
recovery decision flow and DR promotion controls, and
**[HA and DR Architecture Deep-Dive](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/disaster-recovery/)**
for CNPG recovery internals.

---

## Connection Pooler Comparison

**PgBouncer** (`platform-db-pooler-rw`) and **PgDog** (`pgdog-product`) are the deployed poolers.

| Feature | PgBouncer | PgDog |
|---------|-----------|-------|
| **Architecture** | Single-threaded (C) | Multi-threaded (Rust) |
| **Deployment** | CNPG `Pooler` CR | Helm chart |
| **Read/Write Splitting** | No (pilot: `type: rw`) | Yes (configurable) |
| **Load Balancing** | No | Yes |
| **Multi-Database** | Limited | Yes |
| **Sharding** | No | Production-grade |
| **Monitoring** | PodMonitor | OpenMetrics + Admin DB |
| **SSL Requirement** | Required | Optional |

---

## Explore Internal Cluster PostgreSQL

This section uses **product-db** as a learning vehicle to understand PostgreSQL internals. The same concepts apply whether PostgreSQL runs on Kubernetes (CloudNativePG) or VMs (EC2).

### product-db Topology (Current Configuration)

| Component | Endpoint | Port | Role |
|-----------|----------|------|------|
| **PgDog Pooler** | `pgdog-product.product.svc.cluster.local` | 6432 | Connection pooling, R/W splitting (product, cart, order, payment) |
| **CNPG RW Service** | `product-db-rw.product.svc.cluster.local` | 5432 | Write queries (auto-routes to primary) |
| **CNPG R Service** | `product-db-r.product.svc.cluster.local` | 5432 | Read queries (load-balanced replicas) |
| **CNPG RO Service** | `product-db-ro.product.svc.cluster.local` | 5432 | Read-only (any instance) |
| **Cluster** | 3 instances | - | 1 Primary + 1 Sync Replica + 1 Async Replica |

```mermaid
flowchart LR
    subgraph App["Application Layer"]
        Driver["Go Driver - database/sql"]
    end

    subgraph Pooler["Connection Pooler"]
        PgDog{{"🟣 PgDog<br/>pgdog-product:6432"}}
    end

    subgraph CNPG["CloudNativePG Services"]
        RW["product-db-rw:5432"]
        R["product-db-r:5432"]
    end

    subgraph Cluster["product-db Cluster"]
        Primary[("🔴 Primary")]
        Replica1[("🟢 Replica 1")]
        Replica2[("🟢 Replica 2")]
    end

    Driver --> PgDog
    PgDog --> RW
    PgDog -->|"read routing"| R
    RW --> Primary
    R --> Replica1
    R --> Replica2
    Primary -->|"sync WAL streaming"| Replica1
    Primary -->|"async WAL streaming"| Replica2
    
    style Primary fill:#E53935,color:#fff
    style Replica1 fill:#66BB6A
    style Replica2 fill:#66BB6A
    style PgDog fill:#7E57C2,color:#fff
```

### INSERT/UPDATE in 10 Steps (Preview)

When a Product Service calls `INSERT INTO products (name, price) VALUES ('Widget', 99.99)`:

| Step | Component | What Happens |
|------|-----------|--------------|
| 1 | **Go Driver** | Sends SQL over TCP to PgDog |
| 2 | **PgDog** | Picks a pooled connection, forwards to `product-db-rw` |
| 3 | **Backend Process** | PostgreSQL spawns/reuses a backend process for this connection |
| 4 | **Parser** | Validates SQL syntax, builds parse tree |
| 5 | **Planner** | Creates execution plan (trivial for INSERT) |
| 6 | **Executor** | Begins transaction, acquires locks |
| 7 | **MVCC** | Assigns `xmin` (transaction ID), creates new tuple version |
| 8 | **Buffer Manager** | Loads target heap page into **Shared Buffers**, marks dirty |
| 9 | **WAL Writer** | Writes change to **WAL Buffers**, then to WAL segment on disk |
| 10 | **Commit** | `fsync` WAL to disk, return success to client |

**After commit (async):**
- **Background Writer**: Gradually flushes dirty pages from Shared Buffers to data files
- **Checkpointer**: Periodically forces all dirty pages to disk (recovery point)
- **WAL Sender**: Ships WAL to replicas for replay

### Deep Dive Documentation

For vendor-neutral explanations of the PostgreSQL engine, see the
**[PostgreSQL internals learning path](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/internals/)**.

Topics covered:
- Backend processes, shared memory, and connection lifecycle
- Storage pages, WAL, checkpoints, and crash recovery
- MVCC, tuple visibility, locking, vacuum, and bloat
- Query planning and execution
- Physical and logical replication

CloudNativePG behavior and this repository's deployed topology remain in the
[database platform docs](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/), not in the
internals path.

---

## Related Documentation

- **Database Architecture Overview**: [databases/postgresql/architecture](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/architecture/)
- **Pooler inventory**: [databases/postgresql/poolers](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/poolers/)
- **Monitoring Setup**: [observability/metrics](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/)
- **Replication and slots**: [databases/postgresql/internals/12-replication-and-slots](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/internals/12-replication-and-slots/)
