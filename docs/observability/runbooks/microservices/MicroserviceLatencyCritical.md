---
type: runbook
severity: warning
severity_note: "(demoted from critical)"
manifest: "[`alerts.yaml`](../../../../kubernetes/infra/configs/observability/metrics/prometheusrules/microservices/alerts.yaml)"
---

# MicroserviceLatencyCritical

## Meaning
P95 latency exceeds 2 seconds for 5 minutes.

The name still says "Critical" — that is the threshold tier, not the routing
severity. The alert is a **cause/diagnostic** signal: it fired alongside the
Sloth latency burn-rate page on the same metric, so it was demoted to `warning`
(non-paging on this Alertmanager) and the burn-rate alert remains the page.
Renaming it would break every runbook link and the alert history, so the name
stayed. See [alert catalog — cause-vs-symptom notes](../../alerting/alert-catalog.md#noise--cause-vs-symptom-notes).

## Impact
See alert summary in [alert catalog](../../alerting/alert-catalog.md#1-microservices-red-metrics).

**Fires when**: P95 latency exceeds 2 seconds for 5 minutes.

**Severity**: warning

A P95 above 2 seconds can indicate widespread degradation, but the percentile alone does not establish that most requests are slow.

## Diagnosis

If DB-related, check `CNPGBlockedQueries` (lock contention) and `PgxPoolNearExhaustion` / `CNPGClusterHighConnectionsWarning` (connection saturation).

## Mitigation

If not resolved in 15 minutes, scale up replicas as a stopgap.

## Escalation

Ticket. The alert is `warning` and does not page on this Alertmanager; the
Sloth latency burn-rate alert on the same metric is the page.
