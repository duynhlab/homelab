---
type: runbook
severity: warning
category: resources
source: "`kubernetes/infra/configs/observability/metrics/prometheusrules/kubernetes/pod-resources-alerts.yaml`"
metrics: "`kube_pod_status_phase` (kube-state-metrics)"
status: active
dashboard: "Observability → Kubernetes cluster overview"
local_stack: "not present — no Kubernetes in the compose stack"
---

# KubePodNotReady

## Meaning

Pod stuck in Pending/Unknown state for 15 minutes. A Pending pod may be
waiting on scheduling, storage, or an image, which is a
different failure class from a crash.

## Impact

The workload can't run: whatever this pod was meant to serve or process is
simply absent. For a scaled Deployment that means reduced capacity; for a
singleton (Job, operator, StatefulSet member) it means the function is missing
entirely.

## Diagnosis

- Insufficient cluster resources (CPU/memory)
- Node affinity/taint preventing scheduling
- PVC not bound
- Image pull failure

### kubectl / logs

```bash
# Check pod events for scheduling issues
kubectl describe pod -n $NAMESPACE $POD

# Check node resources
kubectl describe nodes | grep -A5 "Allocated resources"

# Check PVC status
kubectl get pvc -n $NAMESPACE
```

### PromQL

```promql
# Alert expr
# Grouping by namespace/pod here used to collapse every pending pod
# into ONE series keyed to the kube-state-metrics pod (KSM label
# collision, see above): group by the exported identity instead.
label_replace(label_replace(
  max by (exported_namespace, exported_pod) (kube_pod_status_phase{phase=~"Pending|Unknown"}) > 0,
"namespace", "$1", "exported_namespace", "(.+)"),
"pod", "$1", "exported_pod", "(.+)")
```

## Mitigation

1. If resource constrained: scale down other workloads or add nodes.
2. If PVC issue: check StorageClass and provisioner.
3. If image pull: verify image exists and credentials are correct.

## Escalation

Ticket by default — a single Pending pod with healthy siblings is a scheduling
puzzle, not an incident. Page when many pods across namespaces go Pending at
once (cluster out of capacity) or when a node-class alert such as
[KubeNodeNotReady](KubeNodeNotReady.md) co-fires. Do not force the issue by
deleting taints or slashing other workloads' requests to make room — that
trades one stuck pod for cluster-wide contention.

## Related

- [KubeNodeUnschedulable](KubeNodeUnschedulable.md) — cordoned nodes shrink
  the schedulable pool.
- [KubeDeploymentReplicasMismatch](KubeDeploymentReplicasMismatch.md) —
  Pending pods keep the Deployment below desired replicas.
