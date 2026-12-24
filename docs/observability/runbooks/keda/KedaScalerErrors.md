---
type: runbook
severity: warning
category: platform
source: "`kubernetes/infra/configs/observability/metrics/prometheusrules/keda/alerts.yaml`"
metrics: "`keda_scaler_detail_errors_total` (KEDA 2.20 name — `keda_scaler_errors_total` does not exist)"
status: active
dashboard: "Workflows / Async → KEDA — Worker Autoscaling (panel \"Scaler errors\")"
local_stack: "not present — compose runs no KEDA"
---

# KedaScalerErrors

## Meaning

The five-minute error rate for a KEDA trigger has stayed above zero for five
minutes. The counter counts failed metric fetches of one trigger on one
`ScaledObject`; the rule fires on any sustained error and does not mean every
poll failed. A `ScaledObject` that fails to reconcile is the other alert,
[KedaScaledObjectErrors](KedaScaledObjectErrors.md).

Here the only trigger type is `temporal`, so the failing call is
`DescribeWorkerDeploymentVersion` against `temporal-frontend.temporal.svc:7233`
for one worker version's task queue. While the trigger errors, KEDA keeps that
version at its last replica count; the backlog it should drain is invisible.

Labels tell you where: `exported_namespace` (order / checkout), `scaledObject`
(the controller's hashed per-version name), `scaler` (`temporalScaler`).

## Impact

One worker version stops following load. Which version decides the cost
(`kubectl -n "$NS" get wd -o wide` names the Current one):

- **Current version:** the queue grows and `TemporalTaskQueueBacklogGrowing`
  follows.
- **Draining version:** nothing visible happens (it sits at
  `minReplicaCount: 1` anyway). The alert is mostly saying that a build id the
  server no longer knows is still being polled.

## Safety

Every command in Diagnosis reads, except the reachability probe, which starts a
short-lived `busybox` pod in the `keda` namespace and removes it on exit.
Confirm the context first:

```bash
kubectl config current-context
```

## Diagnosis

### PromQL

```promql
# The alert expr
sum by (exported_namespace, scaledObject, scaler) (rate(keda_scaler_detail_errors_total[5m])) > 0

# Drill-down: every scaler (frontend or network) or one (bad metadata for one version)
count by (scaler) (rate(keda_scaler_detail_errors_total[5m]) > 0)

# Drill-down: latency of the calls that do succeed
max by (scaler, scaledObject) (keda_scaler_metrics_latency_seconds{exported_namespace=~"order|checkout"})
# (a GAUGE of the last fetch, not a histogram — keda_scaler_metrics_latency_seconds_bucket
#  does not exist; verified against pkg/metricscollector/prommetrics.go at v2.20.2)

# Drill-down: is the frontend itself unhappy
sum(rate(service_error_with_type{job=~".*temporal.*"}[5m]))
```

### Grafana

- **Workflows / Async → KEDA — Worker Autoscaling** — "Scaler errors" says which
  ScaledObject; "Scaler metric latency p95" says whether the frontend is slow
  for the calls that do succeed.

### kubectl / logs

Set the variables from the alert labels first: `exported_namespace` and
`scaledObject`. `WD` is the worker deployment the object belongs to,
`order-fulfillment` or `checkout-abandon`.

```bash
NS="${NS:?set NS to the alert's exported_namespace (order or checkout)}"
SO="${SO:?set SO to the alert's scaledObject label}"
WD="${WD:?set WD to order-fulfillment or checkout-abandon}"

# Conditions: Ready=False carries the trigger's error text
kubectl -n "$NS" describe scaledobject "$SO" | sed -n '/Conditions/,/Events/p'

# The injected metadata — must be the server-side name, a real build id, and mop
kubectl -n "$NS" get scaledobject "$SO" -o jsonpath='{.spec.triggers[0].metadata}{"\n"}'

# Does that build id still exist on the server
kubectl -n "$NS" get wd -o wide
POD=$(kubectl get pods -n temporal -o name | grep admintools | head -1)
kubectl exec -n temporal ${POD#pod/} -- temporal worker deployment describe \
  --name "$NS/$WD" --namespace mop

# The operator's own words
kubectl -n keda logs deploy/keda-operator --since=15m | grep -i -E "temporal|error" | tail -30

# Reachability from the keda namespace (NetworkPolicy is ingress-only here, so
# a failure is DNS, the Service, or the frontend itself)
kubectl -n keda run probe --rm -it --restart=Never --image=busybox:1.37 -- \
  nc -zv temporal-frontend.temporal.svc.cluster.local 7233
```

| Observation | Confirm | Next step |
|---|---|---|
| **Frontend unreachable:** every scaler errors | Network or the frontend Service; `TemporalServerDown` or `TemporalServiceErrorRateHigh` usually co-fires | Mitigation 1 |
| **Unknown build id:** one scaler errors with "build id not found" or "deployment not found" | The version was deleted on the server but its `ScaledObject` copy is still there. The controller removes the copy with the Deployment (`deleteDelay` 24h); until then the poll fails harmlessly. `kubectl -n "$NS" get wrt -o yaml` shows the per-version apply status | Mitigation 2 |
| **Wrong trigger metadata:** `workerDeploymentName`, `workerDeploymentBuildId` or `namespace` is empty or hardcoded | Empty means the controller did not inject (the template is missing the `""` sentinel keys); hardcoded means the webhook was bypassed | Mitigation 3 |
| **Rate limited:** resource exhausted | The frontend's 50 RPS per-namespace budget. Two scalers at 15 s cannot reach it; something else is calling the API | Mitigation 4 |

## Mitigation

1. **Frontend unreachable.** Fix the frontend first; the scaler recovers on its
   next poll.
2. **Unknown build id.** Nothing, unless the copy outlives its Deployment: then
   `kubectl -n "$NS" get wrt -o yaml` and check the controller logs for the
   failed delete.
3. **Wrong trigger metadata.** Edit
   `kubernetes/apps/<worker-deployment>-scaler.yaml` by PR; the controller
   re-renders every version's `ScaledObject`. Fix the template, never the
   rendered object.
4. **Rate limited.** Find the other caller before touching KEDA's
   `pollingInterval`.
5. Do not `kubectl delete scaledobject` to clear the error: the controller
   re-applies it within a reconcile and the HPA history is lost.

## Recovery validation

The alert expression returns nothing for two evaluation intervals (the group
evaluates every minute), and the `ScaledObject` reports `Ready=True` in
`kubectl -n "$NS" describe scaledobject "$SO"`.

## Escalation

Ticket, unless the failing version is Current and
`TemporalTaskQueueBacklogGrowing` co-fires — then it is the page. What not to
do: hand-edit trigger metadata on the rendered `ScaledObject` (Server-Side
Apply reverts it) or raise the WorkerDeployment's replicas to compensate while
leaving the broken trigger in place.

## Related

- [KedaScaledObjectErrors](KedaScaledObjectErrors.md) — the object itself, not
  its trigger.
- [TemporalTaskQueueBacklogGrowing](../temporal/TemporalTaskQueueBacklogGrowing.md)
  — the downstream symptom.
- [ADR-055](../../../proposals/adr/ADR-055-keda-worker-autoscaling/) — the `""`
  sentinel rule and the poll budget.

```bash
git log --oneline -5 -- kubernetes/apps/order-fulfillment-scaler.yaml kubernetes/apps/checkout-abandon-scaler.yaml
```
