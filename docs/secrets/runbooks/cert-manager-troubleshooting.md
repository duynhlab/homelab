---
summary: "Diagnostic steps isolate reconciliation failures in certificates, issuers, DNS-01 orders and trust bundles."
---

# Troubleshoot cert-manager and trust-manager

Use this when a `Certificate`, `ClusterIssuer`, DNS-01 `Order`, or the
trust-manager `homelab-ca-bundle` is not reconciling. Architecture, HelmRelease
values, and the deployment steps stay in
[cert-manager.md](../cert-manager.md); this runbook is the symptom-to-check
reference.

## Prerequisites

- `kubectl` and `flux` against the target cluster.
- Read access to the `cert-manager`, `envoy-gateway`, and consuming namespaces.
- For DNS-01 issues, know whether the cluster expects a real Cloudflare token
  (prod) or the local placeholder (Kind) — see
  [cert-manager.md § 9](../cert-manager.md#9-deployment-step-by-step).

## Validate the pipeline

```bash
# cert-manager pods
kubectl -n cert-manager get pods

# ClusterIssuers ready
kubectl describe clusterissuer letsencrypt-staging

# All certificates & challenges
kubectl get certificate,certificaterequest,order,challenge -A

# One certificate detail
kubectl -n envoy-gateway describe certificate platform-edge-tls

# cert-manager logs
kubectl -n cert-manager logs deploy/cert-manager -f

# Flux
flux get kustomizations
flux reconcile kustomization cert-manager-local --with-source
```

## Common issues (DNS-01)

| Symptom | Check |
|--------|--------|
| `Secret "cloudflare-api-token" not found` on ClusterIssuer | OpenBAO not seeded → see [cert-manager.md § 9](../cert-manager.md#9-deployment-step-by-step) step 1; or `ClusterSecretStore openbao` NotReady (ESO can't auth to OpenBAO — see [ESO sync failure runbook](./eso-sync-failure.md)) |
| Order stuck in `pending` | DNS-01 challenge waiting on Cloudflare TXT propagation — cert-manager retries automatically (1–2 min) |
| `cloudflare API call failed` | Token revoked or scope wrong (needs Zone\:Read + DNS\:Edit on `duynh.me`); regenerate and re-seed OpenBAO |
| LE prod rate-limit (429) | Iterate on `letsencrypt-staging` first; switch `issuerRef` to `prod` only when SANs are stable |
| Cert SAN mismatch in browser | Check `kubectl describe cert platform-edge-tls -n envoy-gateway` — SANs must include the host being browsed; add to `dnsNames` and reissue |

## trust-manager bundle troubleshooting

General pod/Flux dialect is the validation block above; the symptoms below are
`homelab-ca-bundle`-specific (the bundle is described in
[cert-manager.md § 11](../cert-manager.md#11-trust-manager--distributing-the-homelab-ca-bundle)).

```bash
kubectl -n cert-manager logs deploy/trust-manager -f
kubectl describe bundle homelab-ca-bundle
```

| Symptom | Check |
|---|---|
| Bundle status `False` | `kubectl describe bundle homelab-ca-bundle` — usually missing source ConfigMap or wrong key |
| ConfigMap not appearing in target ns | Namespace missing `platform.duynhlab.dev/needs-trust=true` |
| ConfigMap exists but is empty | trust-manager pod logs — most often the Mozilla pkg image failed to pull |
| Old CA still in bundle after rotation | Rebuild not triggered — `flux reconcile kustomization cert-manager-local --with-source` |
| In-cluster TLS to `*.duynh.me` fails `x509: … candidate authority "homelab-ca"` after a cluster rebuild | The committed `ca-source/homelab-ca.crt` predates this cluster's CA — re-export per [cert-manager.md § 11.5](../cert-manager.md#115-bootstrap-fresh-cluster), or have the consumer trust a live-issuer Certificate instead (the ADR-062 / PR #933 pattern) |

## References

- [cert-manager + Let's Encrypt + Flux CD](../cert-manager.md) — architecture, HelmRelease, ClusterIssuers, deployment
- [ESO sync failure](./eso-sync-failure.md) — when `ClusterSecretStore openbao` or an ExternalSecret is not Ready
