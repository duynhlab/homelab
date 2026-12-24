# Kubernetes substrate

Pod, workload, storage, node, and API-server failures under everything else.
Often the real cause when an "app" or "database" symptom has no application
explanation.

## Authoritative docs

- Per-alert (pods, workloads, storage, nodes, API server, network):
  [kubernetes runbooks](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/kubernetes/).
- Bring-up substrate gotchas (podman sockets, sysctls, VM disk):
  [platform/setup.md](https://knowledge-base.duyne.workers.dev/guides/platform/setup/).

## Diagnose (read-only first)

```bash
kubectl get pods -A | grep -vE ' Running| Completed'
kubectl describe pod <pod> -n <ns>          # events: scheduling, probes, image
kubectl logs <pod> -n <ns> --previous --tail=100   # last crash
kubectl get pvc -A | grep -v ' Bound'
kubectl top pods -n <ns>                     # if metrics-server is up
```

| Symptom | First look |
|---|---|
| CrashLoopBackOff | `--previous` logs, then the app/DB domain for the real error |
| OOMKilled | memory limit vs working set; `KubePodOOMKilled` runbook |
| Pending pod | node resources, PVC binding, taints/affinity |
| PVC filling | `KubePersistentVolumeFillingUp`; storage, not app |
| API `EOF` / `Forbidden` on bring-up | often Kyverno webhook or a near-full podman VM, not RBAC — [setup.md](https://knowledge-base.duyne.workers.dev/guides/platform/setup/) |

## Boundary

The substrate rarely has a one-command fix that is safe on prod. Scaling,
cordoning, and PVC deletion change state — get approval and route a persistent
cause to its owning domain (image/app, storage, policy).

## Known traps

Verified against the repo on 2026-10-29. Each line points at the doc that
owns the detail.

- On a ZFS Docker root, kubelet 1.36/1.37 crash-loops and an uncapped ARC starves Kind of RAM — [setup § Prerequisites](https://knowledge-base.duyne.workers.dev/guides/platform/setup/#prerequisites).
- `cpu: null` on a chart whose `resources` default is `{}` renders a CPU limit of 0 that the API rejects — [application-delivery §4.3](https://knowledge-base.duyne.workers.dev/guides/platform/application-delivery/#43-chart-value-shapes).
