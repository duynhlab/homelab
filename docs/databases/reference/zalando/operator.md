---
summary: "The archived operator reference explains how Zalando managed PostgreSQL clusters on Kubernetes."
---

# Zalando Postgres Operator deep dive

> **Historical / reference.** The platform migrated all Postgres from the
> Zalando operator to [CloudNativePG](../../cloudnativepg.md). Zalando is no longer deployed
> here — this doc is kept for learning.

The Zalando Postgres Operator is the Patroni/Spilo-based operator that was used for
`auth-db` and `supporting-shared-db`. This document focuses on what Zalando is
good at, how it worked here, why it remains useful for study, and where it is
less production-forward than CloudNativePG for newer workloads.

## Historical Homelab Usage

| Cluster | Namespace | Purpose |
|---------|-----------|---------|
| `auth-db` | `auth` | 3-node auth database cluster with Patroni HA and PgBouncer |
| `supporting-shared-db` | `user` | Former shared cluster for user, notification, shipping, and review |

The last recorded operator chart version was `v1.15.1`; no Zalando controller
or operand is deployed now.

## What Zalando Is Optimized For

Zalando is strongest when you want the mature Patroni and Spilo operating
model:

- Patroni HA inside every database pod.
- WAL-G backups built into the Spilo image.
- PgBouncer connection pooler managed by the operator.
- Auto-generated database user secrets.
- Cross-namespace secret support.
- `preparedDatabases` for role/schema/extension bootstrap (removed in this
  homelab — it conflicts with cross-namespace `namespace.username` owners; see
  [reference/zalando/prepared-databases.md](./prepared-databases.md)).
- Optional Postgres Operator UI.
- In-place major version upgrade workflows through Spilo scripts.

## Control Plane Architecture

```mermaid
flowchart TB
  cr["postgresql CR"]
  op["Zalando operator"]
  sts["StatefulSet"]
  podA["Spilo pod"]
  podB["Spilo replica pod"]
  patroniA["Patroni"]
  patroniB["Patroni"]
  pgA["PostgreSQL leader"]
  pgB["PostgreSQL standby"]
  dcs["DCS via Kubernetes Endpoints"]
  walg["WAL-G"]

  cr --> op
  op --> sts
  sts --> podA
  sts --> podB
  podA --> patroniA
  podB --> patroniB
  patroniA --> pgA
  patroniB --> pgB
  patroniA <--> dcs
  patroniB <--> dcs
  pgA -->|"streaming WAL"| pgB
  pgA --> walg
```

The operator creates and updates Kubernetes resources, but Patroni owns the HA
decision inside the pods. This is the key difference from CloudNativePG.

## Kubernetes Resource Model

| Resource or field | Purpose |
|-------------------|---------|
| `postgresql.acid.zalan.do/v1` | Main cluster CR |
| `numberOfInstances` | Number of Patroni/Spilo pods in the local cluster |
| `databases` | Database-to-owner mapping |
| `users` | Database user and role flags |
| `preparedDatabases` | Optional schemas, roles, extensions, default privileges |
| `connectionPooler` | Operator-managed PgBouncer |
| `standby` | Separate standby-cluster feature |
| Operator configuration | Global settings such as WAL-G env, watched namespaces, pooler defaults |

## HA and Patroni

Patroni is the HA agent. It runs in every Spilo pod and coordinates leader
election through a distributed lock in the DCS.

```mermaid
sequenceDiagram
  participant Leader as Patroni leader
  participant DCS
  participant ReplicaA as Patroni replica A
  participant ReplicaB as Patroni replica B

  Leader--xDCS: Leader lock renewal stops
  Note over DCS: TTL expires
  ReplicaA->>DCS: Try acquire lock
  ReplicaB->>DCS: Try acquire lock
  DCS-->>ReplicaA: Lock acquired
  ReplicaA->>ReplicaA: Promote PostgreSQL
  ReplicaB->>ReplicaA: Follow new leader
```

This means a Zalando cluster can fail over even if the Zalando operator itself
is unavailable, as long as Patroni pods and the DCS are healthy.

## Backup and Restore

Zalando uses WAL-G through Spilo. In this repo, backup configuration is injected
through operator-level environment configuration and per-namespace secrets.

Typical production pattern:

```yaml
spec:
  env:
    - name: WALG_S3_PREFIX
      value: s3://pg-backups-zalando/auth-db/
    - name: AWS_ENDPOINT
      value: http://rustfs-svc.rustfs.svc.cluster.local:9000
```

Zalando backup strengths:

- WAL-G is built into Spilo.
- Cron-style backup scheduling is familiar.
- Restore and clone workflows are well-known in Patroni/Spilo environments.
- Logical backup can also be enabled for migration or selective recovery.

Production watch-outs:

- Ensure WAL-G env and secrets are consistent across namespaces.
- Test physical restore, not just backup creation.
- Keep object-store credentials least-privilege in production.
- Do not use logical backups as a replacement for PITR.

## Standby Clusters

Zalando has two different standby concepts that should not be mixed:

| Pattern | Field | Purpose |
|---------|-------|---------|
| Local HA standbys | `numberOfInstances: 3` | Patroni replicas inside the same cluster for automatic failover |
| Standby cluster | `spec.standby` | Separate cluster following another primary, used for DR or migration |

For `supporting-shared-db`, scaling `numberOfInstances` from 1 to 3 would add
local HA standbys. That is not the same as creating a separate standby cluster.
See [reference/zalando/ha-scaling.md](./ha-scaling.md).

## Connection Pooling

Zalando's operator-managed PgBouncer is one of its practical strengths:

```yaml
spec:
  connectionPooler:
    numberOfInstances: 3
    mode: transaction
    schema: pooler
    user: pooler
```

In this homelab:

- `auth-db` uses PgBouncer for auth-service traffic.
- `supporting-shared-db` uses PgBouncer for multiple supporting services.

## Secrets and Database Bootstrap

Zalando is convenient for application teams because it can auto-create user
secrets and distribute them across namespaces when configured.

This homelab used that feature for its former cross-namespace service ownership
patterns.
The trade-off is that features such as `preparedDatabases` can become subtle
when owner names use `namespace.username` format. See
[reference/zalando/prepared-databases.md](./prepared-databases.md).

### First-init fragility and the `ensure-databases` Job

The Zalando operator creates the databases listed under `spec.databases` **only
during a successful first-time init**. On a slow spilo cold boot the operator's
DB-connection retry window can expire before PostgreSQL is listening, leaving the
cluster in `PostgresClusterStatus: CreateFailed`; subsequent syncs bring up
Patroni and roles but never (re)create the databases, so application migrations
fail with `database "…" does not exist`. To make this deterministic, each Zalando
cluster dir ships an idempotent `ensure-databases` Job (`auth-db` → `auth`;
`supporting-shared-db` → `user`/`notification`/`shipping`/`review`) that connects
as the superuser and runs guarded `CREATE DATABASE … OWNER …` (Postgres has no
`IF NOT EXISTS` for databases). It runs in the `databases-local` wave and
self-heals on re-run. Keep the Job's (database → owner) list in sync with
`spec.databases`. See
`kubernetes/infra/configs/databases/clusters/auth-db/ensure-databases-job.yaml`
and
`kubernetes/infra/configs/databases/clusters/supporting-shared-db/ensure-databases-job.yaml`.

## In-Place Major Version Upgrades

Spilo includes upgrade scripts for in-place major PostgreSQL upgrades. This is
a meaningful advantage for teams that have large databases where clone-based
upgrades are too slow or costly.

Production guidance:

- Always test the upgrade on a clone first.
- Use a maintenance window.
- Verify backups before the upgrade.
- Confirm Patroni and application health after the upgrade.

## Strengths

- Mature Patroni HA model.
- Autonomous failover inside pods.
- WAL-G built into Spilo.
- Operator-managed PgBouncer.
- Auto-generated user secrets.
- Cross-namespace secret support.
- Optional operator UI.
- In-place major version upgrade scripts.

## Trade-Offs

- Spilo is heavier than a minimal PostgreSQL container.
- Spilo/runit often implies a less strict container security posture than CNPG.
- StatefulSet ordering and pod ordinals can complicate operations.
- No CNPG-style quorum-based failover safety.
- No native CNPG-style multi-cluster replica-cluster model.
- Backup and restore are powerful but less Kubernetes-native than CNPG plugin
  resources.

## Homelab Production Readiness

| Area | Current state | Production action |
|------|---------------|-------------------|
| `auth-db` HA | 3 nodes, Patroni HA | Good HA baseline, document accepted async RPO |
| `supporting-shared-db` HA | 1 node | Scale to 3 or migrate if production critical |
| Backup | WAL-G to RustFS | Test restore and split object-store credentials |
| Pooling | PgBouncer enabled | Keep, tune pool size and monitoring |
| Secrets | Cross-namespace convenience | Review ownership and rotation controls |

## References

- [Zalando Postgres Operator documentation](https://postgres-operator.readthedocs.io/en/latest/)
- [Zalando operator administrator guide](https://postgres-operator.readthedocs.io/en/latest/administrator/)
- [Patroni documentation](https://patroni.readthedocs.io/en/latest/)
- [Spilo image repository](https://github.com/zalando/spilo)
