# PostgreSQL / CNPG

The highest-stakes domain. Availability and integrity incidents diverge, and
the wrong recovery replicates a bad write.

## Authoritative docs

- Symptom → metric → SQL → runbook: [databases/observability-and-troubleshooting.md](https://knowledge-base.duyne.workers.dev/guides/databases/observability-and-troubleshooting/).
- **Start here when it's down**: [emergency-recovery.md](https://knowledge-base.duyne.workers.dev/guides/databases/runbooks/emergency-recovery/).
- Procedural runbooks (backup, pooler, rotation, DR bootstrap, maintenance):
  [databases/runbooks/README.md](https://knowledge-base.duyne.workers.dev/guides/databases/runbooks/).
- Per-alert CNPG/PgDog: [postgresql runbooks](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/postgresql/).
- Plan regression ("10× slower — what plan ran?"):
  [plan-regression-investigation.md](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/postgresql/plan-regression-investigation/).

## Manifests

- `kubernetes/infra/configs/databases/` (CNPG `Cluster`s: `platform-db`,
  `product-db`, DR `product-db-replica`; PgDog; Barman).

## Diagnose (read-only first)

```bash
kubectl get cluster,backup,scheduledbackup -n <ns>
kubectl cnpg status <cluster> -n <ns>        # health, replication, backup
kubectl get pods -n <ns> -l cnpg.io/cluster=<cluster>
make db-isolation                            # pg_hba isolation sweep
```

Interactive SQL only with the bounded session header from
[triage-and-safety § PostgreSQL session header](../triage-and-safety.md#postgresql-interactive-session-header).
Distinguish pool saturation vs lock contention vs I/O vs CPU vs maintenance
debt using the evidence table in the troubleshooting guide — do not start with
failover or `max_connections`.

## The one decision that matters

**Availability** (something is down) or **integrity** (the data is wrong)?

- Availability → HA failover / DR promotion (CNPG usually self-heals; sync
  quorum `ANY 1` makes acknowledged commits RPO-0).
- Integrity → **do not fail over or promote** — the bad WAL already reached
  every standby. Only **PITR** to a new cluster undoes it.

## Boundary

Failover, promotion, PITR, and live `Cluster` edits are **incident-only, IC
go/no-go** ([triage-and-safety](../triage-and-safety.md#approval-gates)). The
manifests are Flux-owned: commit, or `flux suspend` the DR Kustomization before
a live edit and reconcile the commit after.

## Known traps

Verified against the repo on 2026-10-29. Each line points at the doc that
owns the detail.

- Keep Cluster `enablePodMonitor: false`: `cnpg_io_cluster` comes only from the repo PodMonitor, and a custom query named like a built-in shadows it — [built-in metrics § Operations](https://knowledge-base.duyne.workers.dev/guides/observability/metrics/postgresql/builtin-metrics/#operations).
- A verify-full PgBouncer Pooler needs `clientTLSSecret` with the pooler SAN — [poolers § TLS](https://knowledge-base.duyne.workers.dev/guides/databases/poolers/#tls).
- pg_stat_ch sends LZ4 and decodes ZSTD responses since v0.4.1, rollup views need `SQL SECURITY DEFINER`, and rejected inserts are lost silently — [query telemetry](https://knowledge-base.duyne.workers.dev/guides/observability/metrics/postgresql/query-telemetry/#why-the-pieces-are-shaped-this-way).
- `CNPGWALArchiveFailing` pages about 5 min after archiving stops; check `pg_wal` space first — [runbook § Meaning](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/postgresql/CNPGWALArchiveFailing/#meaning).
