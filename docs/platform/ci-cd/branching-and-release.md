# Branching and release

How a change in an application repository moves from a branch to a running
release: where to branch, how to merge, how to cut a version, how to ship a
hotfix and how to roll back. Each task shows today's flow first, then the flow
[ADR-091](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md)
proposes.

| Quick facts | |
|---|---|
| **Page type** | How-to |
| **Applies to** | The 13 application repositories. Library and infrastructure repos (`pkg`, `helm-charts`, `gha-workflows`, `images`, `homelab`) stay trunk-based on `main` |
| **Today** | One long-lived branch, `main`. No repository has `dev` (checked 2026-12-16) |
| **Planned** | `dev` (default, runs on Kind) + `main` (releases), optional `uat` — ADR-091, Accepted, not adopted ([#1686](https://github.com/duynhlab/homelab/issues/1686)) |
| **Release** | Annotated tag `vX.Y.Z` on `main` → image `X.Y.Z`, rebuilt today; **planned** — [ADR-092](../../proposals/adr/ADR-092-promote-the-tested-image-on-release/README.md): the tag adds `X.Y.Z` to the tested digest |
| **Who decides what runs** | A pin pull request in `homelab` (`kubernetes/apps/services/<name>.yaml`, `image_tag`) |
| **Not this page** | What the CI jobs do ([Pipeline](pipeline.md)); homelab's own branches and commits ([git-pr skill](../../../.agents/skills/git-pr/SKILL.md)) |

## The model

Today every change goes straight to the release branch:

```mermaid
flowchart LR
    feat["feat/* fix/* …"] -->|"squash PR"| main["main"]
    main -->|"tag vX.Y.Z"| img["image X.Y.Z"]
    img -.->|"pin PR in homelab"| kind["Kind"]

    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    class feat,main service;
    class img data;
    class kind platform;
```

ADR-091 puts an integration branch in front of it. Kind becomes the dev
environment and runs `dev` images; tags go to the mini-PC homelab
([RFC-0011](../../proposals/rfc/RFC-0011/), provisional, nothing deployed):

```mermaid
flowchart LR
    feat["feat/* fix/* …"] -->|"squash PR"| dev["dev<br/>planned — ADR-091"]
    dev -->|"sha-&lt;short&gt;"| kind["Kind<br/>dev environment"]
    dev -->|"promotion PR<br/>merge commit"| main["main"]
    main -->|"tag vX.Y.Z"| mini["mini-PC homelab<br/>RFC-0011, not deployed"]
    hotfix["hotfix/*"] -->|"PR"| main
    main -.->|"back-merge PR"| dev

    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
    class feat,main,hotfix service;
    class kind platform;
    class dev,mini planned;
```

### Branches

| Branch | Created from | Merges into | Merge method | Status |
|---|---|---|---|---|
| `main` | — | — | — | Deployed |
| `dev` | `main`, once | `main` by promotion PR | Merge commit | **Planned — ADR-091** |
| `uat` | `dev` | `main` | Merge commit | Optional; off until an environment can run it |
| `feat/*`, `fix/*`, `chore/*`, `docs/*`, `refactor/*`, `ci/*`, `test/*`, `perf/*` | `main` today; `dev` under ADR-091 | Same branch it came from | Squash | Deployed |
| `hotfix/*` | `main` | `main`, then back-merged into `dev` | Squash into `main`, merge commit into `dev` | Back-merge planned |

The `pr-checks / validate-pr` job fails when the head branch has no allowed
prefix (`pr-checks.yml` also accepts `feature/`, `bugfix/`, `release/`,
`build/`, `dependabot/` and `renovate/`). It accepts `main` and `dev` as the
base, and a pull request from `dev` into `main` passes as a promotion.

**Why a merge commit for promotion.** A squash merge from `dev` into `main`
creates a new commit that `dev` does not contain. The next promotion then
replays changes `main` already has and conflicts. A merge commit keeps `dev` and
`main` on one history, so each promotion carries only what is new.

## Start a change

1. Branch from the integration branch: `main` today, `dev` once ADR-091 lands.

   ```bash
   git fetch origin
   git switch -c feat/<short-description> origin/main
   ```

2. Commit with Conventional Commits (`feat(scope): …`, `fix(scope): …`).
3. Before you push, run the [pre-push checklist](testing-and-quality.md#pre-push-checklist).
4. Open a pull request into the branch you came from. `check.yml` runs; the
   ruleset requires `check / Test`, one approval from a code owner, and
   resolved threads.
5. Squash-merge, then delete the branch.

**Result:** `build.yml` publishes `ghcr.io/duynhlab/<repo>/<repo>:sha-<short>`
and signs it.

## Run a change on Kind

**Today**, Kind runs releases only. A change reaches Kind after you
[cut a release](#cut-a-release) and pin `X.Y.Z`.

**Planned — ADR-091.** Kind runs `dev`:

1. Merge into `dev`. Note the `sha-<short>` tag from the `build` job
   summary.
2. In `homelab`, open a pin pull request that sets `image_tag: "sha-<short>"` in
   `kubernetes/apps/services/<name>.yaml`.
3. Run the [Kind E2E audit](../kind-e2e-audit.md) on the pinned set.

**Result:** the cluster runs the candidate commits, and the audit evidence names
them.

## Cut a release

**Today:**

1. Make sure `main` holds the commits you want to release and the release
   audit in [AGENTS.md § Build, test, deploy](../../../AGENTS.md#build-test-deploy)
   passed on those exact SHAs.
2. Pick the version by [semantic versioning](#versions-and-tags).
3. Create an annotated tag whose message carries the gate evidence, and push it:

   ```bash
   git switch main && git pull --ff-only
   git tag -a v2.6.0 -m "user-service v2.6.0: <summary>" \
     -m "Gate: <audit name> on <SHAs>, <date>."
   git push origin v2.6.0
   ```

4. Wait for `build.yml` on the tag to pass. It rebuilds the tagged commit,
   publishes `2.6.0` and `2.6` (not `latest`, and without moving `sha-<short>`),
   and attaches the binary release.
5. In `homelab`, pin `image_tag: "2.6.0"` (no `v`) and merge the pin pull
   request.

**Planned — ADR-091.** Steps 1–2 become a promotion:

1. With the candidate running on Kind and the Kind E2E audit `ELIGIBLE`, open a
   pull request from `dev` into `main`. Paste the evidence table into its body.
2. Merge it with a **merge commit**. `main` does not require the pull request to
   be up to date with `main`: each promotion leaves a merge commit that `dev`
   lacks, and a strict check would demand a `main → dev` sync after every
   release. `pr-checks` blocks the promotion instead when a hotfix is not
   merged back — see
   [Rulesets](rulesets.md#why-main-is-loose-in-the-devmain-model).
3. Tag the merge commit on `main` as above.
4. Pin `X.Y.Z` in the mini-PC homelab's overlay (reference — RFC-0011, not
   deployed). Kind keeps running `dev`.

**Result:** the tag, the image and the audit evidence name the same commits.

## Ship a hotfix

Use a hotfix when a release is broken and the next promotion is too far away.

1. Branch from `main`: `git switch -c hotfix/<short-description> origin/main`.
2. Fix it with a test, open a pull request into `main`, and squash-merge.
3. Tag the next patch version (`v2.6.1`) and pin it.
4. **Planned — ADR-091:** open a pull request from `main` into `dev` and merge
   it with a merge commit. Skip this and the next promotion overwrites the fix.

## Roll back

- **Image:** pin the previous `X.Y.Z` in `homelab` and merge. Every release image
  stays in GHCR, so the old tag still resolves.
- **Code:** `git revert` the commit on the release branch and cut a new patch
  release. Never force-push `main`.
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
   that environment.

## References

- [ADR-091: Promote service changes from dev to main](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md)
- [RFC-0011: Homelab migration — Kind to mini PCs](../../proposals/rfc/RFC-0011/)
- [Application delivery § Pinned tags](../application-delivery.md#pinned-tags-current-default)
- [Semantic Versioning 2.0.0](https://semver.org/)
- [Conventional Commits](https://www.conventionalcommits.org/)
