# ClickHouse Kind audit, 2026-09-10

This audit proves the deployed ClickHouse learning and runbook claims against a
real four-node Kind cluster, while keeping every experiment isolated and
recoverable.

## Quick facts

| Fact | Value |
|---|---|
| **Result** | Pass, with three follow-up gaps documented below |
| **Repository base** | `1b5a56673c882b724e32f5c0fbe4fb0254196cfa` |
| **Cluster** | Kind `homelab`; Kubernetes server `v1.34.3`; four Ready nodes |
| **GitOps gate** | 30/30 Flux Kustomizations `Ready=True`; 30/30 observed generations current |
| **ClickHouse** | `26.7.6.57`; one shard, three Ready replicas |
| **Keeper** | Three Ready members; exactly one leader and two synced followers |
| **Collector** | OpenTelemetry Collector Contrib `0.159.0` |
| **Operator** | Altinity ClickHouse Operator and metrics exporter `0.27.3` |
| **Traffic gates** | Seed 8/8; saga 9/9 assertions; smoke 50/50 assertions |
| **Audit scope** | rollout, schema, replication, parts, merges, TTL, cold tier, metrics, alerts, runbooks |

## Scope and safety

The cluster used an isolated kubeconfig. The workstation's pre-existing
`stag` context was not changed. Runtime mutations were limited to a
`doc_audit` database on one ClickHouse replica and a PostgreSQL temporary table
inside a rolled-back transaction. A trap re-enabled merges and dropped the
ClickHouse database on success or failure.

The audit did not induce replica loss, Keeper quorum loss, disk exhaustion,
RustFS failure, read-only state, or replicated data loss. Those failure modes
have too much blast radius merely to improve an evidence label.

## Rollout evidence

`make up` created the Kind nodes, local registry, OCI artifact, and controllers.
The OpenTofu phase then revealed that its provider uses the literal default
`~/.kube/config` rather than the active `KUBECONFIG`. The audit resumed with an
explicit variable:

```bash
KUBECONFIG=/tmp/<audit>/config \
TF_VAR_kubeconfig_path=/tmp/<audit>/config \
make flux-up
```

After reconciliation:

- 30 Flux Kustomizations were Ready, with no stale observed generation.
- All three ClickHouse and all three Keeper StatefulSet replicas were Ready.
- The schema bootstrap Job was Complete before the tracing wave released.
- `platform-db`, `product-db`, and `product-db-replica` were each 3/3 Ready.
- All four Kind nodes were Ready.

The explicit variable is an audit workaround, not a committed platform change.
The bootstrap helper should propagate an isolated kubeconfig in a separate
change.

## Runtime configuration

Every ClickHouse replica returned the same MergeTree settings:

| Setting | Live value | Changed from default |
|---|---:|---|
| `parts_to_delay_insert` | 1,000 | no |
| `parts_to_throw_insert` | 3,000 | no |
| `max_parts_in_total` | 100,000 | no |
| `max_delay_to_insert` | 1 second | no |
| `merge_with_ttl_timeout` | 14,400 seconds | no |
| `max_number_of_merges_with_ttl_in_pool` | 2 | no |

This disproves the old runbook claim that the throw guard defaults to 300. The
platform's 300-part alert is an early warning: one third of the delay guard and
one tenth of the rejection guard.

The `otel` database existed on all three replicas with the expected deployed
objects:

- `otel_logs` and `otel_traces`: `ReplicatedMergeTree`, `hot_cold` policy.
- `otel_traces_trace_id_ts`: `ReplicatedMergeTree`, default policy.
- The trace-id materialized view.

After seeding 8/8 domains and running the saga/smoke traffic, every replica
converged on 225 log rows and 7,596 trace-span rows. The newest timestamps were
identical across replicas at the evidence point. These are audit counts, not
capacity or retention targets.

Every `system.replicas` row was writable, had a live Keeper session, zero queue,
zero absolute delay, and zero lost parts at the audit point.

## Parts and merge drill

The drill stopped merges only for `doc_audit.merge_lab`, inserted eight bounded
blocks, observed eight active parts, then re-enabled merges. Background work
reduced the table to one active part containing all eight rows without
`OPTIMIZE FINAL`.

The preceding 24 hours of `system.part_log` contained 13,438 `MergeParts`
events, zero failures, and a maximum recorded `peak_memory_usage` of
174.96 MiB. That live value replaces an unverified memory estimate from the
source note; it remains a point-in-time observation, not a sizing limit.

After seeded application traffic, the exporter reported 62–86 active parts per
replica and the server endpoint reported five parts in the hottest partition.
Neither alert predicate was true.

## TTL and cold-tier drills

Two independent tables separated delete and move behaviour:

1. `doc_audit.ttl_lab` used a one-second DELETE TTL and
   `ttl_only_drop_parts=1`. Materializing TTL reduced two expired rows to zero.
2. `doc_audit.cold_lab` used the deployed `hot_cold` storage policy. Its expired
   move expression changed the active part from `default` to `s3_cache`; the
   row remained queryable. The policy mapped `hot` to `default` and `cold` to
   `s3_cache`.

The first cold-tier attempt queried immediately before the background move was
visible. Repeating it with TTL metadata and a bounded wait observed the move at
the first post-materialization check. This is why an operator should check both
TTL metadata and part location instead of declaring failure from one instant.

The drill database was absent after cleanup.

## Alert evidence

VMAlert loaded exactly 22 rules in `observability-clickhouse`. Every rule
reported `health=ok`, no `lastError`, and `inactive` on the healthy cluster.
Alertmanager contained no active ClickHouse alerts. All 22 `runbook_url`
targets existed and each file title matched its alert name.

| Alert | Level | Evidence |
|---|---|---|
| `ClickHouseReplicaUnreachable` | `live-signal` | 21 fetch series: 3 hosts × 7 types, all zero |
| `ClickHouseAllReplicasUnreachable` | `live-signal` | Same three-host input proves the ratio cardinality |
| `ClickHouseOperatorDown` | `live-signal` | Two operator target series, both `up=1` |
| `ClickHouseServerNotScraped` | `live-signal` | Three server targets, all `up=1` |
| `ClickHouseDiskAlmostFull` | `live-signal` | Three `default`-disk ratios, each about 59% free |
| `ClickHouseDiskCritical` | `live-signal` | Same label-compatible disk ratio |
| `ClickHouseTooManyParts` | `live-signal` | Three exporter series, 62–86 active parts |
| `ClickHouseTooManyPartsPerPartition` | `live-signal` | Three per-replica series, maximum five |
| `ClickHouseInsertsDelayed` | `live-signal` | Three zero-valued gauge series |
| `ClickHouseInsertsRejected` | `predicate-exercised` | Bounded table guard produced one rejection; full rate predicate returned the affected replica |
| `ClickHouseInsertsFailing` | `predicate-exercised` | Failed-insert counter advanced; full rate predicate returned the affected replica |
| `ClickHouseServerErrorsElevated` | `live-signal` | Three cumulative `_ALL` counters; threshold remained false |
| `ClickHouseS3Errors` | `live-signal` | Exact `_S3_ERROR` series existed for all replicas at zero |
| `ClickHouseOperatorReconcileErrors` | `live-signal` | One zero-valued operator series |
| `ClickHouseExporterUnhealthy` | `static-valid` | Exporter queue and sent counters existed, but both exact failure counters were absent before a failure |
| `ClickHouseZooKeeperExceptions` | `live-signal` | Three exact zero-valued ProfileEvent series |
| `ClickHouseKeeperNoLeader` | `live-signal` | Three leader series; exactly one value was one |
| `ClickHouseKeeperQuorumDegraded` | `live-signal` | Leader reported two synced followers |
| `ClickHouseReadonlyReplica` | `live-signal` | Three zero-valued per-replica series |
| `ClickHouseReplicationLag` | `live-signal` | Three per-replica series at zero seconds |
| `ClickHouseKeeperSessionLost` | `live-signal` | Three per-replica session gauges at one |
| `ClickHouseReplicatedDataLoss` | `live-signal` | Three exact zero-valued ProfileEvent series |

No rule is labelled `alert-observed`: the two safe predicates did not remain
true for their five-minute `for` windows, and dangerous failures were not
manufactured. `ClickHouseExporterUnhealthy` stays `static-valid` because a
healthy collector does not publish its two exact failure counters. Sibling
queue/sent series prove the exporter label, not the complete rule input.

## PostgreSQL adjacent audit

The deployed PostgreSQL runtime was `18.1`. A 1,000-row temporary table with a
composite `(customer_id, created_at DESC)` index produced the expected bounded
index scan and was rolled back. All three CNPG clusters stayed healthy.

The static alert-to-runbook audit found one missing deployed target,
`CNPGClusterHighReplicationLag`. A runbook was added because both generated
CNPG rule profiles still reference it. The underlying
`cnpg_pg_replication_lag` signal measures time since replay and can grow on an
idle standby, so the runbook treats byte lag and streaming state as the
authoritative impact evidence. Removing or replacing the generated source rule
belongs in a separate manifest change.

## Findings and follow-ups

| Priority | Finding | Disposition |
|---|---|---|
| P1 | Isolated `KUBECONFIG` is not propagated to the OpenTofu provider by `make up` | Follow-up in bootstrap scripts; audit used explicit `TF_VAR_kubeconfig_path` |
| P1 | `CNPGClusterHighReplicationLag` remains deployed although an older metrics doc says it was removed | Docs corrected and missing runbook added; runtime rule change deferred |
| P2 | k6 passed every assertion but could not write summaries because `scripts/k6/out/` did not exist | Evidence retained from stdout; output-directory fix deferred to test tooling |
| P2 | Collector failure counters are absent until first failure | Keep rule/runbook at `static-valid`; test only in a dedicated exporter-failure drill |

There was no P0 finding and no runtime manifest was changed in this documentation
worktree.

## Reproduction checklist

```bash
make validate
KUBECONFIG=/tmp/<audit>/config scripts/kind-seed.sh
KUBECONFIG=/tmp/<audit>/config make e2e-saga GATE=kind
KUBECONFIG=/tmp/<audit>/config make e2e-smoke GATE=kind
```

For database drills, use the bounded procedures in
[parts, merges, partitions, and TTL](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/parts-merges-and-ttl/) and
[PostgreSQL performance investigation](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/internals/14-monitoring-and-capacity/).
Do not copy the low insert guards to a real table.

## References

- [ClickHouse operations](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/operations/)
- [Parts, merges, partitions, and TTL](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/parts-merges-and-ttl/)
- [ClickHouse alert runbooks](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/)
- [Alert lifecycle and runbook engineering](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/alert-lifecycle-and-runbooks/)
- [Kind end-to-end audit](../operations/kind-e2e-audit.md)
