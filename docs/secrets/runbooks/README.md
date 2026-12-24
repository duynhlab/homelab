---
summary: "Operations procedures cover OpenBao, External Secrets Operator and their Flux dependencies."
---

# Secrets runbooks

Task-focused operations and troubleshooting procedures for OpenBAO, ESO, and
secrets-related Flux dependencies.

## Convention

These are **procedural task runbooks**: one-line hook → optional scope table →
prerequisites → numbered steps → expected results and recovery. Keep dated
verification evidence beside the procedure it verifies. The per-alert template at
[`../../observability/runbooks/_TEMPLATE.md`](../../observability/runbooks/_TEMPLATE.md)
governs **alert** runbooks only and does not apply here.

## Setup and bootstrap

| When to use | Runbook |
|---|---|
| Verify a fresh local OpenBAO bootstrap, re-run the Job, or seed prod Cloudflare token | [OpenBAO initial setup](./openbao-initial-setup.md) |
| OpenBAO pods are sealed (floci auto-unseal failed) or `secrets-local` is stuck | [OpenBAO unseal and stuck reconciliation](./openbao-unseal.md) |
| Save or restore OpenBAO Raft data | [Raft snapshot and restore](./raft-snapshot-restore.md) |

## Day-2 operations

| When to use | Runbook |
|---|---|
| Add a new static secret synced by ESO | [Add ESO-managed secret](./add-eso-secret.md) |
| Write a KV secret on a live cluster (staff OIDC login; ceremony = issuer-down fallback) | [Add or write a KV secret on a live cluster](./add-secret-live-cluster.md) |
| Rotate a static OpenBAO KV v2 secret | [Rotate static secret](./rotate-static-secret.md) |
| Put a new service's runtime DB password under OpenBAO rotation (ADR-025, ADR-089) | [Add service dynamic credentials](./add-service-dynamic-credentials.md) |
| Revoke a token or credential after compromise | [Revoke compromised credential](./revoke-compromised-credential.md) |

## Troubleshooting

Agents reach these runbooks through the
[homelab-troubleshooting skill](../../../.agents/skills/homelab-troubleshooting/SKILL.md).

| When to use | Runbook |
|---|---|
| ExternalSecret or ClusterSecretStore is not ready | [ESO sync failure](./eso-sync-failure.md) |
| A Certificate, ClusterIssuer, DNS-01 Order, or the `homelab-ca-bundle` is not reconciling | [cert-manager and trust-manager troubleshooting](./cert-manager-troubleshooting.md) |
| ESO fails about one hour after bootstrap with `permission denied` | [Reviewer JWT auth failure](./reviewer-jwt-auth-failure.md) |
| A service runtime static-role password stops syncing or rotating (ADR-025, ADR-089) | [Dynamic credentials debug](./dynamic-credentials-debug.md) |

## Rules

| Rule | Why |
|---|---|
| Check the current deployed state first | Some OpenBAO features in the docs are planned, not enabled locally |
| Prefer `flux reconcile ... --with-source` after GitOps changes | Keeps the cluster aligned with the repo |
| Do not copy local floci/recovery-key practices to production | The local Kind pattern is intentionally unsafe for production learning |
| Keep secrets out of Git | Local placeholders are exceptions documented in the OpenBAO bootstrap flow |
