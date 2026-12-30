# Telemetry documentation review

**Date:** 2026-10-23. **Scope:** application telemetry contracts, the observability
area, and related Compose/Kind verification entry points. This record separates
editorial/source review from runtime evidence. No cluster or release gate was
run as part of the documentation work.

## Ownership and reader model

| Document family | Reader's question | Owns | Evidence source |
|---|---|---|---|
| API contract and pillars | What must my service do? | Normative instrumentation behavior | Shared modules, service code, accepted design records |
| Implementation guide | How do I wire and test it? | Task sequence and excerpts; links to rules | Consumed Go APIs and behavioral audit |
| Fundamentals | How do signals and context fit together? | Concepts, then current request example, then history | Current topology plus labelled design history |
| Platform/backend guides | Where does data go and how is it operated? | Deployment, routing and operational constraints | Active manifests and pinned artifacts |
| Runbooks | What do I inspect, restore and verify? | Alert-specific procedure | Rule expression, component config, dated runtime evidence if available |
| Audits and archived references | What was observed at that revision? | Historical evidence | Recorded revision/date/environment; not current compliance |

The implementation guide is non-normative. Existing signal schemas, env tables,
privacy rules and release requirements keep their current owners. No finding
from the code audit was closed merely because its documentation was clarified.

## Evidence and remaining work

- The dashboard reference was rebuilt from OCI `v0.7.0`, source
  `fb6ebf8e72c740f2aa0913e4f60dd2e4ce4c92fb`, digest
  `sha256:2a97ec2e797f23fb8d2c00719244df0aea81c3a33a987df18b9cedcdabe6f2e7`.
  It has 41 panel elements and seven rows. The Compose twin was not certified.
- `OtelMetricsPipelineExportFailures`' manifest annotation still says five
  minutes and points/second despite a 15-minute increase and `for: 0m`.
  Correct that annotation in a manifest change; the runbook now states the
  actual expression. This docs change deliberately does not edit manifests.
- Existing broad runbook catalogs have uneven validation/recovery metadata.
  The inventory below exposes structural gaps; it is not a claim that every
  infrastructure incident procedure was semantically revalidated. Collector,
  export failure, Pyroscope and vmagent queue-loss procedures received focused
  content review. Domain-specific fault drills remain the Linux operator's work.
- Historical audit dates and migration evidence remain unchanged. Old panel
  material is retained in the labelled historical reference, outside the
  current dashboard lookup path.

## Verification of this documentation change

Checked on 2026-10-23 in the homelab worktree:

| Check | Result | Scope / limit |
|---|---|---|
| `make validate` | Pass | Repository validation, not runtime config acceptance |
| `git diff --check` | Pass | Changed files |
| Relative links, local heading anchors and fences | Pass in changed/new docs | Historical CHANGELOG links/fences remain untouched; released content compared byte-for-byte |
| Mermaid render | 97/97 pass | All diagrams in observability plus the reviewed API guides; changed topology/request images visually inspected |
| Go excerpt compilation | Pass | Bootstrap, middleware, manual span and shutdown excerpts compiled together in a disposable user-service copy against consumed dependencies; no runtime assertion |
| Dashboard artifact inspection | Pass | OCI digest and generated V2 layout checked; no live Grafana queries |
| Linux Kind / Compose | Not run | Checklist is a handoff, not evidence that the environment passed |

## Publication checks on 2026-10-26

The documentation branch was rebased onto main `a75bf42e957026c575630f0bd391b94245453998`.
The 2026-10-23 audit evidence above is unchanged. Main now pins dashboard artifact
`v0.8.0`; its extracted spec adds pool connection-failure and eviction panels
(43 elements, seven rows). The current dashboard reference was updated from
that artifact, with its digest, without claiming live query validation.

On macOS, the new main validator invokes `paste -sd ' '` without a file, which
BSD paste rejects. Validation is rerun with a temporary wrapper supplying `-`
for that exact invocation; repository scripts are unchanged. Linux CI runs the
repository's unmodified command. This is an environment workaround, not a
runtime telemetry check.

## Per-document review inventory

This is a structural inventory, not a compliance score. “Focused edit” denotes
source-backed editorial review in this change; “structure only” means links,
fences/headings and diagrams were checked, not every command's runtime behavior.
The reader/owner column follows the family table above. Missing runbook sections
are follow-up review candidates, not a request to add empty boilerplate.

| Document | Reader / owner | Review depth | Structural follow-up |
|---|---|---|---|
| [docs/observability/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/) | Platform/backend | Focused edit | — |
| [docs/observability/alerting/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/) | Platform/backend | Structure only | — |
| [docs/observability/alerting/alert-catalog.md](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/alert-catalog/) | Platform/backend | Structure only | — |
| [docs/observability/alerting/alert-lifecycle-and-runbooks.md](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/alert-lifecycle-and-runbooks/) | Platform/backend | Structure only | — |
| [docs/observability/alerting/dashboard-comparison.md](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/dashboard-comparison/) | Platform/backend | Structure only | — |
| [docs/observability/alerting/slo-burn-rate-alerts.md](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/slo-burn-rate-alerts/) | Platform/backend | Structure only | — |
| [docs/observability/audits/2026-09-16-telemetry-standards.md](2026-09-16-telemetry-standards.md) | Historical evidence/reference | Structure only | — |
| [docs/observability/audits/2026-10-23-telemetry-implementation.md](2026-10-23-telemetry-implementation.md) | Historical evidence/reference | Structure only | — |
| [docs/databases/clickhouse/README.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/) | Platform/backend | Focused edit | — |
| [docs/databases/clickhouse/audits/2026-09-10-kind.md](2026-09-10-clickhouse-kind.md) | Historical evidence/reference | Structure only | — |
| [docs/databases/clickhouse/audits/README.md](README.md) | Historical evidence/reference | Structure only | — |
| [docs/databases/clickhouse/fundamentals.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/fundamentals/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/01-architecture.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/01-architecture/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/02-query-pipeline.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/02-query-pipeline/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/03-mergetree.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/03-mergetree/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/04-parts-and-merges.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/04-parts-and-merges/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/05-replication.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/05-replication/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/06-keeper.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/06-keeper/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/07-sharding.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/07-sharding/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/08-ingestion-pipeline.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/08-ingestion-pipeline/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/09-materialized-views.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/09-materialized-views/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/10-storage-s3.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/10-storage-s3/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/11-failure-recovery.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/11-failure-recovery/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/12-scaling.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/12-scaling/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/internals/README.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/internals/) | Learner / concepts | Structure only | — |
| [docs/_templates/clickhouse-chapter.md](https://knowledge-base.duyne.workers.dev/docs/_templates/clickhouse-chapter/) | Learner / concepts | Structure only | — |
| [docs/databases/clickhouse/materialized-views.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/materialized-views/) | Platform/backend | Structure only | — |
| [docs/databases/clickhouse/operations.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/operations/) | Platform/backend | Structure only | — |
| [docs/databases/clickhouse/parts-merges-and-ttl.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/parts-merges-and-ttl/) | Platform/backend | Structure only | — |
| [docs/databases/clickhouse/schema-and-queries.md](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/schema-and-queries/) | Platform/backend | Structure only | — |
| [docs/observability/grafana/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/grafana/) | Platform/backend | Focused edit | — |
| docs/observability/grafana/dashboard-reference-legacy.md (removed 2026-12; in git history) | Historical evidence/reference | Structure only | — |
| [docs/observability/grafana/dashboard-reference.md](https://knowledge-base.duyne.workers.dev/docs/observability/grafana/dashboard-reference/) | Platform/backend | Focused edit | — |
| [docs/observability/grafana/dashboards-v2.md](https://knowledge-base.duyne.workers.dev/docs/observability/grafana/dashboards-v2/) | Platform/backend | Structure only | — |
| [docs/observability/grafana/datasources.md](https://knowledge-base.duyne.workers.dev/docs/observability/grafana/datasources/) | Platform/backend | Structure only | — |
| [docs/observability/grafana/rbac-multi-team.md](https://knowledge-base.duyne.workers.dev/docs/observability/grafana/rbac-multi-team/) | Platform/backend | Structure only | — |
| [docs/observability/grafana/variables.md](https://knowledge-base.duyne.workers.dev/docs/observability/grafana/variables/) | Platform/backend | Structure only | — |
| [docs/observability/logging/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/logging/) | Platform/backend | Structure only | — |
| [docs/observability/logging/logsql-guide.md](https://knowledge-base.duyne.workers.dev/docs/observability/logging/logsql-guide/) | Platform/backend | Structure only | — |
| [docs/observability/logging/vector.md](https://knowledge-base.duyne.workers.dev/docs/observability/logging/vector/) | Platform/backend | Structure only | — |
| [docs/observability/logging/victorialogs.md](https://knowledge-base.duyne.workers.dev/docs/observability/logging/victorialogs/) | Platform/backend | Structure only | — |
| [docs/observability/metrics/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/) | Platform/backend | Structure only | — |
| [docs/observability/metrics/histograms.md](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/histograms/) | Platform/backend | Structure only | — |
| [docs/observability/metrics/metrics-apps.md](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/metrics-apps/) | Platform/backend | Structure only | — |
| [docs/observability/metrics/metrics-catalog.md](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/metrics-catalog/) | Platform/backend | Structure only | — |
| [docs/observability/metrics/metrics-infra.md](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/metrics-infra/) | Platform/backend | Structure only | — |
| [docs/databases/postgresql/monitoring/README.md](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/monitoring/) | Platform/backend | Structure only | — |
| [docs/databases/postgresql/monitoring/builtin-metrics.md](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/monitoring/builtin-metrics/) | Platform/backend | Structure only | — |
| [docs/databases/postgresql/monitoring/custom-metrics.md](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/monitoring/custom-metrics/) | Platform/backend | Structure only | — |
| [docs/databases/postgresql/monitoring/query-telemetry.md](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/monitoring/query-telemetry/) | Platform/backend | Structure only | — |
| [docs/databases/postgresql/monitoring/signals/capacity-planning.md](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/monitoring/signals/capacity-planning/) | Platform/backend | Structure only | — |
| [docs/databases/postgresql/monitoring/signals/index-hygiene.md](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/monitoring/signals/index-hygiene/) | Platform/backend | Structure only | — |
| [docs/observability/metrics/promql-guide.md](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/promql-guide/) | Platform/backend | Structure only | — |
| [docs/observability/metrics/streaming-aggregation.md](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/streaming-aggregation/) | Platform/backend | Structure only | — |
| [docs/observability/metrics/victoriametrics.md](https://knowledge-base.duyne.workers.dev/docs/observability/metrics/victoriametrics/) | Platform/backend | Structure only | — |
| [docs/observability/opentelemetry/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/opentelemetry/) | Platform/backend | Focused edit | — |
| [docs/observability/opentelemetry/collector.md](https://knowledge-base.duyne.workers.dev/docs/observability/opentelemetry/collector/) | Platform/backend | Focused edit | — |
| [docs/observability/opentelemetry/fundamentals.md](https://knowledge-base.duyne.workers.dev/docs/observability/opentelemetry/fundamentals/) | Learner / concepts | Focused edit | — |
| [docs/observability/profiling/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/profiling/) | Platform/backend | Focused edit | — |
| [docs/runbooks/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/) | Operator / verification | Focused edit | — |
| [docs/_templates/runbook.md](https://knowledge-base.duyne.workers.dev/docs/_templates/runbook/) | Operator / verification | Structure only | — |
| [docs/runbooks/clickhouse/ClickHouseAllReplicasUnreachable.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseAllReplicasUnreachable/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseDiskAlmostFull.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseDiskAlmostFull/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseDiskCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseDiskCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseExporterUnhealthy.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseExporterUnhealthy/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseInsertsDelayed.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseInsertsDelayed/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseInsertsFailing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseInsertsFailing/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseInsertsRejected.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseInsertsRejected/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseKeeperNoLeader.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseKeeperNoLeader/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseKeeperQuorumDegraded.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseKeeperQuorumDegraded/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseKeeperSessionLost.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseKeeperSessionLost/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseOperatorDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseOperatorDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseOperatorReconcileErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseOperatorReconcileErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseOtelTTLLagging.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseOtelTTLLagging/) | Operator / verification | Structure only | Review sections: Impact |
| [docs/runbooks/clickhouse/ClickHouseReadonlyReplica.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseReadonlyReplica/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseReplicaUnreachable.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseReplicaUnreachable/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseReplicatedDataLoss.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseReplicatedDataLoss/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseReplicationLag.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseReplicationLag/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseS3Errors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseS3Errors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseServerErrorsElevated.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseServerErrorsElevated/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseServerNotScraped.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseServerNotScraped/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseTooManyParts.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseTooManyParts/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseTooManyPartsPerPartition.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseTooManyPartsPerPartition/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/ClickHouseZooKeeperExceptions.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/ClickHouseZooKeeperExceptions/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/clickhouse/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/clickhouse/) | Operator / verification | Structure only | — |
| [docs/runbooks/envoy-gateway/Edge429RatioHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/Edge429RatioHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/Edge5xxRatio.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/Edge5xxRatio/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeAuthDeniedRatioHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeAuthDeniedRatioHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeCertExpiry.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeCertExpiry/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeJWKSFetchFailing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeJWKSFetchFailing/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeLatencyP95.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeLatencyP95/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeNoTraffic.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeNoTraffic/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeUpstreamNoHealthyEndpoints.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeUpstreamNoHealthyEndpoints/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeUpstreamTimeoutRatioHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeUpstreamTimeoutRatioHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EdgeUpstreamUnhealthy.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EdgeUpstreamUnhealthy/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EnvoyGatewayControllerDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EnvoyGatewayControllerDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/EnvoyGatewayReconcileErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/EnvoyGatewayReconcileErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/envoy-gateway/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/) | Operator / verification | Structure only | — |
| [docs/runbooks/gitops/CertManagerCertExpiringSoon.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/CertManagerCertExpiringSoon/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/gitops/CertManagerCertExpiryCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/CertManagerCertExpiryCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/gitops/CertManagerCertNotReady.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/CertManagerCertNotReady/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/gitops/FluxHelmReleaseNotReady.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxHelmReleaseNotReady/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/gitops/FluxKustomizationNotReady.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxKustomizationNotReady/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/gitops/FluxReconcileDurationHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxReconcileDurationHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/gitops/FluxReconciliationFailure.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxReconciliationFailure/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/gitops/FluxSourceNotReady.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxSourceNotReady/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/gitops/FluxSuspendedResource.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxSuspendedResource/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/keda/KedaMetricsApiServerDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keda/KedaMetricsApiServerDown/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/keda/KedaOperatorDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keda/KedaOperatorDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/keda/KedaScaledObjectErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keda/KedaScaledObjectErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/keda/KedaScalerErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keda/KedaScalerErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/keda/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keda/) | Operator / verification | Structure only | — |
| [docs/runbooks/keycloak/KeycloakDbPoolExhausted.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keycloak/KeycloakDbPoolExhausted/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/keycloak/KeycloakDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keycloak/KeycloakDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/keycloak/KeycloakLoginFailureRatioHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keycloak/KeycloakLoginFailureRatioHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/keycloak/KeycloakRestartLoop.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keycloak/KeycloakRestartLoop/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/keycloak/KeycloakTokenLatencyHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/keycloak/KeycloakTokenLatencyHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/CoreDNSDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/CoreDNSDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/CoreDNSHighErrorRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/CoreDNSHighErrorRate/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/EtcdHighCommitDurations.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/EtcdHighCommitDurations/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/EtcdHighFsyncDurations.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/EtcdHighFsyncDurations/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/EtcdHighNumberOfLeaderChanges.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/EtcdHighNumberOfLeaderChanges/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/EtcdMembersDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/EtcdMembersDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeAPIServerDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeAPIServerDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeAPIServerErrorRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeAPIServerErrorRate/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeAPIServerHighInflight.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeAPIServerHighInflight/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeAPIServerHighLatency.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeAPIServerHighLatency/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeContainerNetworkErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeContainerNetworkErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeDeploymentReplicasMismatch.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeDeploymentReplicasMismatch/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeHPAMaxedOut.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeHPAMaxedOut/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeJobFailed.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeJobFailed/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeNodeDiskPressure.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeNodeDiskPressure/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeNodeMemoryPressure.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeNodeMemoryPressure/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeNodeNotReady.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeNodeNotReady/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeNodePIDPressure.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeNodePIDPressure/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeNodeUnschedulable.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeNodeUnschedulable/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubePersistentVolumeFillingUp.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubePersistentVolumeFillingUp/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubePersistentVolumeFillingUpCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubePersistentVolumeFillingUpCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubePodCPUThrottlingHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubePodCPUThrottlingHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubePodCrashLooping.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubePodCrashLooping/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubePodMemoryNearLimit.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubePodMemoryNearLimit/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubePodNotReady.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubePodNotReady/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubePodOOMKilled.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubePodOOMKilled/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeStatefulSetReplicasMismatch.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeStatefulSetReplicasMismatch/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeletDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeletDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/KubeletTooManyPods.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/KubeletTooManyPods/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kubernetes/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kubernetes/) | Operator / verification | Structure only | — |
| [docs/runbooks/kyverno/KyvernoAdmissionDenying.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kyverno/KyvernoAdmissionDenying/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kyverno/KyvernoAdmissionLatencyHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kyverno/KyvernoAdmissionLatencyHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kyverno/KyvernoControllerDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kyverno/KyvernoControllerDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kyverno/KyvernoPolicyRuleErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kyverno/KyvernoPolicyRuleErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/kyverno/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/kyverno/) | Operator / verification | Structure only | — |
| [docs/runbooks/services/CheckoutAvailabilityErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/CheckoutAvailabilityErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/CheckoutAvailabilityRefusingEverything.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/CheckoutAvailabilityRefusingEverything/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/CheckoutAvailabilityUnknownSKU.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/CheckoutAvailabilityUnknownSKU/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/DBClientErrorRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/DBClientErrorRate/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/DBClientQueryP95High.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/DBClientQueryP95High/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/FulfillmentStartOutboxFailed.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/FulfillmentStartOutboxFailed/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/FulfillmentStartOutboxStalled.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/FulfillmentStartOutboxStalled/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/GrpcServerHighErrorRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/GrpcServerHighErrorRate/) | Operator / verification | Structure only | Review sections: Impact, Escalation |
| [docs/runbooks/services/GrpcServerHighLatencyP95.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/GrpcServerHighLatencyP95/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/InventoryGrpcErrorRatio.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/InventoryGrpcErrorRatio/) | Operator / verification | Structure only | Review sections: Meaning, Impact, Escalation |
| [docs/runbooks/services/InventoryReservationInfraErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/InventoryReservationInfraErrors/) | Operator / verification | Structure only | Review sections: Meaning, Impact, Escalation |
| [docs/runbooks/services/InventoryReserveUnknownSKU.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/InventoryReserveUnknownSKU/) | Operator / verification | Structure only | Review sections: Meaning, Impact, Escalation |
| [docs/runbooks/services/KubeStateMetricsAbsent.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/KubeStateMetricsAbsent/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/MicroserviceAllInstancesDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceAllInstancesDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/MicroserviceApdexCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceApdexCritical/) | Operator / verification | Structure only | Review sections: Diagnosis, Mitigation, Escalation |
| [docs/runbooks/services/MicroserviceDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceDown/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/MicroserviceErrorRateCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceErrorRateCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/MicroserviceGoroutineLeak.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceGoroutineLeak/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/MicroserviceHighErrorRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceHighErrorRate/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/MicroserviceHighLatencyP95.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceHighLatencyP95/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/MicroserviceHighLatencyP99.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceHighLatencyP99/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/MicroserviceHighMemoryUsage.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceHighMemoryUsage/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/MicroserviceLatencyCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceLatencyCritical/) | Operator / verification | Structure only | Review sections: Diagnosis, Mitigation, Escalation |
| [docs/runbooks/services/MicroserviceNoSuccessfulRequests.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceNoSuccessfulRequests/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/MicroserviceNoTraffic.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/MicroserviceNoTraffic/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/OrderCancellationOutboxStalled.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderCancellationOutboxStalled/) | Operator / verification | Structure only | Review sections: Impact, Mitigation, Escalation |
| [docs/runbooks/services/OrderInventoryCommitLagHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderInventoryCommitLagHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/OrderManualReviewBacklog.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderManualReviewBacklog/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/OrderParticipantDisagreement.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderParticipantDisagreement/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/OrderProjectionWritesFailing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderProjectionWritesFailing/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/OrderReconcilerBacklogNotDraining.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderReconcilerBacklogNotDraining/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/OrderReconcilerBacklogUnreadable.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderReconcilerBacklogUnreadable/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/OrderReconcilerDependencyUnreadable.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderReconcilerDependencyUnreadable/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/OrderReconcilerInvariantBreach.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderReconcilerInvariantBreach/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/OrderReconcilerPassTruncated.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderReconcilerPassTruncated/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/OrderSagaCompensationFailing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderSagaCompensationFailing/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/OrderSagaNotCompleting.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderSagaNotCompleting/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/OrderStartParticipantUnrecognised.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderStartParticipantUnrecognised/) | Operator / verification | Structure only | Review sections: Escalation |
| [docs/runbooks/services/OrderStuckCancelling.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderStuckCancelling/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/OtelMetricsPipelineExportFailures.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OtelMetricsPipelineExportFailures/) | Operator / verification | Focused edit | — |
| [docs/runbooks/services/PaymentAttemptEvidenceLost.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PaymentAttemptEvidenceLost/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/PaymentDoubtBacklogGrowing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PaymentDoubtBacklogGrowing/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/PaymentDoubtStale.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PaymentDoubtStale/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/PaymentDoubtSweepFailing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PaymentDoubtSweepFailing/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/PaymentProviderUnknownRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PaymentProviderUnknownRate/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/PaymentReconciliationDiscrepancy.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PaymentReconciliationDiscrepancy/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/PaymentReconciliationStale.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PaymentReconciliationStale/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/PaymentReconciliationWindowViolation.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PaymentReconciliationWindowViolation/) | Operator / verification | Structure only | Review sections: Meaning, Impact, Escalation |
| [docs/runbooks/services/PgxPoolAcquireWaitHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PgxPoolAcquireWaitHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/services/PgxPoolNearExhaustion.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/PgxPoolNearExhaustion/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/services/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/) | Operator / verification | Structure only | — |
| [docs/runbooks/observability/OtelCollectorDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/observability/OtelCollectorDown/) | Operator / verification | Focused edit | — |
| [docs/runbooks/observability/PolicyReporterDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/observability/PolicyReporterDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/observability/PyroscopeDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/observability/PyroscopeDown/) | Operator / verification | Focused edit | — |
| [docs/runbooks/observability/Watchdog.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/observability/Watchdog/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGAuthorizationGuardMissing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGAuthorizationGuardMissing/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGAutovacuumFallingBehind.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGAutovacuumFallingBehind/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGBlockedQueries.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGBlockedQueries/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGCheckpointPressure.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGCheckpointPressure/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterHACritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterHACritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterHAWarning.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterHAWarning/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterHighConnectionsCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterHighConnectionsCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterHighConnectionsWarning.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterHighConnectionsWarning/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterHighReplicationLag.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterHighReplicationLag/) | Operator / verification | Structure only | — |
| [docs/runbooks/postgresql/CNPGClusterInstancesOnSameNode.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterInstancesOnSameNode/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterLogicalReplicationErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterLogicalReplicationErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterLogicalReplicationErrorsCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterLogicalReplicationErrorsCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterLogicalReplicationLagging.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterLogicalReplicationLagging/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterLogicalReplicationLaggingCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterLogicalReplicationLaggingCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterLogicalReplicationStopped.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterLogicalReplicationStopped/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterLogicalReplicationStoppedCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterLogicalReplicationStoppedCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterLowDiskSpaceCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterLowDiskSpaceCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterLowDiskSpaceWarning.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterLowDiskSpaceWarning/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterOffline.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterOffline/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterPhysicalReplicationLagCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterPhysicalReplicationLagCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterPhysicalReplicationLagWarning.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterPhysicalReplicationLagWarning/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGClusterStandbyNotStreaming.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterStandbyNotStreaming/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/postgresql/CNPGClusterZoneSpreadWarning.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGClusterZoneSpreadWarning/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGControllerReconcileErrorsSpiking.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGControllerReconcileErrorsSpiking/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGDRClusterOffline.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGDRClusterOffline/) | Operator / verification | Structure only | — |
| [docs/runbooks/postgresql/CNPGDeadlocksIncreasing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGDeadlocksIncreasing/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGDefaultPrivilegesDrift.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGDefaultPrivilegesDrift/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGIdleInTransaction.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGIdleInTransaction/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGInactiveSlotRetainingWAL.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGInactiveSlotRetainingWAL/) | Operator / verification | Structure only | Review sections: Mitigation, Escalation |
| [docs/runbooks/postgresql/CNPGLongRunningTransaction.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGLongRunningTransaction/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGLowCacheHitRatio.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGLowCacheHitRatio/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGOperatorDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGOperatorDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGRoleConfigDrift.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGRoleConfigDrift/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGRoleMembershipDrift.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGRoleMembershipDrift/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGRoleMembershipGuardMissing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGRoleMembershipGuardMissing/) | Operator / verification | Structure only | Review sections: Impact, Escalation |
| [docs/runbooks/postgresql/CNPGTempFileSpill.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGTempFileSpill/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGTransactionIDWraparoundCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGTransactionIDWraparoundCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGTransactionIDWraparoundWarning.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGTransactionIDWraparoundWarning/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CNPGWALArchiveFailing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGWALArchiveFailing/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/CnpgClusterFenced.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CnpgClusterFenced/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/PgStatChDroppingEvents.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/PgStatChDroppingEvents/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/PgStatChExportFailing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/PgStatChExportFailing/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/PgStatChNotExporting.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/PgStatChNotExporting/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/PostgresWALSizeHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/PostgresWALSizeHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/postgresql/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/) | Operator / verification | Structure only | — |
| [docs/runbooks/postgresql/plan-regression-investigation.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/plan-regression-investigation/) | Operator / verification | Structure only | Review sections: Meaning, Impact |
| [docs/runbooks/observability/telemetry-kind-verification.md](../operations/telemetry-kind-verification.md) | Operator / verification | Focused edit | — |
| [docs/runbooks/temporal/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/) | Operator / verification | Structure only | — |
| [docs/runbooks/temporal/TemporalActivityFailureRateHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalActivityFailureRateHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/temporal/TemporalPersistenceErrorRateHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalPersistenceErrorRateHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/temporal/TemporalScheduleToStartLatencyHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalScheduleToStartLatencyHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/temporal/TemporalServerDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalServerDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/temporal/TemporalServiceErrorRateHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalServiceErrorRateHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/temporal/TemporalTaskQueueBacklogGrowing.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalTaskQueueBacklogGrowing/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/temporal/TemporalWorkerRequestErrorRateHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalWorkerRequestErrorRateHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/temporal/TemporalWorkerTaskSlotsExhausted.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalWorkerTaskSlotsExhausted/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/temporal/TemporalWorkflowFailureRateHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/temporal/TemporalWorkflowFailureRateHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/valkey/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/) | Operator / verification | Structure only | — |
| [docs/runbooks/valkey/ValkeyDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/ValkeyDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/valkey/ValkeyHighClientConnections.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/ValkeyHighClientConnections/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/valkey/ValkeyHighEvictionRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/ValkeyHighEvictionRate/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/valkey/ValkeyHighMissRatio.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/ValkeyHighMissRatio/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/valkey/ValkeyMemorySaturation.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/ValkeyMemorySaturation/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/valkey/ValkeyMemorySaturationCritical.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/ValkeyMemorySaturationCritical/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/valkey/ValkeyRejectedConnections.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/valkey/ValkeyRejectedConnections/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAgentConfigurationReloadFailure.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAgentConfigurationReloadFailure/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAgentPersistentQueueIsDroppingData.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAgentPersistentQueueIsDroppingData/) | Operator / verification | Focused edit | — |
| [docs/runbooks/victoriametrics/VMAgentPersistentQueueRunsOutOfSpaceIn12Hours.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAgentPersistentQueueRunsOutOfSpaceIn12Hours/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAgentPersistentQueueRunsOutOfSpaceIn4Hours.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAgentPersistentQueueRunsOutOfSpaceIn4Hours/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAgentRemoteWriteConnectionIsSaturated.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAgentRemoteWriteConnectionIsSaturated/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAgentScrapePoolHasNoTargets.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAgentScrapePoolHasNoTargets/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAgentTooManyRemoteWriteErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAgentTooManyRemoteWriteErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAgentTooManyScrapeErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAgentTooManyScrapeErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAlertAlertingRulesError.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAlertAlertingRulesError/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAlertAlertmanagerErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAlertAlertmanagerErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAlertConfigurationReloadFailure.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAlertConfigurationReloadFailure/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAlertRecordingRulesError.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAlertRecordingRulesError/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAlertRemoteWriteDroppingData.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAlertRemoteWriteDroppingData/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAlertRemoteWriteErrors.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAlertRemoteWriteErrors/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMAlertTooManyMissedIterations.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMAlertTooManyMissedIterations/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMConcurrentInsertsHitTheLimit.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMConcurrentInsertsHitTheLimit/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMProcessNearFDLimits.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMProcessNearFDLimits/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMRowsRejectedOnIngestion.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMRowsRejectedOnIngestion/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMServiceDown.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMServiceDown/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMSingleDiskRunsOutOfSpace.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMSingleDiskRunsOutOfSpace/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMSingleDiskRunsOutOfSpaceIn3Days.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMSingleDiskRunsOutOfSpaceIn3Days/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMSingleMetadataCacheUtilizationIsTooHigh.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMSingleMetadataCacheUtilizationIsTooHigh/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMSingleRequestErrorsToAPI.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMSingleRequestErrorsToAPI/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMSingleTooHighChurnRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMSingleTooHighChurnRate/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMSingleTooHighSlowInsertsRate.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMSingleTooHighSlowInsertsRate/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMTooHighCPUUsage.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMTooHighCPUUsage/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMTooHighMemoryUsage.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMTooHighMemoryUsage/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMTooHighQueryLoad.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMTooHighQueryLoad/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMTooManyLogs.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMTooManyLogs/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMTooManyRestarts.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMTooManyRestarts/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/runbooks/victoriametrics/VMTooManyTSIDMisses.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/victoriametrics/VMTooManyTSIDMisses/) | Operator / verification | Structure only | Recovery is not a separate section; inspect inline evidence |
| [docs/reliability/slo/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/slo/) | Platform/backend | Structure only | — |
| [docs/reliability/slo/annotation-driven-slo-controller.md](https://knowledge-base.duyne.workers.dev/docs/observability/slo/annotation-driven-slo-controller/) | Platform/backend | Structure only | — |
| [docs/reliability/slo/error-budget-policy.md](https://knowledge-base.duyne.workers.dev/docs/observability/slo/error-budget-policy/) | Platform/backend | Structure only | — |
| [docs/reliability/slo/fundamentals.md](https://knowledge-base.duyne.workers.dev/docs/observability/slo/fundamentals/) | Learner / concepts | Structure only | — |
| [docs/reliability/slo/getting-started.md](https://knowledge-base.duyne.workers.dev/docs/observability/slo/getting-started/) | Platform/backend | Structure only | — |
| [docs/observability/tracing/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/tracing/) | Platform/backend | Structure only | — |
| [docs/observability/tracing/architecture.md](https://knowledge-base.duyne.workers.dev/docs/observability/tracing/architecture/) | Platform/backend | Structure only | — |
| [docs/observability/tracing/backends-comparison.md](https://knowledge-base.duyne.workers.dev/docs/observability/tracing/backends-comparison/) | Platform/backend | Structure only | — |
| docs/observability/tracing/jaeger.md (removed 2026-12; in git history) | Platform/backend | Structure only | — |
| [docs/observability/tracing/service-graph.md](https://knowledge-base.duyne.workers.dev/docs/observability/tracing/service-graph/) | Platform/backend | Structure only | — |
| docs/observability/tracing/tempo.md (removed 2026-12; in git history) | Platform/backend | Structure only | — |
| [docs/observability/tracing/victoriatraces.md](https://knowledge-base.duyne.workers.dev/docs/observability/tracing/victoriatraces/) | Platform/backend | Structure only | — |
| [docs/services/README.md](https://knowledge-base.duyne.workers.dev/docs/services/) | Service contract | Focused edit | — |
| [docs/observability/instrumentation/README.md](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/) | Service contract | Focused edit | — |
| [docs/observability/instrumentation/logs.md](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/logs/) | Service contract | Structure only | — |
| [docs/observability/instrumentation/metrics.md](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/metrics/) | Service contract | Structure only | — |
| [docs/observability/instrumentation/tracing.md](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/tracing/) | Service contract | Focused edit | — |
| [docs/observability/instrumentation/profiling.md](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/profiling/) | Service contract | Structure only | — |
| [docs/services/graceful-shutdown.md](https://knowledge-base.duyne.workers.dev/docs/services/graceful-shutdown/) | Service contract | Structure only | — |
| [docs/observability/instrumentation/implement-in-go.md](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/implement-in-go/) | Service author guide | Focused edit | — |
| [docs/reliability/kind-e2e-audit.md](../operations/kind-e2e-audit.md) | Operator / verification | Structure only | — |
| [local-stack/docs/e2e-audit.md](../../local-stack/docs/e2e-audit.md) | Operator / verification | Structure only | — |
