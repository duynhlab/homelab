---
type: how-to
summary: "Application changes move through branches, merges and release steps before reaching the cluster."
applies_to: "The 13 application repositories. Library and infrastructure repos (`pkg`, `helm-charts`, `gha-workflows`, `images`, `homelab`) stay trunk-based on `main`"
branches: "`dev` (default branch, integration, runs on Kind) and `main` (releases); `uat` optional and off. All 13 repositories, checked 2026-12-17"
release: "Promotion PR `dev` → `main` (merge commit), then an annotated tag `vX.Y.Z` on `main`. The tag adds `X.Y.Z` and `X.Y` to the digest `dev` built and the gates tested; nothing is rebuilt"
who_decides_what_runs: "A pin pull request in `homelab` (`kubernetes/apps/services/<name>.yaml`, `image_tag`). Kind pins `sha-<short>` from `dev`"
first_release_on_this_model: "2026-12-17, all 13 repositories: promotions merged, `main` pushes reused the image, tag digests equal the tested digests ([#1693](https://github.com/duynhlab/homelab/issues/1693))"
not_this_page: "What the CI jobs do ([Pipeline](pipeline.md)); branch protection ([Rulesets](rulesets.md)); homelab's own branches and commits (the duynhlab plugin's `git-pr` skill)"
---

# Branching and release

How a change in an application repository moves from a branch to a running
release: where to branch, how to merge, how to run it on Kind, how to promote
and tag a version, how to ship a hotfix and how to roll back. The model is
[ADR-091](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md)
(branches) and
[ADR-092](../../proposals/adr/ADR-092-promote-the-tested-image-on-release/README.md)
(a release tags the tested image).

## The model

Feature work lands on `dev`. Kind runs the images `dev` builds, and the gates
test them there. A release promotes the tested `dev` into `main` and tags it;
the tag names the image that was tested. Tags go to the mini-PC homelab
([RFC-0011](../../proposals/rfc/RFC-0011/), provisional, nothing deployed).

```mermaid
flowchart LR
    feat["feat/* fix/* …"] -->|"squash PR"| dev["dev<br/>default branch"]
    dev -->|"build<br/>sha-&lt;short&gt; + tree-&lt;hash&gt;"| img[("GHCR image<br/>one digest per tree")]
    img -->|"pin PR in homelab"| kind["Kind<br/>dev environment"]
    dev -->|"promotion PR<br/>merge commit"| main["main"]
    main -->|"tag vX.Y.Z<br/>adds X.Y.Z to the same digest"| img
    img -.->|"pin X.Y.Z, planned"| mini["mini-PC homelab<br/>RFC-0011, not deployed"]
    hotfix["hotfix/*"] -->|"merge-commit PR"| main
    main -.->|"back-merge PR after a hotfix"| dev

    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
    class feat,dev,main,hotfix service;
    class img data;
    class kind platform;
    class mini planned;
```

### Branches

| Branch | Created from | Merges into | Merge method | Ruleset |
|---|---|---|---|---|
| `dev` | `main`, once per repository | `main` by promotion PR | Merge commit | `gh-standard-branch-ruleset`, checks strict |
| `main` | — | — | — | `gh-main-branch-ruleset`, checks loose |
| `uat` | `dev` | `main` | Merge commit | Optional; off until an environment can run it |
| `feat/*`, `fix/*`, `chore/*`, `docs/*`, `refactor/*`, `ci/*`, `test/*`, `perf/*` | `dev` | `dev` | Squash | None; deleted on merge |
| `hotfix/*` | `main` | `main`, then back-merged into `dev` | Merge commit into `main` and into `dev` | None; deleted on merge |

`dev` is the default branch, so a new clone, a new pull request and Dependabot
all start from `dev`. Every repository's `dependabot.yml` sets
`target-branch: dev`.

The `pr-checks / validate-pr` job checks the model in a repository that has
`dev` (gha-workflows #180). It is a **required check** there, together with
`check / Test` and `gitleaks / Gitleaks Scan`, and `gh-main-branch-ruleset`
allows only merge commits into `main` ([Rulesets](rulesets.md)):

| Pull request | Result |
|---|---|
| Any allowed prefix → `dev` | Passes (`pr-checks.yml` also accepts `feature/`, `bugfix/`, `release/`, `build/`, `dependabot/`, `renovate/`) |
| `dev` or `uat` → `main` (promotion) | Passes, unless `main` holds a non-merge commit that `dev` lacks: a hotfix not merged back. The job lists those commits and fails |
| `hotfix/*` → `main` | Passes |
| `main` → `dev` (back-merge) | Passes |
| Anything else → `main` | Fails: `main takes only dev, uat or hotfix/*` |

**Why a merge commit for promotion.** A squash merge from `dev` into `main`
creates a commit `dev` does not contain, and the next promotion replays changes
`main` already has. A merge commit keeps one history. It also keeps the tree:
the merge commit's tree equals the `dev` tree, so `build.yml` on `main` finds
the image `dev` built and does not rebuild it
([Pipeline § Build once per tree](pipeline.md#build-once-per-source-tree)).
A hotfix also lands with a merge commit, since `main` allows no other method;
its own commits still have one parent each, so the back-merge check finds them.

## Start a change

1. Branch from `dev`:

   ```bash
   git fetch origin
   git switch -c feat/<short-description> origin/dev
   ```

2. Commit with Conventional Commits (`feat(scope): …`, `fix(scope): …`).
3. Before you push, run the [pre-push checklist](testing-and-quality.md#pre-push-checklist).
4. Open a pull request into `dev`. `check.yml` runs; the ruleset requires
   `check / Test`, one approval from a code owner, resolved threads, and a
   branch that is up to date with `dev` (strict). When `dev` moved, press
   **Update branch** and let the checks run again.
5. Squash-merge, then delete the branch.

**Result:** `build.yml` on the `dev` push builds the image once, then publishes
`ghcr.io/duynhlab/<repo>/<repo>:sha-<short>` and `tree-<hash>` and signs the
digest.

Step 4's approval comes from a `platform-team` member other than the author,
the code owner of every application repository. Until that path is exercised
the admin bypass (`gh pr merge --admin`) stands in for it
([#1698](https://github.com/duynhlab/homelab/issues/1698)).

## Run a change on Kind

Kind is the dev environment and runs `dev` images.

1. Merge into `dev`. Note the `sha-<short>` tag from the `build` job summary.
2. In `homelab`, open a pin pull request that sets `image_tag: "sha-<short>"` in
   `kubernetes/apps/services/<name>.yaml`. Move the coupled pins with it
   (checkout → `checkout-worker.yaml`, order → `order-worker.yaml`, payment →
   `mockpay.yaml`); [Application delivery](../application-delivery.md#run-dev-images-on-kind)
   lists them.
3. Run the [Kind E2E audit](../kind-e2e-audit.md) on the pinned set.

**Result:** the cluster runs the candidate commits, and the audit evidence names
them. On 2026-12-17 Kind ran all 13 `dev` images this way (homelab #1699).

## Cut a release

1. With the candidates running on Kind, run both release gates on the `dev`
   commits you will promote: the
   [local-stack E2E audit](../../../local-stack/docs/e2e-audit.md) and the
   [Kind E2E audit](../kind-e2e-audit.md). Both must be `ELIGIBLE`
   ([AGENTS.md § Build, test, deploy](../../../AGENTS.md#build-test-deploy)).
2. Open a pull request from `dev` into `main`. Name the `dev` SHA and its
   `sha-<short>` image, and link the gate evidence in the body.
3. Merge it with a **merge commit**, and only if its head is still the commit
   the gates tested:

   ```bash
   gh pr merge <number> --repo duynhlab/<repo> --merge --admin \
     --match-head-commit <tested dev SHA>
   ```

   Drop `--admin` once a `platform-team` member other than the author has
   approved; the author cannot approve their own pull request
   ([#1698](https://github.com/duynhlab/homelab/issues/1698)).

   `main` does not require the pull request to be up to date with `main`: each
   promotion leaves a merge commit that `dev` lacks, and a strict check would
   demand a sync after every release. `pr-checks` fails the promotion instead
   when a hotfix is not merged back — see
   [Rulesets](rulesets.md#why-main-is-loose-in-the-devmain-model).
4. Wait for `build.yml` on the `main` push. Its summary reads `mode=reuse`: it
   added `sha-<short>` of the merge commit to the tested digest and built
   nothing. `mode=build` here means the tree differs from `dev`; stop and find
   out why before you tag.
5. Pick the version by [semantic versioning](#versions-and-tags), create an
   annotated tag on the merge commit whose message carries the gate evidence,
   and push it:

   ```bash
   git switch main && git pull --ff-only
   git tag -a v2.6.0 -m "user-service v2.6.0: <summary>" \
     -m "Gate: <audit names> on <dev SHA>, <date>."
   git push origin v2.6.0
   ```

6. Wait for `build.yml` on the tag. Its summary reads `mode=promote`: Trivy
   rescans the tested digest for amd64 and arm64, then `X.Y.Z` and `X.Y` are
   added to that digest and signed. A Go service also gets its binary on a
   GitHub Release.
7. Confirm the release is the tested image:

   ```bash
   docker buildx imagetools inspect ghcr.io/duynhlab/<repo>/<repo>:2.6.0 \
     --format '{{json .Manifest}}' | jq -r .digest
   docker buildx imagetools inspect ghcr.io/duynhlab/<repo>/<repo>:sha-<tested short> \
     --format '{{json .Manifest}}' | jq -r .digest
   ```

**Result:** both commands print one digest. The tag, the image and the audit
evidence name the same content. Kind keeps its `sha-<short>` pin, which is that
digest; the mini-PC homelab will pin `X.Y.Z` (reference — RFC-0011, not
deployed).

A tag whose tree has no image polls GHCR for up to 15 minutes, which covers a
hotfix build still running, then fails
with `No image for tree …`: a release never ships an image that was not built
and tested from the same content. The rescan fails the tag when a fixable
`CRITICAL` CVE was published since the build; fix it with a new commit on `dev`
and the next patch version. A tag is never moved.

## Ship a hotfix

Use a hotfix when a release is broken and the next promotion is too far away.

1. Branch from `main`: `git switch -c hotfix/<short-description> origin/main`.
2. Fix it with a test, open a pull request into `main`, and merge it with a
   merge commit (the only method `main` allows).
   The `main` push runs `mode=build`, because the hotfix tree is new.
3. Pin its `sha-<short>` on Kind and run the release gates on that commit, as in
   [Cut a release](#cut-a-release).
4. Tag the next patch version (`v2.6.1`) on that commit. The tag promotes the
   image the `main` push built.
5. Open a pull request from `main` into `dev` and merge it with a merge commit.
   Until you do, `pr-checks` fails every promotion and lists the hotfix commit.
   `dev` is strict, so once `dev` has moved the pull request is out of date,
   and **Update branch** would push to `main`, which the ruleset refuses; merge
   it with `--admin`.

`main` survives the back-merge although it is the pull request's head and
every repository deletes head branches on merge: the `deletion` rule on `main`
blocks it ([Rulesets](rulesets.md#what-the-branch-rulesets-enforce)).

## Roll back

- **Image:** pin the previous `X.Y.Z` or `sha-<short>` in `homelab` and merge.
  Every pushed image stays in GHCR, so the old tag still resolves.
- **Code:** revert the commit on `dev` and promote, or revert it on `main` as a
  hotfix when the next promotion is too far away. Cut a new patch release.
  Never force-push `dev` or `main`.
- **Database:** migrations are forward-only (`*.up.sql` only). Write a new
  migration that reverses the change, and release it.

## Versions and tags

| Bump | When | Example |
|---|---|---|
| MAJOR | A breaking change to an API or event contract | `v2.6.0` → `v3.0.0` |
| MINOR | A backward-compatible feature | `v2.6.0` → `v2.7.0` |
| PATCH | A fix | `v2.6.0` → `v2.6.1` |

- Tags are annotated, `vX.Y.Z`, on a commit of `main`.
- A pushed tag is never moved or deleted; fix a bad release with the next patch.
  `gh-release-tag-ruleset` enforces this on `v*` tags in every application
  repository — see [Rulesets](rulesets.md#release-tags).
- Image tags drop the `v`: tag `v2.6.0` publishes `2.6.0`.

## Turn on `uat`

`uat` stays off until an environment can run it. When one exists:

1. Create `uat` from `dev` and add it to the ruleset targets.
2. Add `uat` to the `pull_request` and `push` branch lists in both workflow
   files.
3. Promote `dev` → `uat` → `main`, each by merge commit, and pin `uat` images in
   that environment. Each promotion keeps the tree, so `uat` and `main` reuse
   the `dev` image.

## References

- [ADR-091: Promote service changes from dev to main](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md)
- [ADR-092: Promote the tested image on release instead of rebuilding](../../proposals/adr/ADR-092-promote-the-tested-image-on-release/README.md)
- [RFC-0011: Homelab migration — Kind to mini PCs](../../proposals/rfc/RFC-0011/)
- [Application delivery § Run dev images on Kind](../application-delivery.md#run-dev-images-on-kind)
- [Semantic Versioning 2.0.0](https://semver.org/)
- [Conventional Commits](https://www.conventionalcommits.org/)
