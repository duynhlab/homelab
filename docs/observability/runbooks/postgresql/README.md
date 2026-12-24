---
summary: "Database investigations cover CloudNativePG rules, custom PostgreSQL signals and operator health."
---

# PostgreSQL alert runbooks

Per-alert investigation guides for CloudNativePG chart rules, homelab deep-signal
alerts, and operator health. One file per alert name — each file covers both
`platform-db` (ns `platform`) and `product-db` (ns `product`) unless noted.

| Quick facts | |
|---|---|
| Alert rules | [`prometheusrules/postgres/`](../../../../kubernetes/infra/configs/observability/metrics/prometheusrules/postgres/) |
| Alert catalog | [§4 / §4b](../../alerting/alert-catalog.md#4-postgresql--cloudnativepg) |
| Metrics reference | [postgresql/custom-metrics.md](../../metrics/postgresql/custom-metrics.md) |
| Emergency triage | [runbooks/emergency-recovery.md](../../../databases/runbooks/emergency-recovery.md) |
| Pooler ops | [pooler-operations.md](../../../databases/runbooks/pooler-operations.md) |
| Troubleshooting map | [Database observability](../../../databases/observability-and-troubleshooting.md) |
| Validation contract | [Alert lifecycle and runbook engineering](../../alerting/alert-lifecycle-and-runbooks.md) |

## Index

| Alert | Sev | Source | Status | Runbook |
|-------|-----|--------|--------|---------|
| CNPGClusterOffline | critical | chart | active | [CNPGClusterOffline.md](CNPGClusterOffline.md) |
| PgDogClientsWaiting | warning | homelab-authored | active | [PgDogClientsWaiting.md](PgDogClientsWaiting.md) |
| PgDogCheckoutTimeouts | warning | homelab-authored | active | [PgDogCheckoutTimeouts.md](PgDogCheckoutTimeouts.md) |
| PgDogPoolBanned | warning | homelab-authored | active | [PgDogPoolBanned.md](PgDogPoolBanned.md) |
| CNPGDRClusterOffline | critical | homelab-authored | active | [CNPGDRClusterOffline.md](CNPGDRClusterOffline.md) |
| CnpgClusterFenced | critical | homelab-extra | active | [CnpgClusterFenced.md](CnpgClusterFenced.md) |
| CNPGClusterHACritical | critical | chart | active | [CNPGClusterHACritical.md](CNPGClusterHACritical.md) |
| CNPGClusterHAWarning | warning | chart | active | [CNPGClusterHAWarning.md](CNPGClusterHAWarning.md) |
| CNPGOperatorDown | critical | operator-health | active | [CNPGOperatorDown.md](CNPGOperatorDown.md) |
| CNPGControllerReconcileErrorsSpiking | warning | operator-health | active | [CNPGControllerReconcileErrorsSpiking.md](CNPGControllerReconcileErrorsSpiking.md) |
| CNPGClusterHighConnectionsCritical | critical | chart | active | [CNPGClusterHighConnectionsCritical.md](CNPGClusterHighConnectionsCritical.md) |
| CNPGClusterHighConnectionsWarning | warning | chart | active | [CNPGClusterHighConnectionsWarning.md](CNPGClusterHighConnectionsWarning.md) |
| CNPGClusterPhysicalReplicationLagCritical | critical | chart | active | [CNPGClusterPhysicalReplicationLagCritical.md](CNPGClusterPhysicalReplicationLagCritical.md) |
| CNPGClusterHighReplicationLag | warning | chart | active; idle false-positive risk | [CNPGClusterHighReplicationLag.md](CNPGClusterHighReplicationLag.md) |
| CNPGClusterStandbyNotStreaming | critical | homelab-authored | active | [CNPGClusterStandbyNotStreaming.md](CNPGClusterStandbyNotStreaming.md) |
| CNPGClusterPhysicalReplicationLagWarning | warning | chart | active | [CNPGClusterPhysicalReplicationLagWarning.md](CNPGClusterPhysicalReplicationLagWarning.md) |
| CNPGClusterLowDiskSpaceCritical | critical | chart | inactive on Kind | [CNPGClusterLowDiskSpaceCritical.md](CNPGClusterLowDiskSpaceCritical.md) |
| CNPGClusterLowDiskSpaceWarning | warning | chart | inactive on Kind | [CNPGClusterLowDiskSpaceWarning.md](CNPGClusterLowDiskSpaceWarning.md) |
| PostgresWALSizeHigh | warning | homelab-extra | active | [PostgresWALSizeHigh.md](PostgresWALSizeHigh.md) |
| CNPGClusterZoneSpreadWarning | warning | chart | gated | [CNPGClusterZoneSpreadWarning.md](CNPGClusterZoneSpreadWarning.md) |
| CNPGClusterInstancesOnSameNode | warning | chart | gated | [CNPGClusterInstancesOnSameNode.md](CNPGClusterInstancesOnSameNode.md) |
| PostgresBackupTooOld | warning | backup-alerts | active | [backup-restore.md](../../../databases/runbooks/backup-restore.md) |
| PostgresBackupFailed | critical | backup-alerts | active | [backup-restore.md](../../../databases/runbooks/backup-restore.md) |
| CNPGClusterLogicalReplicationErrors | warning | chart | inactive | [CNPGClusterLogicalReplicationErrors.md](CNPGClusterLogicalReplicationErrors.md) |
| CNPGClusterLogicalReplicationErrorsCritical | critical | chart | inactive | [CNPGClusterLogicalReplicationErrorsCritical.md](CNPGClusterLogicalReplicationErrorsCritical.md) |
| CNPGClusterLogicalReplicationLagging | warning | chart | inactive | [CNPGClusterLogicalReplicationLagging.md](CNPGClusterLogicalReplicationLagging.md) |
| CNPGClusterLogicalReplicationLaggingCritical | critical | chart | inactive | [CNPGClusterLogicalReplicationLaggingCritical.md](CNPGClusterLogicalReplicationLaggingCritical.md) |
| CNPGClusterLogicalReplicationStopped | warning | chart | inactive | [CNPGClusterLogicalReplicationStopped.md](CNPGClusterLogicalReplicationStopped.md) |
| CNPGClusterLogicalReplicationStoppedCritical | critical | chart | inactive | [CNPGClusterLogicalReplicationStoppedCritical.md](CNPGClusterLogicalReplicationStoppedCritical.md) |
| CNPGBlockedQueries | warning | deep-signal | active | [CNPGBlockedQueries.md](CNPGBlockedQueries.md) |
| CNPGDeadlocksIncreasing | warning | deep-signal | active | [CNPGDeadlocksIncreasing.md](CNPGDeadlocksIncreasing.md) |
| CNPGAutovacuumFallingBehind | warning | deep-signal | active | [CNPGAutovacuumFallingBehind.md](CNPGAutovacuumFallingBehind.md) |
| CNPGLowCacheHitRatio | warning | deep-signal | active | [CNPGLowCacheHitRatio.md](CNPGLowCacheHitRatio.md) |
| CNPGTempFileSpill | warning | deep-signal | active | [CNPGTempFileSpill.md](CNPGTempFileSpill.md) |
| CNPGCheckpointPressure | warning | deep-signal | active | [CNPGCheckpointPressure.md](CNPGCheckpointPressure.md) |
| CNPGTransactionIDWraparoundWarning | warning | deep-signal | active | [CNPGTransactionIDWraparoundWarning.md](CNPGTransactionIDWraparoundWarning.md) |
| CNPGTransactionIDWraparoundCritical | critical | deep-signal | active | [CNPGTransactionIDWraparoundCritical.md](CNPGTransactionIDWraparoundCritical.md) |
| CNPGWALArchiveFailing | critical | deep-signal | active | [CNPGWALArchiveFailing.md](CNPGWALArchiveFailing.md) |
| CNPGLongRunningTransaction | warning | deep-signal | active | [CNPGLongRunningTransaction.md](CNPGLongRunningTransaction.md) |
| CNPGIdleInTransaction | warning | deep-signal | active | [CNPGIdleInTransaction.md](CNPGIdleInTransaction.md) |
| PgStatChExportFailing | warning | pg-stat-ch | active | [PgStatChExportFailing.md](PgStatChExportFailing.md) |
| PgStatChDroppingEvents | warning | pg-stat-ch | active | [PgStatChDroppingEvents.md](PgStatChDroppingEvents.md) |
| PgStatChNotExporting | warning | pg-stat-ch | active | [PgStatChNotExporting.md](PgStatChNotExporting.md) |
| CNPGRoleMembershipDrift | critical | role-membership | active | [CNPGRoleMembershipDrift.md](CNPGRoleMembershipDrift.md) |
| CNPGRoleMembershipGuardMissing | warning | role-membership | active | [CNPGRoleMembershipGuardMissing.md](CNPGRoleMembershipGuardMissing.md) |
| CNPGRoleConfigDrift | critical | role-membership | active | [CNPGRoleConfigDrift.md](CNPGRoleConfigDrift.md) |
| CNPGDefaultPrivilegesDrift | critical | role-membership | active | [CNPGDefaultPrivilegesDrift.md](CNPGDefaultPrivilegesDrift.md) |
| CNPGAuthorizationGuardMissing | warning | role-membership | active | [CNPGAuthorizationGuardMissing.md](CNPGAuthorizationGuardMissing.md) |
| CNPGInstanceMetricsAbsent | — | chart upstream | not deployed | — |

## Validation levels

Use the shared `static-valid`, `live-signal`, `predicate-exercised`, and `alert-observed` levels. Kind validates selectors, expected labels, bounded SQL, and safe temporary-table procedures. It does not induce fencing, failover, disk exhaustion, archive loss, replica loss, or transaction-ID wraparound merely to claim alert-firing coverage. `inactive` means the feature or signal is not deployed; it is not a failed validation.

## Investigation workflows

Cross-signal procedures that are not tied to one alert:

| Workflow | Question it answers | Entry |
|---|---|---|
| [Plan regression investigation](plan-regression-investigation.md) | "This query got 10× slower — what plan did it run *at the time*, and why did it flip?" | latency/SLO alerts with a slow DB span, `CNPGAutovacuumFallingBehind`, or manual |

## Template

New runbooks follow the canonical [`../_TEMPLATE.md`](../_TEMPLATE.md) — one
template for every runbooks folder; the rows and dialect below are this
domain's additions.

## Domain specifics

- **Extra quick-facts rows:** `Clusters` (which of `platform-db` / `product-db`
  the alert can fire on) and `Custom queries` (the
  [custom-metrics.md](../../metrics/postgresql/custom-metrics.md) query behind a
  deep-signal metric).
- **Diagnosis dialect:** SQL-first — `kubectl exec` into the primary and query
  `pg_stat_*`; `auto_explain` and `pgaudit` output lands in VictoriaLogs when a
  query, not a metric, is the suspect.
- **Dashboards:** Databases folder (CloudNativePG board per cluster).
