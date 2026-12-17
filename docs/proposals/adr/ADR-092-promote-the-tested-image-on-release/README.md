# ADR-092: Promote the Tested Image on Release Instead of Rebuilding

> **Decision summary:** We will build each service image once per source
> tree and release by adding the `X.Y.Z` tag to that same digest, because a
> release must be the artifact that passed the E2E audit, not a fresh build of
> the same code. We accept that a release fails when no tested image exists for
> its tree, and that the build workflow must look an image up before building,
> in exchange for a release digest that is provably the tested one.

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Decision date** | 2026-12-17 |
| **Owners** | `duynhne` |
| **Deciders** | `duynhne` |
| **Scope** | How `build.yml` in `gha-workflows` publishes images on branch pushes and on `v*` tags |
| **Affected components** | `gha-workflows` (`build.yml`), the 11 Go service repos, `frontend`, `admin-service`, the homelab image pins |
| **Related RFC** | — |
| **Related research** | — |
| **Supersedes** | — |
| **Superseded by** | — |
| **Implementation tracking** | [#1687](https://github.com/duynhlab/homelab/issues/1687) |
| **Adoption** | Complete (2026-12-17) — 13 repositories release by promoting the tested digest |

## Context

`build.yml` runs on every push to a release branch and on every `v*` tag, and
both events run `docker build`. A branch push publishes `sha-<short>`; a tag
publishes `X.Y.Z` and `X.Y` from a second build of the same commit.

The two builds do not produce the same image. On `gha-workflows-e2e`, tag
`v0.1.1` points at commit `a913f07`; the push build `sha-a913f07` has digest
`sha256:0f8276be…` and the tag build `0.1.1` of that same commit has
`sha256:81672840…` (checked 2026-12-17 with
`docker buildx imagetools inspect`). Layer timestamps, an
`apk upgrade` that resolves newer packages, and floating base-image tags all
change between two builds.

The build attaches provenance and SBOM attestations to the pushed image index,
Trivy scans the image before push, and the caller's `docker-sign.yml` job signs
the digest with keyless cosign. Every result is tied to one digest, so a
rebuilt release image carries none of the evidence gathered on the tested one.

[ADR-091](../ADR-091-dev-and-main-branch-promotion/) adds a `dev` integration
line: Kind runs `dev` images for the E2E release audit, and `main` receives
them through a merge-commit promotion. A merge commit has a new SHA but the
same **tree** (the hash of the full content) as the `dev` commit it promotes,
as long as `main` holds no commit that `dev` lacks.

## Scope

### In scope

- Which events build an image and which only add tags.
- How a tag finds the image it releases, and what happens when none exists.
- The scans a release runs without rebuilding.

### Out of scope

- The branch model; [ADR-091](../ADR-091-dev-and-main-branch-promotion/) owns it.
- Signature verification at admission. It is tracked in the CI/CD standard;
  this decision keeps it meaningful, because a promoted image keeps the digest
  that was signed on the branch.
- Binary release assets of tool repositories (`gh-patcher`), which are not
  deployed images.
- Reproducible builds. They would make two builds match, but need pinned base
  images, package snapshots and fixed timestamps in every Dockerfile.

## Decision drivers

| Priority | Driver | Why it matters |
|---------:|--------|----------------|
| 1 | The released artifact is the tested artifact | The E2E audit's evidence only holds for the digest it ran against |
| 2 | Evidence travels with the image | Attestations, scans and any later signature are bound to one digest |
| 3 | Practise a company-style flow | "Build once, promote many" is the standard release practice |
| 4 | Small cost for one maintainer | The change lives in one shared workflow, not in 13 repos |

## Decision

Build once per source tree. Release by tagging.

- **Branch push (`dev` or `main`).** `build.yml` computes the commit's tree
  hash and looks for the image tag `tree-<tree hash>`. If it exists, the
  workflow adds `sha-<short>` to that digest and stops. If not, it builds,
  scans and pushes the image with both `sha-<short>` and `tree-<tree hash>`.
  A promotion merge commit therefore reuses the `dev` image instead of
  building it again; a hotfix, whose tree is new, is built.
- **Tag `vX.Y.Z`.** `build.yml` never builds. It looks up `tree-<tree hash>`
  of the tagged commit and adds `X.Y.Z` and `X.Y` to that digest with
  `docker buildx imagetools create`, which copies a single image index without
  changing it. It then checks that the release tag resolves to the same digest
  and scans that digest again, so CVEs published since the build are caught.
- **No image for the tree.** The tag job fails. A release with no tested
  image is an error, not a reason to build.

### Decision rules

| Rule | Required behavior |
|------|-------------------|
| **Ownership** | The first push of a tree owns its digest; later pushes and tags only add tags to it |
| **Write path** | Only a branch push may build; a tag may only add `X.Y.Z` and `X.Y` |
| **Read path** | Homelab pins `sha-<short>` (Kind) or `X.Y.Z` (releases); both resolve to the same digest for promoted content |
| **Boundary** | No rebuild on a tag, and no fallback to one |
| **Failure behavior** | A tag whose tree has no image fails; a release scan that finds a blocking CVE fails the tag job, and the fix is a new commit, not a rebuild |
| **Compatibility** | Tag names stay `sha-<short>`, `X.Y.Z`, `X.Y`; `tree-<hash>` is added |

### Decision view

```mermaid
flowchart LR
    devpush["push to dev<br/>tree T"] --> lookup{"tree-T<br/>exists?"}
    lookup -->|"no"| build["build, scan, push<br/>sha-short + tree-T"]
    lookup -->|"yes"| alias["add sha-short"]
    build --> kind["Kind E2E audit<br/>on that digest"]
    promo["promotion merge on main<br/>same tree T"] --> lookup
    tag["tag vX.Y.Z<br/>tree T"] --> find{"tree-T<br/>exists?"}
    find -->|"yes"| retag["add X.Y.Z, X.Y<br/>same digest, rescan"]
    find -->|"no"| fail["fail the release"]

    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;

    class devpush,promo,tag service;
    class lookup,find,build,alias,retag,fail platform;
    class kind data;
```

## Alternatives considered

| Option | Benefits | Costs / risks | Result |
|--------|----------|---------------|--------|
| **A — Build once per tree, tag to release** | Release digest is the tested digest; evidence carries over; no build on tags | Lookup step in `build.yml`; a release fails when its image is missing | Selected |
| **B — Rebuild on every event (today)** | Simple; every event is self-contained | Release image differs from the tested one; scans and attestations must be redone and still describe a different artifact | Rejected |
| **C — Reproducible builds** | Two builds give one digest, so rebuilding is harmless | Pinned base images and package snapshots in every Dockerfile; a single drift silently breaks the guarantee | Rejected |
| **D — Promote by `sha-<dev short>` named in the tag message** | No tree lookup | Depends on a human writing the right SHA; a hotfix has no `dev` SHA | Rejected |

### Why the selected option won

Option A makes "the release is the tested image" a property the workflow can
check, using a hash Git already computes. It needs no change in the service
Dockerfiles and covers hotfixes, whose new tree is built on `main`.

### Why the closest alternative lost

Reproducible builds (C) would remove the problem at its source, but they make
every Dockerfile and base image part of the guarantee. One unpinned package
breaks it without any failure to notice. Option A fails loudly instead.

## Consequences

### Positive consequences

- `X.Y.Z` and the `sha-<short>` that passed the Kind E2E audit point to the
  same digest; `crane digest` or `docker buildx imagetools inspect` proves it.
- Provenance, SBOM, the pre-push scan and the cosign signature stay valid for
  the release; signing it again at release time only adds a signature to the
  same digest.
- A promotion push builds nothing, so it runs in seconds.

### Negative consequences and accepted trade-offs

- A release fails when its tree has no image, for example after a registry
  cleanup removed old tags. Recovery is a new commit, which builds a new image.
- The release scan can fail on a CVE published after the build. The fix needs
  a new commit and a new pass through `dev`, not a rebuild of the old one.
- Every distinct tree keeps a `tree-<hash>` tag in GHCR; tag count grows with
  pushes.
- `build.yml` gains a lookup and a retag path to maintain and test.

### Neutral consequences

- A tree pushed again (a revert to known content) reuses its old image.
- Library repositories that publish no images are unaffected.

## Implementation obligations

| Obligation | Owner | Tracking | Completion signal |
|------------|-------|----------|-------------------|
| `build.yml`: tag `tree-<hash>`; on a branch push reuse an existing tree image | `duynhne` | #1688 | A second push of the same tree adds `sha-<short>` without a build step |
| `build.yml`: on `v*`, retag the tree image, verify the digest, rescan; fail when missing | `duynhne` | #1688 | On `gha-workflows-e2e`, `X.Y.Z` and the tested `sha-<short>` resolve to one digest |
| Roll the new `build.yml` pin out to the service repos | `duynhne` | #1692, #1693 (with ADR-091) | Every app repo pins the release of `build.yml` that contains this behavior |
| CI/CD docs describe promotion | `duynhne` | #1689 | [`docs/platform/ci-cd/branching-and-release.md`](../../../platform/ci-cd/branching-and-release.md) links this ADR |

## Validation and compliance

| Requirement | Verification |
|-------------|--------------|
| Release digest is the tested digest | `docker buildx imagetools inspect <image>:X.Y.Z` and `:sha-<short>` print one digest |
| No build on a tag | The tag run of `build.yml` has no build step executed |
| Missing image fails | A tag on a commit whose tree was never pushed fails the tag job |
| Promotion reuses the image | The `main` push after a promotion skips the build |
| Documentation | [`docs/platform/ci-cd/branching-and-release.md`](../../../platform/ci-cd/branching-and-release.md) links this ADR |

## Revisit triggers

Re-open this decision when one or more of the following become true:

- Every service Dockerfile builds reproducibly, so a rebuild yields the same digest.
- Releases need a different artifact per environment (for example build-time
  configuration), so one digest cannot serve all.
- The registry cannot keep `tree-<hash>` tags for as long as a release needs them.

A review does not automatically reverse the decision. A changed decision
requires a new ADR that supersedes this one.

## References

- [ADR-091: Promote Service Changes from dev to main](../ADR-091-dev-and-main-branch-promotion/)
- [CI/CD hub](../../../platform/ci-cd/README.md)
- [Branching and release](../../../platform/ci-cd/branching-and-release.md)
- [Docker Docs: `docker buildx imagetools create`](https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/)

## History

| Date | Status / adoption | Change |
|------|-------------------|--------|
| 2026-12-17 | Proposed / Not started | Initial draft |
| 2026-12-17 | Accepted / Not started | Accepted by the owner; tracker #1687 |
| 2026-12-17 | Accepted / Partial | gha-workflows #179 (`8862a21`): `build.yml` keys images on `tree-<hash>`, reuses them on branch pushes and promotes them on a `v*` tag. gha-workflows-e2e: `dev` build, `main` reuse and tag `v0.2.0` resolve to one digest; a tag on an unbuilt tree failed after the 15-minute wait (run 49965406458) (#1688) |
| 2026-12-17 | Accepted / Complete | The 13 application repositories pin `8862a21` (#1692, #1693). First release: every `main` push after promotion ran `mode=reuse`, every tag `mode=promote`, and each `X.Y.Z` resolves to the digest the Compose and Kind gates tested; `cosign verify` passes on all 13. `docs/platform/ci-cd/` describes promotion (#1689). Open on #1687, outside the obligations: `release-binary` does not wait for `build`; the SPAs' `main` and tag runs skip `docker-sign`, so their digests keep only the `dev` build's signature. The implementation rescans the digest **before** it adds `X.Y.Z`, the reverse of the order in the Decision, so a blocking CVE leaves no release tag behind |
| 2026-12-17 | Accepted / Complete | The 13 callers (pull requests into `dev`): `frontend` and `admin-service` sign the digest in `reuse` and `promote` runs, and the Go services' `release-binary` needs `build`, so a tag whose image step fails publishes nothing (#1687) |
