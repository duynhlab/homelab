# ADR-091: Promote Service Changes from dev to main

> **Decision summary:** Application repositories will integrate on a protected
> `dev` branch, which the Kind cluster runs, and release from a protected
> `main` branch through a promotion pull request and a `vX.Y.Z` tag, which the
> mini-PC homelab will run. We accept
> a second long-lived branch and a back-merge after every hotfix in exchange
> for a tested integration line that is separate from what we release.

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Decision date** | 2026-12-17 |
| **Owners** | `duynhne` |
| **Deciders** | `duynhne` |
| **Scope** | Branch model, CI triggers, image tags and environment mapping of the application repositories |
| **Affected components** | 11 Go service repos, `frontend`, `admin-service`, `gha-workflows` (`pr-checks.yml`), `gh-patcher` rulesets, the homelab image pins |
| **Related RFC** | [RFC-0011](../../rfc/RFC-0011/) (mini-PC homelab, provisional) — the environment that runs tags |
| **Related research** | — |
| **Supersedes** | — |
| **Superseded by** | — |
| **Implementation tracking** | [#1686](https://github.com/duynhlab/homelab/issues/1686) |
| **Adoption** | Complete (2026-12-17) — 13 repositories on `dev` + `main`; first release promoted and tagged |

## Context

Every application repository works trunk-based today. A feature branch is
squash-merged into `main`; `check.yml` runs on pull requests to `main`, and
`build.yml` runs on pushes to `main` and on `v*` tags. A push to `main` publishes
an image tagged `sha-<short>`; a tag publishes `X.Y.Z` and `X.Y`. No repository
has a `dev` branch (checked 2026-12-16 with `git ls-remote --heads origin dev`
on all 13 application repos: zero results).

The homelab repository decides what runs. Each service's InputProvider in
`kubernetes/apps/services/` pins one `image_tag`, and Flux deploys that pin to
the single Kind cluster. `kubernetes/clusters/production/` is a stub, and the
mini-PC homelab in [RFC-0011](../../rfc/RFC-0011/) is provisional with no
hardware, so there is one environment.

Three problems follow:

- **No integration line.** `main` is both where changes meet for the first
  time and what we release. A change that breaks a cross-service flow is
  already on the release branch when the E2E audit finds it.
- **The documented model is not the deployed one.** `docs/platform/gitflow.md`
  described `dev → uat → main` with dev and uat namespaces. Readers could not
  tell which parts were real.
- **No environment boundary.** With one cluster, nothing marks which images
  are candidates and which are releases.

## Scope

### In scope

- The long-lived branches of an application repository and how changes move
  between them.
- Which events run `check.yml` and `build.yml`, and the image tags each event
  publishes.
- Which environment runs which branch.
- The merge method per pull-request type.

### Out of scope

- Library and infrastructure repositories (`pkg`, `helm-charts`,
  `gha-workflows`, `images`, `homelab`). They stay trunk-based: they have no
  environment to integrate in, and consumers pin their released tags.
- Building the mini-PC homelab ([RFC-0011](../../rfc/RFC-0011/)). This ADR only
  decides that it runs `main` tags.
- Automatic image updates (Flux image automation). Pins stay pull requests.
- The future of `local-stack`. The release gate in this ADR is the
  [Kind E2E audit](../../../platform/kind-e2e-audit.md) on `dev` images.
- Signature verification at admission. It is tracked separately in the CI/CD
  standard.

## Decision drivers

| Priority | Driver | Why it matters |
|---------:|--------|----------------|
| 1 | A release is a tested set of commits | The E2E release audit must run on the exact commits that are promoted. |
| 2 | Docs match the repositories | One model, written once, with the not-yet-done parts labelled. |
| 3 | Practise a company-style flow | The platform is a learning copy of production practice, not a demo. |
| 4 | Small cost for one maintainer | Every extra branch and gate is paid for on each change. |

## Decision

Application repositories will use two protected long-lived branches, `dev` and
`main`, and an optional third, `uat`, that stays unused until a UAT environment
exists.

- **`dev`** is the default branch and the integration line. Feature branches
  start from `dev` and are squash-merged into it. A push to `dev` builds,
  scans, signs and publishes `sha-<short>`. The Kind cluster is the dev
  environment: homelab pins `dev` images there for integration and the E2E
  audit.
- **`main`** is the release line. It changes only through a promotion pull
  request from `dev` or a hotfix pull request. Promotion uses a **merge
  commit**, so `dev` and `main` keep a shared history and the next promotion
  does not conflict with the last one. A `vX.Y.Z` tag on `main` releases the
  image that was already built and tested from the same content; it does not
  build again ([ADR-092](../ADR-092-promote-the-tested-image-on-release/)). The
  mini-PC homelab pins only `X.Y.Z`
  (reference — RFC-0011 is provisional and nothing is deployed there).
- **Hotfixes** branch from `main`, merge into `main`, are tagged, and are then
  merged back into `dev` through a pull request. A promotion pull request is
  blocked while `main` holds a commit that `dev` does not.
- **`uat`** is optional per repository. A repository turns it on only when a UAT
  environment can run it; until then promotion goes `dev → main`.

### Decision rules

| Rule | Required behavior |
|------|-------------------|
| **Ownership** | `dev` is the default branch; `main` holds only promoted or hotfixed commits. |
| **Write path** | No direct pushes to `dev` or `main`. `main` accepts pull requests whose head is `dev`, `uat` or `hotfix/*`. |
| **Merge method** | Feature → `dev`: squash. `dev` → `main` and back-merges: merge commit. |
| **Read path** | Kind pins `sha-<short>` images built from `dev`; the mini-PC homelab pins `X.Y.Z` from `main` tags. |
| **Boundary** | Library and infrastructure repositories stay trunk-based on `main`. |
| **Failure behavior** | A failed E2E audit on `dev` blocks the promotion pull request; it does not revert `dev`. |
| **Compatibility** | Tags keep the `vX.Y.Z` form; the image tag keeps `X.Y.Z` without `v`. |

### Decision view

```mermaid
flowchart LR
    feat["feat/* fix/*"] -->|"squash PR"| dev["dev<br/>default branch"]
    dev -->|"push: sha-&lt;short&gt;"| kind["Kind<br/>dev environment"]
    dev -->|"promotion PR<br/>merge commit"| main["main"]
    main -->|"tag vX.Y.Z"| prod["mini-PC homelab<br/>RFC-0011, not deployed"]
    hotfix["hotfix/*"] -->|"PR"| main
    main -.->|"back-merge PR"| dev

    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;

    class feat,dev,main,hotfix service;
    class kind platform;
    class prod planned;
```

## Alternatives considered

| Option | Benefits | Costs / risks | Result |
|--------|----------|---------------|--------|
| **A — `dev` + `main`, optional `uat`** | Integration line separate from release; matches the E2E release gate; one extra branch | Back-merges after hotfixes; promotion PRs to review | Selected |
| **B — Trunk-based on `main` (today)** | Simplest; no back-merges | No candidate line; the release audit runs on what is already on the release branch | Rejected |
| **C — `dev` + `uat` + `main`, all required** | Full three-stage promotion | A `uat` branch with no environment to run it is a branch nobody tests | Rejected |
| **D — Trunk plus `release/*` branches** | Patch old releases in parallel | We support only the latest release; nothing needs a maintained line | Rejected |

### Why the selected option won

Option A is the smallest change that separates "integrated" from "released".
It gives the E2E release audit a fixed set of commits to test on Kind before
they reach `main`, and keeps the third stage available without paying for it
now.

### Why the closest alternative lost

Trunk-based development (B) is cheaper and many teams ship well with it, but
it relies on feature flags and fast rollback to keep `main` releasable. This
platform has neither, and its release gate is a full audit run, so the gate
needs a candidate line in front of `main`.

## Consequences

### Positive consequences

- `main` and its tags hold only commits that passed the E2E audit on Kind.
- The Kind pins name a candidate (`sha-<short>`) or a release (`X.Y.Z`) by their
  form, so a reader can tell which one runs.
- The CI/CD docs describe one model, with the tag-environment steps labelled
  by RFC-0011's status.

### Negative consequences and accepted trade-offs

- Every hotfix needs a back-merge pull request into `dev`. A missed back-merge
  regresses the fix in the next promotion.
- Promotion pull requests add a review step per release.
- `main` cannot require linear history, because promotions are merge commits.
- Kind may run unreleased images. Pins in homelab must say which form they use.

### Neutral consequences

- Dependabot and Renovate target `dev` (the default branch).
- The `pr-checks.yml` branch-name allowlist is unchanged; a new check limits
  the head branch of pull requests into `main`.

## Implementation obligations

| Obligation | Owner | Tracking | Completion signal |
|------------|-------|----------|-------------------|
| Create `dev` from `main` and make it the default branch in each application repo | `duynhne` | #1692 (pilot), #1693 | `gh repo view --json defaultBranchRef` returns `dev` on 13 repos |
| Run `check.yml` on PRs to `dev` and `main`; `build.yml` on pushes to `dev` and `main` and on `v*` | `duynhne` | #1692, #1693 | A `dev` push publishes `sha-<short>` |
| Allow only `dev`, `uat` and `hotfix/*` heads into `main` (`pr-checks.yml`) | `duynhne` | #1690 | A PR from `feat/*` into `main` fails `pr-checks` |
| Block a promotion while a hotfix is not merged back into `dev` (`pr-checks.yml`) | `duynhne` | #1690 | A promotion PR fails while `git rev-list --no-merges dev..main` is not empty |
| Rulesets: Base Protection on `dev` and `main`; Release Tags on `v*` | `duynhne` | #1691 | `gh api repos/<repo>/rulesets` lists both |
| Point Dependabot at `dev` | `duynhne` | #1692, #1693 | New bot PRs target `dev` |
| CI/CD docs describe this model | `duynhne` | this PR | [`docs/platform/ci-cd/`](../../../platform/ci-cd/README.md) |

## Validation and compliance

| Requirement | Verification |
|-------------|--------------|
| `dev` is the default branch | `gh repo view <repo> --json defaultBranchRef` |
| No direct pushes | Ruleset `non_fast_forward` + pull request rule on `dev` and `main` |
| `main` heads are restricted | `pr-checks` job result on a PR from a feature branch into `main` |
| Hotfixes are back-merged | `pr-checks` job result on a promotion PR while `main` has a commit `dev` lacks |
| Release audit ran on the promoted commits | The promotion PR body carries the Kind E2E evidence table for the `dev` SHAs |
| Documentation | [`docs/platform/ci-cd/branching-and-release.md`](../../../platform/ci-cd/branching-and-release.md) links this ADR |

## Revisit triggers

Re-open this decision when one or more of the following become true:

- A second environment exists that can run `uat` (turn `uat` on per repo).
- The mini-PC homelab runs and promotion needs approval gates.
- Back-merges are missed in two consecutive releases.
- Feature flags and automated rollback make a trunk-based release safe.

A review does not automatically reverse the decision. A changed decision
requires a new ADR that supersedes this one.

## References

- [RFC-0011: Homelab migration — Kind to mini PCs](../../rfc/RFC-0011/)
- [CI/CD hub](../../../platform/ci-cd/README.md)
- [Branching and release](../../../platform/ci-cd/branching-and-release.md)
- [Kind E2E audit](../../../platform/kind-e2e-audit.md)
- [GitHub Docs: about rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)

## History

| Date | Status / adoption | Change |
|------|-------------------|--------|
| 2026-12-16 | Proposed / Not started | Initial draft |
| 2026-12-17 | Proposed / Not started | Tag releases the tested image (ADR-092); promotions blocked until hotfixes are merged back |
| 2026-12-17 | Accepted / Not started | Accepted by the owner; tracker #1686 |
| 2026-12-17 | Accepted / Partial | gha-workflows #180: `pr-checks` admits only `dev`, `uat` and `hotfix/*` into `main` and fails a promotion while a hotfix is not merged back (gha-workflows-e2e #18–#23). gh-patcher #41: `gh-main-branch-ruleset` (loose) for `main`, `dev` strict, `gh-release-tag-ruleset` on `v*` (#1690, #1691) |
| 2026-12-17 | Accepted / Partial | Pilot on `user-service` (#1692), then the other 12 repositories (#1693): `dev` is the default branch, both workflow files trigger on `dev` and `main`, Dependabot targets `dev`, and all three rulesets apply |
| 2026-12-17 | Accepted / Complete | First release on the model: Kind ran the 13 `dev` images (homelab #1699, #1694), the Compose and Kind gates were `ELIGIBLE`, and 13 promotion pull requests merged with merge commits whose trees equal the tested `dev` trees. `docs/platform/ci-cd/` describes the model (#1695). Still open, outside the obligations: reviewer team instead of the admin bypass (#1698) |
| 2026-12-17 | Accepted / Complete | gh-patcher #42: `pr-checks / validate-pr` and `gitleaks / Gitleaks Scan` are required in the 13 repositories and `main` accepts merge commits only, so a wrong head, an unmerged hotfix or a squash promotion blocks the merge. `platform-team` holds `push` and is a code owner; the admin bypass stays until a non-author approval is exercised (#1698) |
