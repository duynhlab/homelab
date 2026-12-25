# CDC / analytics / cache

The commerce CDC pipeline (PeerDB → ClickHouse), the analytics read model it
feeds, and the Valkey cache.

## Authoritative docs

- Commerce CDC (components, operations, drills, alerts):
  [databases/postgresql/cdc/README.md](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/cdc/).
- Analytics read model + freshness: [services/api/analytics.md](https://knowledge-base.duyne.workers.dev/docs/services/api/analytics/),
  [databases/clickhouse/analytics/](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/analytics/).
- ClickHouse day-2 + alerts: [databases/clickhouse/operations.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/operations/),
  [clickhouse runbooks](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/).
- Cache (Cache-Aside, eviction): [databases/valkey/README.md](https://knowledge-base.duyne.workers.dev/docs/databases/valkey/),
  [databases/valkey/application-caching.md](https://knowledge-base.duyne.workers.dev/docs/databases/valkey/application-caching/);
  [valkey runbooks](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/).

## Manifests

- CDC: `kubernetes/infra/configs/cdc/` (PeerDB, CDC pooler, pg_cron heartbeats).
- ClickHouse: `kubernetes/infra/configs/clickhouse/` (the installation),
  `clickhouse-keeper/` (Keeper) and `clickhouse-schema/` (DDL bootstrap Job).

## Diagnose

```bash
scripts/analytics/cdc-source-check.sh      # publication, slot, pooler on the source
scripts/analytics/cdc-target-check.sh      # mirror + target ingestion
scripts/analytics-freshness-drill.sh       # end-to-end freshness
scripts/analytics/cdc-drills.sh
```

- Analytics freshness incidents span **CDC mirror → ClickHouse load → serving
  view**: confirm which hop is behind (slot lag, mirror, target ingest) before
  blaming the analytics service.
- A `validation` reason needs serving-view/ledger investigation; `limits` needs
  capacity. Do not widen grants or log returned rows to investigate.
- CDC is a logical-replication consumer of `product-db`; a replication-slot or
  heartbeat symptom is also a [PostgreSQL](data-postgresql.md) concern.

## Boundary

CDC alerts live in the alert catalog (§ CDC) and the `postgresql`/`clickhouse`
runbook folders, not a dedicated `cdc/` runbook tree — route accordingly and
report that split as a gap if it blocks you.

## Known traps

Verified against the repo on 2026-10-29. Each line points at the doc that
owns the detail.

- A mirror reports `STATUS_RUNNING` while disconnected; judge by slot `active` and heartbeat age. After a switchover, drop the demoted primary's non-synced slots — [CDC operations § Check the old primary](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/cdc/operations/#check-the-old-primary-after-a-switchover).
- ClickHouse users are config (`CREATE USER` fails), and a `Replicated` database still needs `Replicated*` table engines — [CDC operations § Troubleshooting](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/cdc/operations/#troubleshooting), [§ Platform behavior](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/cdc/#platform-behavior).
- `--` inside an XML comment in CHI `configuration.files` crash-loops ClickHouse — [ClickHouse config](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/#writing-this-config-xml-forbids----inside-a-comment).
- `system.*_log` tables are created on first write; audit the declared `<*_log>` sections, not `system.tables` — [ClickHouse log tables](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/#the-engines-own-log-tables).
