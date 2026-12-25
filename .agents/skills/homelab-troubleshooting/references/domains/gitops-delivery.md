# GitOps / delivery (Flux)

Flux failures are dependency-graph incidents: one red wave freezes everything
downstream via `dependsOn`. Find the head, not a symptom.

## Authoritative docs

- Per-alert: [FluxKustomizationNotReady](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxKustomizationNotReady/),
  [FluxSourceNotReady](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxSourceNotReady/),
  [FluxReconciliationFailure](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxReconciliationFailure/),
  [FluxSuspendedResource](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxSuspendedResource/),
  [FluxHelmReleaseNotReady](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxHelmReleaseNotReady/),
  [FluxReconcileDurationHigh](https://knowledge-base.duyne.workers.dev/docs/runbooks/gitops/FluxReconcileDurationHigh/).
- `CertManager*` runbooks also sit in `runbooks/gitops/`, but route them as
  [Secrets / TLS](secrets-tls.md).
- Dependency graph: [platform/flux-waves](https://knowledge-base.duyne.workers.dev/docs/platform/flux-waves/#waves);
  bring-up gotchas: [platform/setup](https://knowledge-base.duyne.workers.dev/docs/platform/setup/)
  and [AGENTS.md § Gotchas](../../../../../AGENTS.md#gotchas--non-obvious-rules).
- Delivery model: [platform/application-delivery.md](https://knowledge-base.duyne.workers.dev/docs/platform/application-delivery/).

## Manifests

- Cluster waves: `kubernetes/clusters/local/` (and `prod/`).
- Rules: `kubernetes/infra/configs/observability/metrics/prometheusrules/gitops/flux-alerts.yaml`.

## Safe commands (read-only first)

```bash
kubectl get kustomization -A | grep -v ' True '   # the Unknown/False set
flux get sources all -A                           # Ready=True, Suspend=False
make flux-status                                   # flux get all -A
make flux-logs                                     # controller logs
```

Read a stuck object's conditions in full before acting:

```bash
kubectl get kustomization -n flux-system <name> \
  -o jsonpath='{range .status.conditions[*]}{.type}={.status} {.reason}{"\n"}  {.message}{"\n"}{end}'
```

## The three real causes

| Message contains | Cause | Where to look |
|---|---|---|
| `dependency '…' is not ready` | Upstream wave | Follow the chain up; this is not the problem |
| `health check failed … timeout waiting for` | Applied, never became healthy | The named object's own controller |
| `failed to build` / `accumulating resources` | The manifests | `make validate`, then the overlay |

## Boundary

- Fix the head of the chain first; mitigating a downstream wave is wasted.
- **Never `kubectl apply` over Flux.** Fix in Git → `make validate` →
  `make flux-push` → `flux reconcile ks <name> -n flux-system --with-source`.
- `Unknown`/progressing states do not page and a cold bring-up retries by
  design — see [triage-and-safety § Flux traps](../triage-and-safety.md#flux-specific-traps).

## Known traps

Verified against the repo on 2026-10-29. Each line points at the doc that
owns the detail.

- Merging is not deploying: Flux serves what `make flux-push` built from the working tree. Read the live object back — [setup § Publish the manifests](https://knowledge-base.duyne.workers.dev/docs/platform/setup/#publish-the-manifests-to-the-oci-registry).
- A reconcile re-runs nothing unchanged; `force: enabled` recreates a Job only on an immutable-field failure — [application-delivery § Kustomization failure](https://knowledge-base.duyne.workers.dev/docs/platform/application-delivery/#kustomization-failure).
- Changing a HelmRelease's chart name uninstalls and reinstalls it unless `chartNameChangeStrategy: InPlaceUpdate` — [application-delivery § Chart value shapes](https://knowledge-base.duyne.workers.dev/docs/platform/application-delivery/#chart-value-shapes).
