---
type: runbook
severity: warning
category: observability
source: "`.../prometheusrules/victoriametrics/vmalert-alerts.yaml`"
metrics: "`vmalert_remotewrite_errors_total`"
status: active
dashboard: "VictoriaMetrics → VMAlert"
local_stack: present
---

# VMAlertRemoteWriteErrors

## Meaning

vmalert cannot write its rule results back to VictoriaMetrics. Buffered and
retried for now — the warning before
[VMAlertRemoteWriteDroppingData](VMAlertRemoteWriteDroppingData.md).

Note this is separate from **evaluation**: rules are still being evaluated and
alerts still fire. What is failing is persisting the results.

## Impact

None yet. Recording-rule series may show brief gaps if the buffer cycles.

## Diagnosis

```promql
sum(rate(vmalert_remotewrite_errors_total[5m]))
sum(rate(vmalert_remotewrite_total[5m]))
sum(rate(vmalert_execution_errors_total[5m]))    # is evaluation also affected
up{job=~".*vmsingle.*"}
```

If `vmalert_execution_errors_total` is also rising, the problem is bigger than
remote write — vmalert cannot *read* either, which means rules are evaluating
against nothing.

## Mitigation

Fix the destination. See
[VMAgentTooManyRemoteWriteErrors](VMAgentTooManyRemoteWriteErrors.md) — the same
destination, the same causes, a different client.

## Escalation

Warning. Escalate if dropping begins, or if evaluation errors accompany it.

## Related

- [VMAlertRemoteWriteDroppingData](VMAlertRemoteWriteDroppingData.md)
- [VMAlertAlertingRulesError](VMAlertAlertingRulesError.md)
