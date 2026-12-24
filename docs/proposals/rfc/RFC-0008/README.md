---
type: rfc
summary: "The proposal defines production controls for OpenBao and identifies which ones Kind can exercise."
status: implementable
scope: infra
created: "2026-06-29"
last_updated: "2026-08-25"
---

# RFC-0008: Production secrets hardening & local/prod parity

> **Research:** [`./research.md`](./research.md) — plain-language deep dive behind this
> RFC (auto-unseal spine), including a **local PoC** proving `seal "awskms"` auto-unseal
> is exercisable on Kind via a KMS emulator (floci) / SoftHSM. That finding is folded
> into the parity matrix below (auto-unseal control flow is now **rehearsable on Kind**).

Implementation tracking: [#1498](https://github.com/duynhlab/homelab/issues/1498). This work item does not change the record's design status.

## Summary

The platform's secrets stack (OpenBAO HA + External Secrets Operator) runs on a
local Kind cluster with deliberate **dev-grade compromises** that are unsafe for
production *and* not fully exercisable on Kind (no real cloud KMS, IdP, or public
TLS — though the auto-unseal control flow **can** be rehearsed with a KMS emulator).
This RFC defines the **production hardening target** — auto-unseal, TLS,
dynamic / non-committed credentials, OIDC, fail-closed durable audit, root-token
revocation — and, just as importantly, a **local-vs-prod parity & testing matrix**
that states exactly *what Kind can validate* versus *what needs a cloud/staging
cluster*. It is the gate a copier of this repo follows before any production use.

## Motivation

This repo is built to be **copied into real production**. PR-1 of the secrets
review corrected the docs to show that much of the "production" behaviour is in
fact a target, not the deployed state. A security audit surfaced four Critical and
three High findings (below) that would be a full compromise of the secrets tier if
shipped as-is. Because the secrets layer "can't be tested well on Kind," the team
needs (a) one authoritative hardening plan and (b) an explicit map of which
guarantees are actually validated where — so "it works on Kind" is never mistaken
for "it's production-ready."

### Goals

- A **per-feature parity matrix**: deployed-on-Kind vs production-required, and how
  to switch between them.
- A **testing strategy** that names what Kind validates vs what requires a
  cloud/staging cluster.
- A **prod Kustomize overlay** approach so the hardened variant is version-controlled
  and `make validate`-checked separately from local — never by editing local manifests.
- Close every Critical/High finding from the secrets security audit.

### Non-Goals

- Applying the production manifests now — there is no cloud cluster to validate them
  against (that is the whole point of the parity matrix). This RFC is proposal-only.
- Changing local Kind behaviour **beyond accepted hardening slices** — outside a
  ratified slice (e.g. [ADR-024](../../adr/ADR-024-floci-kms-emulator-auto-unseal/):
  floci `awskms` auto-unseal + revoke root token), local stays dev-grade for fast
  iteration. Slices that are cloud-independent (rehearsable via emulator/HSM) may be
  adopted on Kind; cloud-bound items (real KMS/IAM, OIDC, public TLS) stay proposal-only.
- Secret-scanning / pre-commit tooling and git-history purge of already-leaked dev
  creds — related, tracked separately (see Related).

## Proposal

Each item is **current (local) → production target**:

1. **Unseal** — Shamir with the unseal key + root token in the `openbao-init-keys`
   K8s Secret, re-applied by a 60s unsealer CronJob → **KMS/Transit auto-unseal**
   (`seal "awskms"` / `seal "gcpckms"` via IRSA / Workload Identity); **delete the
   unsealer CronJob**.
2. **TLS** — `tlsDisable: true` (plaintext HTTP) → cert-manager `Certificate` +
   `tls_disable=0` + `caBundle` in the ESO `ClusterSecretStore`.
3. **Credentials in Git** — dev passwords seeded from the bootstrap ConfigMap
   (`*-K1nd-2026!`) → **generated at bootstrap** (OpenBAO password policies) or
   dynamic; **zero secret values in Git**; rotate the already-committed ones.
4. **DB credential bypass** — `cart`/`order` users created with hardcoded
   `postInitSQL` passwords (ESO-bypassed) → CNPG `managed.roles` with an
   ESO-backed `passwordSecret`, and/or the **OpenBAO database secrets engine**
   (dynamic, per-pod, TTL'd `v-k8s-{role}-{ts}` users).
5. **Audit** — best-effort `file → stdout` (`… 2>/dev/null || echo`,
   `auditStorage: false`) → **fail-closed** enablement (check `bao audit list`,
   exit non-zero if absent) + **durable** `auditStorage`; verify ingestion end-to-end.
6. **Root token** — persisted in the Secret, reused for day-2 ops → **revoked after
   bootstrap**; operator access via **OIDC / AppRole**.
7. **Policy** — a `devops-admin` `path "*" { … sudo }` written on every bootstrap →
   create least-privilege policies on demand, bind admin only to an OIDC group.
8. **ESO HA** — `replicaCount: 1` → `2+` with leader election + a PodDisruptionBudget.

### Alternatives

- **Cloud secret managers only** (AWS/GCP SM, no in-cluster OpenBAO) — rejected: we
  want one ESO integration + a Vault-compatible API that also runs on Kind; cloud
  KMS still enters as the unseal backend.
- **SealedSecrets / SOPS** — rejected: no leasing, dynamic secrets, central policy,
  or audit; can't deliver dynamic DB creds.
- **Keep local compromises, document only** — rejected: leaves a copier one
  `kubectl get secret` away from full compromise with no remediation path.

## Architecture & Diagrams

Production target (contrasted with the local Kind compromises it replaces):

```mermaid
flowchart LR
    subgraph cloud["Cloud (EKS/GKE)"]
        KMS["Cloud KMS<br/>(auto-unseal)"]
        IDP["OIDC IdP<br/>(team access)"]
    end
    subgraph cluster["Cluster"]
        CM["cert-manager<br/>(TLS certs)"]
        OB["OpenBAO HA (Raft)<br/>TLS · audit fail-closed · no root token"]
        ESO["ESO<br/>(k8s auth + caBundle, HA)"]
        DB["OpenBAO DB engine<br/>dynamic v-k8s-* creds"]
        PG[("PostgreSQL")]
        APP["workloads"]
    end
    KMS -- "auto-unseal" --> OB
    CM -- "server cert" --> OB
    IDP -- "OIDC login" --> OB
    OB --> ESO -- "https + caBundle" --> APP
    OB --> DB -- "ephemeral creds" --> PG
    OB -. "audit → Vector → VictoriaLogs (durable)" .-> AUD["audit sink"]
```

> Local Kind replaces `KMS` with Shamir-key-in-a-Secret + a 60s unsealer CronJob,
> runs OpenBAO over plaintext HTTP, seeds static dev creds, and has no IdP — all the
> things this RFC hardens.

## Design Details

> The background deep dive — feature-selection reasoning, architecture, and the
> database-credential redesign — lives in [research.md](./research.md).
> Summary of the key points:

- **Prod overlay, not edits.** The hardened variant lives in a separate Kustomize
  overlay / Helm values (e.g. a `prod` overlay) that flips the seal stanza, sets
  `tls_disable=0` + mounts the cert, drops the seeded-secrets step and the unsealer
  CronJob, enables `auditStorage`, and adds the OIDC auth method. Local stays the
  default; `make validate` checks both overlays independently.
- **Enable/disable** — selecting the overlay is the switch; it is fully reversible
  (select local again). No change to the local developer flow.
- **Operator can confirm it's in use** — `bao status` shows `Seal Type: awskms`;
  `bao audit list` shows an enabled device; the ESO `ClusterSecretStore` URL is
  `https://`; `bao token lookup` on the old root token fails (revoked).
- **Drawbacks** — real production needs a cloud KMS + real cluster (IAM/Workload
  Identity binding, KMS crypto/durability) and more bootstrap ceremony (PGP/KMS init).
  The auto-unseal *control flow* can be rehearsed on Kind with a KMS emulator (floci) /
  SoftHSM ([research PoC](./research.md#worked-examples)); only the cloud-bound guarantees
  stay staging-only.

### Local-vs-prod parity & testing matrix

| Feature | Local Kind (today) | Production target | Validated by Kind? |
|---|---|---|---|
| HA / Raft storage | ✅ 3-node, PVC | same | ✅ quorum + restart-survival |
| ESO sync + k8s auth + least-priv policy | ✅ | same | ✅ app gets secret; out-of-scope path denied |
| KV v2 static secrets | ✅ | replaced by dynamic | ✅ mechanics |
| **Auto-unseal** | ❌ Shamir key in Secret + 60s CronJob | KMS/HSM/Transit | ⚠ control flow **rehearsable on Kind** via KMS-emulator (floci) / SoftHSM ([PoC](./research.md#worked-examples)); real KMS crypto + IAM/durability cloud-only |
| **TLS** | ❌ disabled | cert-manager TLS + caBundle | ⚠ self-signed mechanics only; not the prod cert path |
| **Dynamic DB creds** | ❌ not enabled; `cart`/`order` hardcoded | DB engine, per-pod TTL | ⚠ engine mechanics testable vs local PG; not cloud IAM |
| **OIDC team access** | ❌ none | OIDC | ❌ needs a real IdP |
| **No creds in Git** | ❌ dev creds committed | generated / dynamic | ✅ generated-at-bootstrap mechanics |
| **Fail-closed durable audit** | ⚠ best-effort stdout | fail-closed + `auditStorage` | ⚠ can see logs; can't prove durability/fail-closed without prod config |
| Root-token revoked | ❌ persisted | revoked post-bootstrap | ✅ revoke step testable |

**Testing tiers:**

- **Kind (local) — functional smoke:** ESO sync, policy scoping, an app receiving
  its secret, HA restart/unseal, generated-creds + DB-engine *mechanics*, and the
  **auto-unseal control flow** via a KMS-emulator (floci) / SoftHSM — PoC-proven
  (init self-unseals, restarts self-unseal), see [research](./research.md#worked-examples).
- **Staging / cloud (EKS/GKE) — the production path:** KMS auto-unseal, real TLS,
  dynamic creds against cloud IAM, OIDC login, and fail-closed + durable audit. These
  **cannot** be signed off on Kind.
- **Pre-prod gate:** a checklist mapping each Critical/High finding → the overlay
  change that closes it → the tier that validates it. No prod deploy until green.

## Security considerations

This RFC *is* the security work. It closes the audit findings: **Critical** —
unseal-key + root token in a K8s Secret, the 60s unsealer, root token never revoked,
plaintext dev creds in Git; **High** — TLS disabled, audit not fail-closed, an
always-present `path "*"` god-mode policy. Kyverno/PSS posture is unchanged
(bootstrap pods are already PSS-restricted). Trust boundary: ESO↔OpenBAO moves from
plaintext HTTP to mTLS-validated HTTPS.

## Observability & SLO impact

Add verification that the audit device is enabled and ingested (alert if absent), and
a sealed-node alert. No application SLO change. During rollout, watch ESO
`sync_calls_error_total` and OpenBAO seal status.

## Rollout & rollback

Introduce the prod overlay incrementally, one hardening item at a time, behind the
overlay selector. Rollback = select the local overlay. Blast radius is the entire
secrets tier, so each step is staged on a non-prod cluster first and gated by the
pre-prod checklist.

## Testing / verification

The parity matrix + testing tiers above are the verification plan. Each overlay is
`make validate`-checked; cloud-only features are signed off on a staging cluster, not Kind.

## Implementation History

- 2026-06-29 — `provisional`. Proposal only; no manifests applied.
- 2026-07-19 — `implementable`. **Slice 1** shipped ([ADR-024](../../adr/ADR-024-floci-kms-emulator-auto-unseal/)):
  floci `seal "awskms"` auto-unseal + revoke root token on Kind — removes the Shamir
  unseal key from `openbao-init-keys` and deletes the unsealer CronJob. Cloud-bound
  items (real KMS/IAM, OIDC, public TLS) remain proposal-only.
- 2026-07-20 — **Slice 2 groundwork** design ([ADR-025](../../adr/ADR-025-pgdog-passthrough-dynamic-db-creds/)):
  resolves the dynamic-DB-creds pooler blocker. A PoC proved PgDog `passthrough_auth`
  lets an OpenBAO dynamic user authenticate through the pooler (PG-authoritative), and
  that seamless rotation needs a PgDog upgrade (`*_allow_change`, `0.1.26`→`≥0.1.49`).
  Decision is the pooler groundwork (upgrade + passthrough, per-service users); enabling
  the DB engine, `pg_hba` group wiring, and app reconnection are later slices.

- 2026-08-07 — **New slice identified by a drill: the break-glass write path
  does not work.** RFC-0012's P2 rotation drill could not run on a fresh cluster,
  because the documented ceremony in
  [`add-secret-live-cluster.md`](../../../secrets/runbooks/add-secret-live-cluster.md)
  fails at its first step: `bao operator generate-root -init` returns
  `403 permission denied` on `PUT /v1/sys/generate-root-token/attempt`. The
  cluster was healthy and the recovery key present (awskms seal, shamir recovery
  seal, 1 share, threshold 1, OpenBAO 2.6.1, initialized, unsealed). The
  Git-first path is blocked by the same revocation, since the bootstrap Job
  detects the revoked root and exits. **Consequence: on a cluster with a revoked
  root there is currently no working documented way to write a secret** — which
  also blocks credential rotation. The fix is a slice of this RFC: either repair
  the generate-root ceremony for an auto-unseal + recovery-key cluster, or ship
  the AppRole write path this RFC already lists as planned, and then re-run the
  RFC-0012 P2 drill.

- 2026-08-25 — **Re-verified on a fresh Kind cluster: still broken, and not a
  version artefact.** `bao operator generate-root -init` returns the same
  `403 permission denied` on `PUT /v1/sys/generate-root-token/attempt`, on
  OpenBAO **2.6.2** (the 2026-08-07 finding was on 2.6.1) with the same seal
  shape — awskms seal, shamir recovery seal, 1 share, threshold 1, initialized,
  unsealed, raft storage. Eighteen days and a minor version later the ceremony
  has not started working on its own, so this slice needs the fix it names, not
  another drill.

## Related

- [Research](./research.md) — plain-language deep dive + auto-unseal PoC + Context7 audit behind this RFC.
- Decisions already shipped: [ADR-004](../../adr/ADR-004-enable-openbao-audit-logging/) (audit), [ADR-005](../../adr/ADR-005-openbao-ha-raft/) (OpenBAO HA).
- [`docs/secrets/README.md`](../../../secrets/README.md) — current-state-vs-planned banner.
- RFC backlog items this supersedes/absorbs: secret rotation (dynamic creds remove the need), and is adjacent to split-bootstrap + PushSecret.
