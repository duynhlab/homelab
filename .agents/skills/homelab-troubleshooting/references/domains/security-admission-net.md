# Security / admission / network

Two fences: Kyverno admission (what may be applied) and NetworkPolicy
segmentation (what may talk to what). Both deny in ways that masquerade as
other failures.

## Authoritative docs

- Security hub (the two fences): [security/README.md](https://knowledge-base.duyne.workers.dev/guides/security/).
- Kyverno policy catalog + modes: [security/policy-catalog.md](https://knowledge-base.duyne.workers.dev/guides/security/policy-catalog/),
  platform view [platform/kyverno.md](https://knowledge-base.duyne.workers.dev/guides/platform/kyverno/).
- Exceptions register (owner + TTL): [security/policy-exceptions.md](https://knowledge-base.duyne.workers.dev/guides/security/policy-exceptions/).
- East-west allow matrix: [security/network-policies.md](https://knowledge-base.duyne.workers.dev/guides/security/network-policies/).
- Kyverno alerts: [kyverno runbooks](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/kyverno/).

## Manifests

- `kubernetes/infra/configs/kyverno/cluster-policies/` and `.../exceptions/`.
- `kubernetes/infra/configs/network-policies/`.

## Diagnose

- **Admission deny** during a Flux apply shows as a Kustomization that won't
  build/apply, or API `EOF` under webhook latency. Check Kyverno events and the
  policy; the [admission rules](../../../../../AGENTS.md#kyverno-admission-rules)
  are the quick checklist (namespace, image tag, resources, probes, PSS).
- **Connectivity despite healthy pods** is usually NetworkPolicy. Sweep it:

```bash
make db-isolation                 # pg_hba + policy into the data tier
make edge-isolation ARGS=--live   # edge allow-list
```

## Boundary

- A firing `Kyverno*` metric alert → its runbook file. A *policy deny* during
  apply → the platform/catalog docs + events.
- **Do not loosen a policy** to pass admission. If an exception is justified, it
  is a PR under `kyverno/exceptions/` with `owner` + `expires-at` and a
  [policy-exceptions](https://knowledge-base.duyne.workers.dev/guides/security/policy-exceptions/) update —
  not a mitigation you apply live.
