---
name: platform-engineer
description: >-
  The homelab owner's operating procedure for GitOps, Kubernetes,
  observability, databases, secrets, security, gateway and API contracts, and
  the owner's standing working rules. Use for non-trivial work in this repo;
  it routes docs to homelab-docs, design records to homelab-proposals,
  incidents to homelab-troubleshooting, and application code and shared CI to
  their owning repositories.
metadata:
  version: "4.0.0"
---

# Platform engineer (homelab)

Homelab owns the delivery path, day-2 operations and guardrails: GitOps
correctness, alerts/runbooks/SLOs, Kyverno, NetworkPolicy and secrets, and docs
that match the manifests. Prefer the existing patterns (Flux `dependsOn`,
ResourceSets, the Kyverno catalog) over new abstractions.

## Which repository

| Work | Repository |
|------|------------|
| Handlers, business logic, unit/integration tests | the matching `*-service` or `frontend` |
| Shared Go libraries | `duynhlab/pkg` |
| `duynh` (workloads) and `slo` charts | `duynhlab/helm-charts` |
| Reusable CI workflows | `duynhlab/gha-workflows` |
| Cluster manifests, pins, ingress, NetworkPolicy, a service's observability | **homelab** |

Index: [`docs/README.md` § Repositories](../../../docs/README.md#repositories).
Sibling repos are checked out next to homelab (`../<name>-service`, `../pkg`).

## API truth lives in `docs/api/`

Trust [`docs/api/`](../../../docs/api/README.md), not service READMEs, for
routes, payloads, deployment status, the call graph and ownership. Explain a
contract in your own words and link its file; never make another page a
competing copy of routes or payloads. Change the owning `docs/api/` file in the
PR that changes the contract.

| Question | Open |
|----------|------|
| Shared URL, auth, gRPC, call graph, journeys | [`docs/api/api.md`](../../../docs/api/api.md) |
| Per-service routes, RPCs, payloads | [`docs/api/{service}.md`](../../../docs/api/README.md#service-contracts) |
| Feature ownership and gaps | [`docs/api/microservices.md`](../../../docs/api/microservices.md) |
| Temporal / workflows | [`docs/api/workflows.md`](../../../docs/api/workflows.md), [`docs/api/temporal.md`](../../../docs/api/temporal.md) |
| Ownership rules | [`docs/api/README.md` § Document Ownership](../../../docs/api/README.md#document-ownership) |

Before an API-facing edit (routes, gateway, NetworkPolicy, service manifests),
read the service's file and [`api.md` edge exposure](../../../docs/api/api.md#edge-exposure).
When an ADR's adoption completes or an RFC is implemented, sync `docs/api/`:
the ADR says why, the contract says what was built.

## Domains

One task has one primary domain. Cross-domain work states ownership and rollout
order, including the Flux wave order.

| Domain | Start here |
|--------|------------|
| API / microservices | [`docs/api/README.md`](../../../docs/api/README.md) |
| GitOps / delivery | [`docs/platform/application-delivery.md`](../../../docs/platform/application-delivery.md) |
| Controllers / infra | [`kubernetes/infra/README.md`](../../../kubernetes/infra/README.md) |
| Observability | [`docs/observability/README.md`](../../../docs/observability/README.md) |
| Databases | [`docs/databases/architecture.md`](../../../docs/databases/architecture.md) |
| Secrets / TLS | [`docs/secrets/README.md`](../../../docs/secrets/README.md) |
| Security / policy | [`docs/security/README.md`](../../../docs/security/README.md) |
| Bootstrap | [`terraform/README.md`](../../../terraform/README.md) |
| Local e2e | [`local-stack/README.md`](../../../local-stack/README.md) |
| CI/CD and releases | [`docs/platform/ci-cd/branching-and-release.md`](../../../docs/platform/ci-cd/branching-and-release.md) |
| Design records | [`docs/proposals/README.md`](../../../docs/proposals/README.md) |

## How to work

1. Find the owning repository and any existing issue in
   [work tracking](../../../docs/platform/work-tracking.md): its next action,
   blockers and completion evidence. An answer, review or diagnosis reports
   evidence and changes nothing; change files only when asked to implement.
2. Read the domain hub and the real code, manifests or runbook. Check what is
   deployed before changing topology docs.
3. Match the gate to the change: a focused PR for a fix, a dependency bump or a
   narrow docs correction; an RFC/ADR when the design is substantial or
   contested ([homelab-proposals](../homelab-proposals/SKILL.md),
   [when to write an RFC](../../../docs/proposals/rfc/README.md)).
4. A new component or signal brings its alerts, runbook, SLO and dashboard
   where relevant.

## Verification and release

- Run `make validate` before every push, docs-only changes included.
- Touched docs and comments follow
  [homelab-docs conventions](../homelab-docs/references/conventions.md).
- A change that reaches a release goes through the gates in
  [Working with the owner](#working-with-the-owner) rule 1.
- Before you stop, the issue has the evidence, what is left and the next action,
  with its Project status set
  ([work tracking](../../../docs/platform/work-tracking.md#complete-and-resume-work)).
  Keep Verification open while a gate is still pending.

## Working with the owner

These come from the owner's corrections and bind every agent in this repo.

1. **Release by the dev/main flow.** Merge to `dev`, run the `dev` image on
   Kind, pass both gates (local-stack and Kind audits) on the exact SHAs,
   promote `dev` → `main` with a merge commit that still matches the tested
   SHA, then tag; the tag must resolve to the tested digest. Steps and checks:
   [branching and release § Cut a release](../../../docs/platform/ci-cd/branching-and-release.md#cut-a-release).
   The owner may defer a gate; say so in the tag message.
2. **The owner decides merges.** Get every PR green and hand it over. A merge
   grant covers only the PRs it names. `--admin` bypasses the missing review
   ([#1698](https://github.com/duynhlab/homelab/issues/1698)), never a red or
   pending check.
3. **Watch CI to the end.** After every push, wait for the checks before you
   report. While commits are still coming, say "more commits coming, do not
   merge".
4. **Stage named paths only.** Never `git add -A`, `.` or a directory: the
   owner keeps untracked notes in these repos.
5. **Evidence, not memory.** Versions, defaults and "X cannot do Y" claims come
   from Context7 or the unpacked artifact (chart, image, binary), not from
   training data or an earlier review. Put upstream evidence in the ADR.
6. **Read the code.** What a binary reads or wires is in its Go source;
   manifest comments describe intent, not behaviour.
7. **Dependency PRs.** Merge fixes and releases with nothing to adopt once CI is
   green. Hold a breaking change, or a feature homelab would adopt by changing
   the repo, with a PR comment saying why, and take it to the owner. UI-only
   features do not hold a bump.
8. **One stack at a time.** Never run local-stack and Kind together; the host
   runs out of memory. Tear one down before starting the other.
9. **Pre-deployment platform.** Nothing runs in production: `docs/api/` states
   the target contract and changes cut over clean, with no compatibility
   windows. Runbooks still describe what runs today.
10. **Envoy-Gateway-native edge.** Design for Envoy Gateway and the Gateway API;
    Kong is history.
11. **Explain the mechanism.** The owner is architect and operator and learns
    from the docs: explain with the platform's own components and compare with
    upstream when asked. Chat follows the owner's language; repository text is
    English.

## Other skills

Repository skills win over generic ones. When an IDE skill is available and its
workflow fits, use it; its absence removes no gate here.

| Work | Skill | Homelab gate |
|------|-------|--------------|
| Research, RFC, ADR | [homelab-proposals](../homelab-proposals/SKILL.md), research in [proposals-researcher](../../agents/proposals-researcher.md) | owner approves the RFC number |
| Docs page, runbook, hub | [homelab-docs](../homelab-docs/SKILL.md) | `make docs-check`, hub link |
| Draw.io (asked by name, or an existing `.drawio`) | [homelab-drawio](../homelab-drawio/SKILL.md) | Mermaid stays the default |
| Incident triage, debug-note cleanup | [homelab-troubleshooting](../homelab-troubleshooting/SKILL.md) | runbook index |
| Branch, commit, PR text / worktrees | [git-pr](../git-pr/SKILL.md) / [git-worktrees](../git-worktrees/SKILL.md) | prove a branch landed before deleting it |
| Live Flux failure | `gitops-cluster-debug` | `make flux-status` |
| Local-stack Phase B | `agent-browser` | [e2e-audit Phase B](../../../local-stack/docs/e2e-audit.md#phase-b--real-browser-agent-browser-8-min) |
| Secrets or other high-stakes change | `doubt-driven-development`, `security-and-hardening` | Kyverno catalog |
| Observability | `observability-and-instrumentation` | alert catalog + runbook |
