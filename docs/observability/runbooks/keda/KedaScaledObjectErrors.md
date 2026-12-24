---
type: runbook
severity: warning
category: platform
source: "`kubernetes/infra/configs/observability/metrics/prometheusrules/keda/alerts.yaml`"
metrics: "`keda_scaled_object_errors_total`"
status: active
dashboard: "Workflows / Async → KEDA — Worker Autoscaling (panel \"ScaledObject errors\")"
local_stack: "not present — compose runs no KEDA"
---

# KedaScaledObjectErrors

## Meaning

The five-minute reconciliation error rate for a `ScaledObject` has stayed above
zero for five minutes. The counter counts failed reconciles of the object
itself, not of its trigger: the `scaleTargetRef` Deployment cannot be found, the
`HorizontalPodAutoscaler` KEDA owns for it was rejected, or the object is
paused or malformed. The rule fires on any sustained error; it does not mean
every reconcile failed, and the trigger may be healthy. Trigger failures are
[KedaScalerErrors](KedaScalerErrors.md).

On this platform every `ScaledObject` is a per-version copy the Worker
Controller renders from a `WorkerResourceTemplate`, so the usual cause is
**lifecycle skew**: the controller deleted a version's Deployment and the copy
still points at it, or a copy was rendered before the CRD was ready.

## Impact

That worker version is not autoscaled. What it costs depends on which version
the object belongs to (`kubectl -n "$NS" get wd -o wide` names the Current one):

- **Current version:** the queue can grow with no replica change.
  `TemporalTaskQueueBacklogGrowing` follows.
- **A version that is already gone:** no workload is affected, but the
  controller ↔ KEDA hand-off did not clean up, and the leaked HPA keeps
  `KubeHPAMaxedOut`-style series alive for an object that no longer exists.

## Safety

Diagnosis below is read-only. Mitigation deletes objects only in one case, and
only after the ownership check in that step. Confirm the context and namespace
before any command that changes state:

```bash
kubectl config current-context
```

## Diagnosis

### PromQL

```promql
# The alert expr
sum by (exported_namespace, scaledObject) (rate(keda_scaled_object_errors_total[5m])) > 0

# Drill-down: registered ScaledObjects against running worker versions (should match)
sum(keda_resource_registered_total{type="scaled_object"})
count(kube_deployment_status_replicas{namespace=~"order|checkout", deployment=~"order-fulfillment.*|checkout-abandon.*"})
```

### Grafana

- **Workflows / Async → KEDA — Worker Autoscaling** — "ScaledObject errors"
  names the object; "ScaledObjects registered" against the worker-replica
  panel shows whether there are more copies than versions.

### kubectl / logs

Set both variables from the alert labels first: `exported_namespace` and
`scaledObject`.

```bash
NS="${NS:?set NS to the alert's exported_namespace (order or checkout)}"
SO="${SO:?set SO to the alert's scaledObject label}"

kubectl -n "$NS" describe scaledobject "$SO" | sed -n '/Conditions/,/Events/p'

# Does the target still exist
kubectl -n "$NS" get scaledobject "$SO" -o jsonpath='{.spec.scaleTargetRef}{"\n"}'
kubectl -n "$NS" get deploy

# The controller's per-version view: which copies it thinks it owns
kubectl -n "$NS" get wrt -o yaml | sed -n '/status:/,$p'
kubectl -n "$NS" get wd -o wide

# The HPA KEDA rendered for it
kubectl -n "$NS" get hpa | grep keda-hpa
kubectl -n "$NS" describe hpa keda-hpa-"$SO" | sed -n '/Conditions/,/Events/p'

kubectl -n keda logs deploy/keda-operator --since=15m | grep -i "$SO" | tail -20
```

| Observation | Confirm | Next step |
|---|---|---|
| **Target is gone:** `scaleTargetRef` names a Deployment that no longer exists | `kubectl -n "$NS" get wrt -o yaml` no longer lists that build id. The controller deletes the copy with the Deployment; a surviving copy means its delete failed. RBAC on `scaledobjects.keda.sh` comes from `workerResourceTemplate.allowedResources`: check it was not removed | Mitigation 1 |
| **HPA rejected:** the `keda-hpa-*` conditions carry a validation error | Usually min/max after a template edit: `minReplicaCount` must be ≤ `maxReplicaCount` | Mitigation 2 |
| **Object paused:** the annotation `autoscaling.keda.sh/paused: "true"` is on the rendered object | KEDA reports a paused object as an error class. The template does not carry the annotation, so someone set it by hand | Mitigation 3 |

## Mitigation

1. **Target is gone.** Confirm the controller no longer lists that build id
   (`kubectl -n "$NS" get wrt -o yaml`), then wait for its next reconcile to
   delete the copy. Only if it does not: delete the orphan `ScaledObject`
   **and** its `keda-hpa-*` HPA together, and open an issue against the
   controller's cleanup. Stop if the build id is still listed: the object is
   not an orphan.
2. **HPA rejected.** Fix the numbers in
   `kubernetes/apps/<worker-deployment>-scaler.yaml` by PR.
3. **Object paused.** Remove the annotation on the rendered object only if you
   set it. Otherwise find out who did before touching it.
4. Never `kubectl scale` the versioned Deployment as a workaround; the HPA and
   the controller both revert it.

## Recovery validation

The alert expression returns nothing for two evaluation intervals (the group
evaluates every minute), and the count of registered ScaledObjects equals the
count of running worker versions again (the two drill-down queries above).

## Escalation

Ticket. It becomes a page only when the erroring object is the Current
version's and `TemporalTaskQueueBacklogGrowing` co-fires. What not to do:
delete every `ScaledObject` in the namespace "to start clean". The controller
re-renders them, but the HPA history and the scale-down cooldown state are
gone, so every version scales out again from scratch.

## Related

- [KedaScalerErrors](KedaScalerErrors.md) — trigger failures, the other half.
- [KedaOperatorDown](KedaOperatorDown.md) — when nothing reconciles at all.
- [ADR-054](../../../proposals/adr/ADR-054-temporal-worker-controller/) — the
  version lifecycle whose skew this alert usually reflects.

```bash
git log --oneline -5 -- kubernetes/apps/order-fulfillment-scaler.yaml kubernetes/infra/controllers/temporal/worker-controller-helmrelease.yaml
```
