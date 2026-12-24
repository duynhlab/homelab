---
summary: "Start here when a database is down."
---

# Emergency Recovery

Child playbook of the [PostgreSQL Disaster Recovery Plan](../disaster-recovery.md). When a
database is down or producing bad data, **start on this page.** It triages the
symptom, routes you to the right recovery path, and chains the procedures the DRP
and deep dives describe — it does not replace them. The rehearsed version of every
step here lives in [restore and failover drills](./restore-and-failover-drills.md); a real
incident is a drill you did not get to schedule.

> First action, always: **declare the incident** and name an incident commander
> (IC) and database recovery owner (per [disaster-recovery.md ownership](../disaster-recovery.md#ownership)).
> Recovery decisions are the IC's go/no-go, not the first responder's.

## 0. Triage (first 5 minutes)

```bash
# What is actually broken?
kubectl get cluster,backup,scheduledbackup -n product
kubectl get postgresql -A
kubectl cnpg status product-db -n product            # if the plugin is installed
kubectl get pods -n product -l cnpg.io/cluster=product-db
```

Answer one question: **is this an availability problem (something is down) or an
integrity problem (the data is wrong)?** That single distinction picks your path —
HA failover and DR promotion **replicate** a bad write; only PITR undoes it.

## Decision tree

Mirrors [disaster-recovery.md → Recovery Decision Flow](../disaster-recovery.md#recovery-decision-flow).

```mermaid
flowchart TB
  start["Database incident"]
  bad["Bad data / corruption\n(DROP, bad migration)?"]
  primaryDown["Primary pod/node down\nbut cluster intact?"]
  clusterLost["Whole product-db cluster\nlost?"]
  storeLost["RustFS / object store\nlost?"]

  start --> bad
  bad -->|"yes"| s3["Scenario 3: PITR"]
  bad -->|"no"| primaryDown
  primaryDown -->|"yes"| s1["Scenario 1: HA failover"]
  primaryDown -->|"no"| clusterLost
  clusterLost -->|"yes, DR replica ok"| s2["Scenario 2: Promote DR replica"]
  clusterLost -->|"yes, DR also gone"| s4["Scenario 4: Bootstrap from object store"]
  clusterLost -->|"no"| storeLost
  storeLost -->|"yes"| s5["Scenario 5: Object-store loss"]
```

## Scenario 1 — primary pod/node down, cluster intact

**Symptom:** one instance (often the primary) is down; replicas are healthy.
**Path:** CNPG fails over automatically (sync quorum `ANY 1` makes acknowledged
commits RPO-0). Usually nothing to do but watch.

```bash
kubectl cnpg status product-db -n product            # new primary should appear, 3/3 ready
```

If it does not self-heal, force a planned switchover to a healthy replica:

```bash
# `switchover` is NOT a plugin command — `promote` is, and it names the instance.
kubectl cnpg promote product-db product-db-2 -n product
```

Then confirm PgDog routes to the new primary and the app reconnects.

## Scenario 2 — whole `product-db` cluster lost, DR replica healthy

**Symptom:** the primary cluster is gone/frozen but `product-db-replica` is alive and
replaying. **Path:** DR promotion. RPO ≤ `archive_timeout` (5 min).

**Go/no-go (IC approval required):**
- Primary cluster is confirmed down or intentionally frozen — no split-brain risk.
- DR replica replay point is within the incident RPO.

Promote (the replica cluster stops recovery and becomes read-write). **Flux owns
this manifest** — a live `kubectl edit` is reverted on the next reconcile, so
either commit the change to Git and let Flux apply it, or, if Git is unreachable
mid-incident, suspend the owning Kustomization first and reconcile the commit
afterwards:

```bash
flux suspend kustomization databases-cnpg-dr-local -n flux-system   # only if editing live
```
```yaml
# product-db-replica manifest — committed to Git, or applied after the suspend above
spec:
  replica:
    enabled: false      # changed from true → triggers promotion
```

Promotion is **one-way**: turning the cluster back into a replica means deleting
it and re-bootstrapping from the then-current primary.

```bash
kubectl cnpg status product-db-replica -n product    # expect: Primary, accepting connections
```

Cut PgDog over and smoke test — same rule; Flux applies the host change on
reconcile (see [pooler-operations.md](pooler-operations.md)). PgDog and
`migrate` verify the primary against `homelab-ca` (`verify-full`);
`product-db-replica` serves `product-db-replica-server-tls` from the same CA and
carries product-db's `pg_hba`, so only the host name changes:

```yaml
# pgdog-product HelmRelease (product tier DR promotion)
host: product-db-replica-rw.product.svc.cluster.local
```
```bash
flux reconcile helmrelease pgdog-product -n product
```

Detailed sequence: [disaster-recovery.md → DR promotion outline](../disaster-recovery.md#dr-promotion-outline).

## Scenario 3 — bad data / corruption (DROP, bad migration)

**Symptom:** data is wrong, not missing infrastructure. **Do not fail over or
promote** — the bad WAL has already reached every standby. **Path:** PITR restore
to a **new** cluster, targeting a timestamp just before the change.

```yaml
bootstrap:
  recovery:
    source: product-db-backup
    recoveryTarget:
      targetTime: "2026-06-19 02:55:00+00"   # just before the bad change
```
```bash
kubectl apply -f kubernetes/infra/configs/databases/clusters/product-db/restore-cluster-example.yaml
kubectl get cluster -n product -w
```

Validate schema + row counts on the restored cluster, then decide cut-over vs
selective data extraction with the IC. Full steps:
[backup-restore.md → Point-in-time recovery](./backup-restore.md#point-in-time-recovery).

## Scenario 4 — total loss (primary + DR replica gone)

**Symptom:** both clusters are gone, but the object store survives. **Path:**
bootstrap a fresh cluster directly from `s3://pg-backups-cnpg/product-db/` (latest
base backup + WAL replay). Same `restore-cluster-example.yaml` as Scenario 3 with
**no** `recoveryTarget` (recover to the end of the archive). RPO = last archived WAL.

```bash
kubectl apply -f kubernetes/infra/configs/databases/clusters/product-db/restore-cluster-example.yaml
kubectl get cluster -n product -w
```

Because the DR replica is also gone, plan to re-establish a new DR replica after
the primary is back (re-apply `product-db-replica`).

## Scenario 5 — RustFS / object store lost

**Symptom:** RustFS is unreachable; `PostgresBackupFailed` / `PostgresBackupTooOld`
firing. **The running primary keeps serving** — this is not an outage yet, but the
recovery story is degraded:

- **Keep the live primary running.** Do not promote or restore — there is nothing
  to restore *from* until the store is back.
- WAL cannot archive → archive backlog grows on the primary's disk. Watch disk
  pressure; a full PGDATA volume *will* take the primary down.
- New base backups and DR replica recovery are blocked until RustFS returns.

Restore RustFS first, confirm `ContinuousArchiving=True` recovers and the backlog
drains, then take a fresh on-demand backup:

```bash
kubectl cnpg backup product-db -n product \
  --method plugin --plugin-name barman-cloud.cloudnative-pg.io
```

This scenario is why co-located RustFS is the single biggest DR gap — see
[planned cross-region DR](../cross-region-dr.md).

## Escalation & communication

- IC owns the timeline, comms, and every go/no-go.
- Security owner reviews object-store/secret access used during recovery.
- Change approver signs off on write-path cut-over (Scenario 2/4).

## After recovery — capture evidence

Recovery is not done until it is recorded. Fill in the
[drill evidence log](./restore-and-failover-drills.md#evidence-log-template)
and the [disaster-recovery.md evidence checklist](../disaster-recovery.md#compliance-and-evidence-checklist):
incident ID, timestamps, backup ID, recovery target, validation output, measured
RTO/RPO, and follow-ups. Feed gaps back into the [drill schedule](./restore-and-failover-drills.md#drill-calendar).

## References

- [disaster-recovery.md](../disaster-recovery.md) — parent DRP, decision flow, ownership, evidence checklist.
- [Restore and failover drills](./restore-and-failover-drills.md) — rehearsed versions of these procedures.
- [Backup and restore](./backup-restore.md) — full backup/restore runbook.
