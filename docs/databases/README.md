---
summary: "The database index connects PostgreSQL lessons with deployed cluster design and recovery procedures."
---

# Databases

CloudNativePG manages PostgreSQL for the platform and commerce workloads.

## Choose a path

### Learn PostgreSQL

| Task | Start here |
|---|---|
| Study internals on deployed CNPG clusters | [14 chapters with a read-only lab each](./fundamentals/README.md) ([#1137](https://github.com/duynhlab/homelab/issues/1137)) |

### Understand this homelab

Follow this order after the relevant fundamentals chapter. Configuration claims
are checked against Git at `d421daf3` (2026-10-06); they are not a fresh live-cluster
audit. Historical lab/drill records retain the versions they actually measured.

| Order | Question | Canonical guide |
|---|---|---|
| 1 | What runs, and where do applications connect? | [Architecture](./architecture.md) |
| 2 | How does CNPG bootstrap, reconcile and handle failure? | [CloudNativePG](./cloudnativepg.md) |
| 3 | What limits concurrency, storage and recovery headroom? | [Storage and capacity](./storage-and-capacity.md) |
| 4 | Which connections, identities and privileges are allowed? | [Security and access](./security-and-access.md), then [role management](./declarative-role-management.md) |
| 5 | What changes when connections are pooled? | [Poolers](./poolers.md) |
| 6 | What must survive to recover data? | [Backup policy](./backup-policy.md), [DR](./disaster-recovery.md), then [targets and evidence](./reliability-targets.md) |
| 7 | How do we diagnose and change the platform? | [Troubleshooting](./observability-and-troubleshooting.md), then [maintenance](./runbooks/maintenance-and-upgrades.md) |
| 8 | How does data leave for analytics? | [Commerce CDC (PeerDB)](./cdc/README.md) |
| 9 | Which extensions are installed or allowed? | [Extensions](./extensions.md) |
| 10 | Which roles own, migrate and serve data on both clusters? | [Authorization](./authorization.md) (RFC-0029, ADR-088) |
| 11 | Where can I inspect per-execution events and server-side percentiles? | [pg_stat_ch and ClickHouse](../observability/metrics/postgresql/query-telemetry.md) |

### Operate and recover

| Need | Start here |
|---|---|
| Database is unavailable; cause unknown | [Emergency recovery](./runbooks/emergency-recovery.md) |
| Restart, upgrade, scale, expand storage or maintain a node | [Maintenance and upgrades](./runbooks/maintenance-and-upgrades.md) |
| Restore a backup or prove recovery | [Backup/restore](./runbooks/backup-restore.md), then [drills](./runbooks/restore-and-failover-drills.md) |
| Login breaks after a credential change | [Pooler operations](./runbooks/pooler-operations.md), then the owning [rotation runbook](./runbooks/README.md) |
| Assess remaining platform risks | [Review findings and follow-ups](./reference/platform-review.md) |
| Add a service database or bootstrap a DR replica | [Database runbooks](./runbooks/README.md) |
| Check measured RTO and data convergence | [GameDay drills](../proposals/rfc/RFC-0021/gameday.md) |

### Reference and history

| Task | Reference |
|---|---|
| Compare operators and backup tools or study retired Zalando procedures | [Database reference](./reference/README.md) |
| Review planned direct migration, pooled consumers, verified TLS and workload attribution | [RFC-0029](../proposals/rfc/RFC-0029/) for the plan and [architecture](./architecture.md) for current routing |
| Assess independent failure domains | [Cross-region DR roadmap](./cross-region-dr.md) (**planned**, not deployed) |
| Find a design decision | [RFCs and ADRs](../proposals/README.md) |

## Database inventory

| Item | Current state |
|---|---|
| **Operator** | CloudNativePG 1.30.1 |
| **PostgreSQL** | 18.6 |
| **Operational clusters** | `platform-db`, `product-db` |
| **DR cluster** | `product-db-replica` — one instance, co-located recovery copy |
| **Poolers** | CNPG PgBouncer for `platform-db`; PgDog for `product-db`; a session-mode CNPG PgBouncer for CDC (`product-db-pooler-cdc`) |
| **CDC** | PeerDB mirrors `order`, `checkout`, `payment` into ClickHouse — [Commerce CDC](./cdc/README.md) |
| **Backup** | Barman Cloud plugin to RustFS-compatible object storage |
| **Historical operator** | Zalando Postgres Operator — reference only, not deployed |

## References

- [PostgreSQL documentation](https://www.postgresql.org/docs/current/)
- [CloudNativePG 1.30 documentation](https://cloudnative-pg.io/docs/1.30/)
- [PgDog documentation](https://docs.pgdog.dev/)
