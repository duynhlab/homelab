# CI/CD standard

The rules every application repository's GitHub Actions pipeline follows. A
repository that meets them produces images that are scanned before they reach
the registry, signed, traceable to one commit, and released only from a tag.

This page states requirements. How the pipeline runs is in
[Pipeline](pipeline.md); how to move a change to a release is in
[Branching and release](branching-and-release.md).

| Quick facts | |
|---|---|
| **Page type** | Reference (normative) |
| **Applies to** | The 13 application repositories listed in the [CI/CD hub](README.md) |
| **Mirrors** | `.github/workflows/{check,build}.yml` in each repo; `duynhlab/gha-workflows` |
| **Evidence context** | Caller workflows of the 13 repos and `gha-workflows` `d65de35`, 2026-12-16; branch model, triggers and release by tree re-checked against `gha-workflows` `8862a21` and the 13 callers on `dev`, 2026-12-17 |
| **Not this page** | The pipeline walkthrough ([Pipeline](pipeline.md)); test conventions ([Testing and quality gates](testing-and-quality.md)) |

## Overview

A repository runs two workflow files. `check.yml` runs on pull requests and
proves the change: tests, lint, dependency vulnerability scan, secret scan,
code analysis. `build.yml` runs on
pushes and tags and produces the artifact: it builds the image, scans it before
pushing, pushes it, and signs it. Both files call reusable workflows from
`duynhlab/gha-workflows`, so the logic lives in one place and each repository
supplies only inputs.

A pushed image is never released by being pushed. A release is a `vX.Y.Z` tag,
and an environment runs an image only when the homelab repository pins it.

## Motivation

The pipeline holds two kinds of power: a token that can push to the registry,
and an OIDC identity that can sign. Anything that runs in a privileged job can
use both. Most of these rules exist to keep untrusted input — a pull request
from a fork, a branch name, a mutable action tag — away from that power.

The rest exist so that a running image can be traced back: from the pin in
homelab to a tag, from the tag to a commit, from the commit to the checks that
passed on it.

## Conventions

The key words **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT** and **MAY** are
used as in RFC 2119. A rule marked **Gap** is not met by every repository today;
[Limits and gaps](#limits-and-gaps) lists who does not meet it.

| Term | Meaning |
|---|---|
| **Application repository** | A service or SPA repository that ships an image: 11 Go services, `frontend`, `admin-service` |
| **Shared workflow** | A reusable workflow in `duynhlab/gha-workflows`, called with `uses:` at job level |
| **Caller** | The workflow file in the application repository that calls a shared workflow |
| **Privileged job** | A job that holds `packages: write`, `contents: write` or `id-token: write` |
| **Pin** | The `image_tag` value in `kubernetes/apps/services/<name>.yaml` that decides what an environment runs |

## Workflow files

- A repository **MUST** have exactly two pipeline files: `check.yml`, triggered
  only by `pull_request`, and `build.yml`, triggered only by `push`.
- A repository **MUST NOT** add `pull_request` to `build.yml`. Mixing events
  appends `(pull_request)` or `(push)` to check names, and the rulesets match
  the bare name.
- A repository **MUST** call shared workflows for test, dependency scan,
  secret scan, analysis, image build, scan and sign. It **MUST NOT** copy their steps inline.
- A repository **SHOULD** start from [`templates/check.yml`](templates/check.yml)
  and [`templates/build.yml`](templates/build.yml).

Branch triggers follow [ADR-091](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md),
in all 13 repositories:

| File | Triggers |
|---|---|
| `check.yml` | `pull_request` to `dev`, `main` |
| `build.yml` | `push` to `dev`, `main`, tags `v*` |

## References to actions and workflows

- A third-party action **MUST** be referenced by its full 40-character commit
  SHA, followed by a version comment: `uses: docker/build-push-action@<sha> # v7`.
  A tag such as `@v7` can be moved to different code after you review it.
  **Gap.**
- A shared workflow **MUST** be referenced by commit SHA with a `# main`
  comment. Dependabot opens the pull request that moves the SHA, so a change in
  `gha-workflows` reaches a repository only through a reviewed bump.
- Dependabot **MUST** be enabled for the `github-actions` ecosystem so that SHA
  pins do not go stale.

## Permissions

- The workflow **SHOULD** set `permissions:` at the top level to the least that
  any job needs, normally `contents: read`, and widen per job.
- Each privileged job **MUST** declare its own `permissions:` block. The table
  is the expected scope:

| Job | Permissions |
|---|---|
| `check`, `pr-checks` | `contents: read` |
| `security` | `contents: read`, `security-events: write` |
| `gitleaks`, `trivy-report` | `contents: read`, `security-events: write` |
| `sonar` | `contents: read`, `pull-requests: read` |
| `build` | `contents: read`, `packages: write`, `actions: read` |
| `docker-sign` | `contents: read`, `packages: write`, `id-token: write` |
| `release-binary` | `contents: write`, `id-token: write` |
| `notify` | `actions: read` |

- A privileged job **MUST** run only on `push` events to a protected branch or a
  `v*` tag. It **MUST NOT** run on `pull_request`, on `pull_request_target`, or on
  an unrestricted `workflow_dispatch`.
- A caller **SHOULD** pass named secrets (`SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}`)
  instead of `secrets: inherit`.

## Untrusted input

Branch names, tag names, commit messages, pull-request titles and bodies,
labels, file paths and `workflow_dispatch` inputs can be set by whoever opens
the pull request.

- A workflow **MUST NOT** expand these values inside `run:` with `${{ }}`. It
  **MUST** pass them through `env:` and quote the shell variable.
- A workflow **MUST NOT** use `pull_request_target` to check out or run code
  from the pull request's head.
- A privileged job **MUST NOT** consume a cache or artifact written by a
  pull-request run without checking it.

## Concurrency

- `check.yml` **SHOULD** cancel superseded runs:
  `group: ${{ github.workflow }}-${{ github.ref }}`, `cancel-in-progress: true`.
  **Gap.**
- `build.yml` **MUST NOT** set `cancel-in-progress: true`. A run cancelled after
  the push and before the sign leaves an unsigned image in the registry.

## Image security

- The image **MUST** be scanned by Trivy before it is pushed, and pushed only if
  the scan passes. Every platform in the pushed index **MUST** be scanned: the
  amd64 image before the push, the arm64 image by digest right after it. The
  scanned image **SHOULD** be the pushed digest. **Gap.** A `CRITICAL` finding
  with a fix available blocks the push or fails the arm64 scan
  (`scan-block-severity`, default `CRITICAL`); `HIGH` and below are reported in
  the job summary and do not block.
- An accepted finding **MUST** go in `.trivyignore.yaml` with an expiry date and
  a reason. The gate itself **MUST NOT** be loosened for one CVE.
- Every pushed image **MUST** be signed with Cosign keyless signing, using the
  workflow's OIDC identity, on the digest the build produced.
- The image **MUST** be named `ghcr.io/duynhlab/<repo>/<repo>`. Database
  migrations ship inside that image; there is no second image per service.
- A branch push **MUST** publish `sha-<short>`, and `tree-<hash>` when it
  built the image. A `vX.Y.Z` tag **MUST** publish `X.Y.Z` and **MAY** publish
  `X.Y`; it **MUST NOT** move `sha-<short>`. No workflow **MUST** publish
  `latest` or a branch-name tag.
- An image **MUST** be built at most once per source tree: a push whose tree
  already has an image adds its tag to that digest
  ([Pipeline § Build once per source tree](pipeline.md#build-once-per-source-tree)).
- A release **MUST** promote the digest built from the same tree and tested,
  never rebuild it: the tag run rescans that digest and adds `X.Y.Z`, and
  fails when the tree has no image
  ([ADR-092](../../proposals/adr/ADR-092-promote-the-tested-image-on-release/README.md)).
- A pin **MUST** name `sha-<short>` or `X.Y.Z`, never `X.Y` (it moves) and never
  `latest` (admission rejects it).
- Admission **SHOULD** verify the Cosign signature against the expected
  workflow identity. **Gap:** no Kyverno policy verifies signatures yet, so a
  signature is recorded but never checked.
- A repository **MAY** attach an SBOM with `sbom: true` on the build job.

## Required checks

Branch protection is applied by [Rulesets](rulesets.md). A pull request **MUST**
pass these checks before it merges:

| Repository type | Required checks |
|---|---|
| Go service, React SPA, `pkg` | `check / Test`. `security / Security Gate`, `gitleaks / Gitleaks Scan` and `sonar / SonarCloud Analysis` run on every application pull request but are not required |

- A required check **MUST** run on every pull request. A check skipped by a path
  filter never reports, and the pull request waits forever.
- The SonarQube Cloud gate **SHOULD** fail the job (`fail-on-quality-gate: true`).
  **Gap:** every repository passes `false`, so the gate is measured, not
  enforced. See [Testing and quality gates](testing-and-quality.md#sonarqube-cloud-gate).

## Branches and releases

The full procedure is in [Branching and release](branching-and-release.md).

- `dev` and `main` **MUST NOT** accept direct pushes or force pushes.
- Feature pull requests **MUST** target `dev`. `main` **MUST** take only a
  promotion from `dev` (or `uat`) or a `hotfix/*` pull request; `pr-checks.yml`
  fails any other head. A promotion **MUST** be merged with a merge commit;
  nothing enforces the method. **Gap.**
- A `vX.Y.Z` tag **MUST** follow semantic versioning and **MUST NOT** be moved
  or deleted once pushed (enforced by `gh-release-tag-ruleset`).
- In the dev/main model, `dev` **MUST** require pull requests to be up to date
  (strict); `main` **MUST NOT**, and a promotion **MUST** fail while `main`
  holds a hotfix not merged back into `dev`
  ([Rulesets](rulesets.md#why-main-is-loose-in-the-devmain-model)).
- A release **MUST** pass the [local-stack E2E audit](../../../local-stack/docs/e2e-audit.md)
  and the [Kind E2E audit](../kind-e2e-audit.md) on the `dev` commits it
  promotes, and the promotion pull request **MUST** link the evidence.

## Supply-chain automation

- Dependabot **MUST** cover `github-actions`, the language ecosystem (`gomod` or
  `npm`) and `docker` base images.
- The repository's dependency graph **MUST** be enabled; Dependency Review in
  `security.yml` reads it.
- A base image **SHOULD** be pinned by digest and rebuilt on a schedule, so base
  fixes land without a code change.

## Threat model

The rules above defend against these cases:

- **Compromised third-party action.** A tag is moved to malicious code. SHA
  pinning means the repository keeps running the reviewed code.
- **Malicious pull request.** A fork changes a workflow or a test to steal a
  token. A run for a fork's pull request gets a read-only token and no
  secrets, and no `check.yml` job holds `packages: write` or `id-token: write`.
- **Injection through metadata.** A branch named `` a";curl…;" `` runs in a
  shell. Passing it through `env:` makes it data.
- **Vulnerable image reaching a cluster.** The scan runs before the push, so a
  blocked image never exists in the registry for Flux to pull.
- **Swapped image.** Someone pushes a different image under a known tag. Pins of
  `sha-<short>` and `X.Y.Z` plus signature verification (a gap today) detect it.

Out of scope: a compromised GitHub account with admin rights, and a
compromised `gha-workflows` merge that a reviewer approves.

## Limits and gaps

Checked 2026-12-16 against the caller workflows of the 13 application
repositories and `gha-workflows` `d65de35`; the signing, binary-release and
approval rows on 2026-12-17, from the release runs on `8862a21`.

| Rule | Who does not meet it |
|---|---|
| Third-party actions pinned by SHA | `checkout-service`: `promote-region.yml` uses `docker/login-action@v4` |
| Top-level permissions are least-privilege | All 13: `build.yml` grants `packages: write` and `id-token: write` at the top level |
| `check.yml` cancels superseded runs | All 13: no `concurrency:` block |
| SonarQube Cloud gate enforced | All 13 pass `fail-on-quality-gate: false` |
| Signature verified at admission | Platform-wide: no Kyverno verify policy |
| The scanned image is the pushed digest | `build.yml` scans a single-platform amd64 `--load` build, then pushes a second, multi-platform build; the arm64 leg is scanned by digest after the push |
| Every run that tags a digest signs it | `frontend`, `admin-service`: `docker-sign` waits for `trivy-scan`, which is skipped in `reuse` and `promote`, so the `main` and tag runs sign nothing. The digest carries the signature of its `dev` build ([#1687](https://github.com/duynhlab/homelab/issues/1687)) |
| A release publishes nothing when its image step fails | The 11 Go services: `release-binary` needs `check` and `sonar`, not `build`, so a tag whose `build` fails still publishes the binary release ([#1687](https://github.com/duynhlab/homelab/issues/1687)) |
| The dev/main pull request rules block a merge | All 13: `pr-checks / validate-pr` is not a required check (the rulesets require only `check / Test`), and no rule restricts a promotion to a merge commit; `main` allows merge, squash and rebase. Not tracked yet |
| Every pull request into `dev` or `main` has an independent approval | All 13: one maintainer, so pull requests merge through the admin bypass ([#1698](https://github.com/duynhlab/homelab/issues/1698)) |

The shared library meets these rules for every caller as of `d65de35`
(`gha-workflows` #164–#171): shared workflows call each other by SHA, never
`@main`; test, status and pr-checks jobs declare job-level `permissions:`; the
arm64 image is scanned; no workflow publishes `latest`; a tag build leaves
`sha-<short>` on the digest `main` built; and `gitleaks` runs with `--redact`.
Since `8862a21` (#179, #180) it also builds each tree once, promotes the tested
digest on a tag, and enforces the `main` head and back-merge rules. All 13
callers are on `dev` and pin `8862a21` (checked 2026-12-17).

## Relationship to other approaches

- **Trunk-based development** keeps one branch and releases from it, relying on
  feature flags and fast rollback. These repositories release after a full
  cluster audit, so ADR-091 puts a `dev` line in front of `main` instead.
- **A self-built pipeline per repository** gives each team freedom and copies
  every fix thirteen times. Shared workflows trade that freedom for one place
  to fix and review.
- **Supply-chain frameworks** such as SLSA describe levels of build provenance.
  This standard covers the pieces the platform uses — pinned inputs, a hosted
  builder, signed outputs — without claiming a level.

## Examples

A compliant privileged job:

```yaml
docker-sign:
  needs: [build]
  uses: duynhlab/gha-workflows/.github/workflows/docker-sign.yml@8862a21c7de9207ce7a60f38235e018f27c6a421 # main
  with:
    tags: ${{ needs.build.outputs.tags }}
    digest: ${{ needs.build.outputs.digest }}
  permissions:
    contents: read
    packages: write
    id-token: write
```

Untrusted input passed safely:

```yaml
- name: Validate branch name
  env:
    HEAD_REF: ${{ github.head_ref }}
  run: |
    [[ "$HEAD_REF" =~ ^(feat|fix|chore|docs|refactor|ci|hotfix)/ ]]
```

Violations:

| Snippet | Result |
|---|---|
| `uses: actions/checkout@v7` | Violates SHA pinning. |
| `uses: duynhlab/gha-workflows/.github/workflows/check.yml@main` | Violates shared-workflow pinning; a merge in `gha-workflows` changes this repo unreviewed. |
| `run: echo "${{ github.event.pull_request.title }}"` | Violates untrusted input; the title runs as shell. |
| `on: pull_request` with `build` and `packages: write` | Violates privileged-job gating. |
| `image_tag: "2.5"` | Violates pinning; `X.Y` moves with the next patch. |
| `scan-block-severity: ''` to get one image out | Violates image security; use `.trivyignore.yaml` with an expiry. |

## Adoption checklist

For a new application repository:

- [ ] `check.yml` and `build.yml` copied from the [templates](README.md#pages), shared workflows pinned by SHA.
- [ ] `dev` created from `main` and made the default branch; `dependabot.yml` sets `target-branch: dev` for every ecosystem ([Rulesets § Turn on the dev/main model](rulesets.md#turn-on-the-devmain-model-in-a-repository)).
- [ ] Per-job `permissions:`; privileged jobs only on `push`.
- [ ] `.github/CODEOWNERS` present; the repository matches the `gh-patcher` pattern so the [ruleset](rulesets.md) applies.
- [ ] Dependabot for `github-actions`, the language ecosystem and `docker`.
- [ ] SonarQube Cloud project `duynhlab_<repo>` created in the US region, Automatic Analysis off.
- [ ] Dependency graph enabled, so Dependency Review can run.
- [ ] Namespace and InputProvider added in homelab ([Application delivery](../application-delivery.md)).

## References

- [GitHub Actions: security hardening](https://docs.github.com/en/actions/reference/security/secure-use)
- [GitHub Actions: workflow syntax, `permissions`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub: about rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)
- [Sigstore Cosign: keyless signing](https://docs.sigstore.dev/cosign/signing/overview/)
