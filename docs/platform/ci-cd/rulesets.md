# Rulesets

Branch and tag protection for the application repositories is a set of GitHub
repository rulesets that the `duynhlab/gh-patcher` tool creates or updates in
each matching repository every night. Change the rules in `gh-patcher`, not by
hand in one repository: the next run overwrites a hand edit.

| Quick facts | |
|---|---|
| **Page type** | Reference + how-to |
| **Applied by** | `gh-patcher`, workflow `apply-rulesets.yml`, daily at 02:00 UTC and on `workflow_dispatch`. The scheduled run applies (`DRY_RUN=false`); a manual run defaults to `dry_run: true` |
| **Repositories matched** | `REPO_PATTERN: ".*-service frontend pkg"`, `REPO_EXCLUDE_PATTERN: "^$"`; archived repositories are always skipped |
| **Rulesets** | `gh-standard-branch-ruleset` (every repository), `gh-release-tag-ruleset` (every repository), `gh-main-branch-ruleset` (only a repository that has a `dev` branch) |
| **Required check** | `STATUS_CHECK_CONTEXTS: "check / Test"` (gh-patcher #35), one context for Go and Node repositories |
| **Evidence context** | `gh-patcher` `6774f9d` (#41); applied by run 49986495067 and read back with `gh api repos/duynhlab/<repo>/rulesets`, 2026-12-17 |
| **Known fault** | A failed run still exits 0 — see [Known faults](#known-faults) |

## Which rulesets a repository gets

The shape depends on one fact `gh-patcher` reads per repository: whether a
`dev` branch exists. It is the same signal `pr-checks.yml` uses to apply the
promotion rules of
[ADR-091](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md),
so a repository changes model on the day it creates `dev`.

```mermaid
flowchart TD
    repo["Repository matched by REPO_PATTERN"] --> q{"Has a dev branch?"}
    q -->|"no: trunk"| trunk["gh-standard-branch-ruleset<br/>default branch + main + dev<br/>checks strict"]
    q -->|"yes: dev/main model"| std["gh-standard-branch-ruleset<br/>default branch + dev, main excluded<br/>checks strict"]
    q -->|"yes: dev/main model"| main["gh-main-branch-ruleset<br/>main<br/>checks loose"]
    repo --> tag["gh-release-tag-ruleset<br/>refs/tags/v*<br/>no update, no deletion"]
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
    class trunk,std,main,tag platform;
    class repo,q external;
```

| Repository | `gh-standard-branch-ruleset` targets | Checks on `main` | `gh-main-branch-ruleset` |
|---|---|---|---|
| Without `dev` (trunk) | `~DEFAULT_BRANCH`, `refs/heads/main`, `refs/heads/dev` | Strict | Not created |
| With `dev` (ADR-091) | `~DEFAULT_BRANCH`, `refs/heads/dev`; **excludes** `refs/heads/main` | Loose | `refs/heads/main` |

Since 2026-12-17 the 13 application repositories have `dev` and the dev/main
shape; `pkg` has no `dev` and keeps the trunk shape.

## What the branch rulesets enforce

`gh-standard-branch-ruleset` and `gh-main-branch-ruleset` carry the same rules;
only the strictness of the required check differs.

| Rule | Setting |
|---|---|
| **Block force pushes** | `non_fast_forward` |
| **Block deletion** | `deletion` |
| **Require a pull request** | 1 approval; code-owner review; approval of the last push by someone other than its author; stale approvals dismissed on push; all threads resolved |
| **Allowed merge methods** | merge, squash, rebase (repository settings allow all three in all 14 repositories, read 2026-12-17) |
| **Required status checks** | `check / Test`. **Strict** (the branch must be up to date with its base) in `gh-standard-branch-ruleset`; **loose** in `gh-main-branch-ruleset` |
| **Bypass** | Organization admins and repository admins, for pull requests only (`bypass_mode: pull_request`): they can merge a pull request that fails the rules, but cannot push directly |

The author of a pull request cannot approve it. With one maintainer, merging
needs the admin bypass (`gh pr merge --admin`).

`deletion` on `main` is also what keeps `main` alive in the back-merge: every
repository has "Automatically delete head branches" on, and the back-merge pull
request has `main` as its head. On 2026-12-17 merging such a pull request in
`gha-workflows-e2e`, which has no ruleset, deleted its `main` (restored at
once). `dev` is safe as the default branch, which GitHub never auto-deletes.

### Why `main` is loose in the dev/main model

Decided by the owner on 2026-12-17 (option A on the tracker
[#1691](https://github.com/duynhlab/homelab/issues/1691)).

A strict check requires the head branch to contain the latest commit of the
base. In the dev/main model that breaks the second promotion:

```mermaid
sequenceDiagram
    participant dev
    participant main
    dev->>main: Promotion 1, merge commit M1 (only on main)
    Note over dev,main: dev does not contain M1
    dev->>main: Promotion 2 pull request
    Note over main: strict: "out of date"
    Note over dev: "Update branch" is a direct push to dev,<br/>refused by dev's own ruleset
    main-->>dev: Extra main → dev sync pull request + CI
    dev->>main: Promotion 2 can merge now
```

`M1` carries no content: its tree is the tree of `dev`. Keeping `main` strict
would cost one sync pull request and one CI run after **every** release, to
copy a commit that changes nothing. That sync is the "merge back into develop"
step of classic git-flow, where the CLI does it locally and for free; behind a
ruleset it becomes a reviewed pull request.

What strict guards — the merged result was tested with everything already on
the base — is guarded for `main` by two other checks, both verified on
`gha-workflows-e2e`:

| Guard | What it stops | Evidence |
|---|---|---|
| `pr-checks.yml` back-merge check (gha-workflows #180) | A promotion while `main` holds a non-merge commit that `dev` lacks, i.e. a hotfix not merged back | e2e #22 failed listing `c32f1a3`, passed after back-merge #23 |
| Release by tree ([ADR-092](../../proposals/adr/ADR-092-promote-the-tested-image-on-release/README.md), gha-workflows #179) | A release whose tree differs from the tree built and tested on a branch: no image exists, so the tag fails | e2e run 49965406458 |

So in the dev/main model only a hotfix needs a back-merge, and `pr-checks`
fails every promotion until it lands. `pr-checks / validate-pr` is not a
required check, so that failure is a red check to read, not a merge block (see
[Planned rules](#planned-rules)). `dev` stays strict: that is where feature pull requests merge in
parallel and can break each other.

Rulesets stack, and when two rulesets cover one branch the stricter rule wins.
That is why `main` is **excluded** from `gh-standard-branch-ruleset` instead of
only being added to a loose one. A repository without `dev` keeps `main`
strict, because there `main` is the trunk that feature pull requests merge into.

### Release tags

`gh-release-tag-ruleset` targets `refs/tags/v*` with the rules `update` and
`deletion`: a release tag can be created by anyone who can push, but never
moved or deleted. A release is the image promoted to that tag (ADR-092), so a
moved tag would no longer say what was released. Fix a bad release with the
next patch version.

Organization admins can bypass it (`bypass_mode: always`) to repair a mis-tag.
`pkg` tags each module as `<module>/vX.Y.Z`, which the pattern does not match,
so `pkg` module tags are not protected.

### Turn on the dev/main model in a repository

The order matters: the rulesets follow the branches, not the other way round.

1. Create `dev` from `main` and make it the default branch
   ([Branching and release](branching-and-release.md)).
2. Run **Apply Rulesets** with `dry_run: true`. Expect
   `[DRY-RUN] Update ruleset gh-standard-branch-ruleset` and
   `[DRY-RUN] Create ruleset gh-main-branch-ruleset` for that repository.
3. Run it with `dry_run: false`, or wait for the 02:00 UTC run.
4. Confirm:

   ```bash
   gh api repos/duynhlab/<repo>/rules/branches/main \
     --jq '.[] | select(.type=="required_status_checks") | .parameters.strict_required_status_checks_policy'
   gh api repos/duynhlab/<repo>/rules/branches/dev \
     --jq '.[] | select(.type=="required_status_checks") | .parameters.strict_required_status_checks_policy'
   ```

**Result:** `false` for `main`, `true` for `dev`. Between steps 1 and 3 `main`
is still strict, which only matters if a second promotion happens in that
window.

### What each repository actually has

| Repository | Rulesets | Required checks |
|---|---|---|
| The 13 application repositories: the 12 `*-service` repositories (`admin-service` included) and `frontend` | `gh-standard-branch-ruleset` (dev/main shape: `~DEFAULT_BRANCH`, `refs/heads/dev`, excludes `refs/heads/main`), `gh-main-branch-ruleset`, `gh-release-tag-ruleset` | `check / Test`; strict on `dev`, loose on `main` |
| `pkg` | `gh-standard-branch-ruleset` (trunk shape), `gh-release-tag-ruleset` | `check / Test`, strict |
| `auth-service` (archived, skipped) | `gh-standard-branch-ruleset` from before it was archived | `go-check / Test` (the retired check name) |

Read from the live rulesets on 2026-12-17, after the 13 repositories created
`dev` (`gh api repos/duynhlab/<repo>/rulesets` and
`rules/branches/{dev,main}`).

## How the check name is matched

A required check is matched by `<caller job id> / <job name>`. In `check.yml`,
the caller job `check` calls the shared `check.yml`, whose job is named `Test`
for both `language: go` and `language: node`, so the context is
`check / Test` in every repository. The UI shows
`Check / check / Test (pull_request)`; the ruleset matches only the short
form. Find the exact strings with `gh pr checks <number>`.

`check.yml` and `build.yml` are separate files so the check name never gets a
`(pull_request)` or `(push)` suffix that the ruleset would not match.

## Change the required checks

1. Find the exact context on a recent pull request:

   ```bash
   gh pr checks <number> --repo duynhlab/<repo>
   ```

2. In `gh-patcher`, edit `STATUS_CHECK_CONTEXTS` in
   `.github/workflows/apply-rulesets.yml` (comma-separated).
3. Run the workflow with `dry_run: true` and read the planned changes in its
   log, then run it with `dry_run: false`.
4. Confirm on one repository:

   ```bash
   gh api repos/duynhlab/user-service/rulesets \
     --jq '.[].id' | xargs -I{} gh api repos/duynhlab/user-service/rulesets/{} \
     --jq '[.rules[] | select(.type=="required_status_checks") | .parameters.required_status_checks[].context]'
   ```

**Result:** the array lists the new contexts.

A required check must run on every pull request; a check that a path filter
skips leaves the pull request waiting forever.

## Token

`gh-patcher` runs with the `GH_PATCHER_TOKEN` repository secret: a fine-grained
personal access token for the `duynhlab` organization, with access to all
repositories and the permissions **Administration: read and write**,
**Contents: read and write**, **Metadata: read**. When the token expires, the
run fails with `401 Bad credentials`. The token was replaced on 2026-12-16.

## Known faults

| Fault | Effect | Fix |
|---|---|---|
| A failed run exits 0: `worker.go` logs the start error and shuts down with the default exit code, and per-repository failures under `CONTINUE_ON_ERROR: "true"` also end in 0 | A failed run shows success; an expired token went unnoticed from 2026-10-25 until it was replaced on 2026-12-16 | Exit non-zero on a start error or any failed patch — [`duynhlab/gh-patcher#31`](https://github.com/duynhlab/gh-patcher/issues/31) |
| `PATCH_STANDARD_RULESET_DISABLED` is parsed but never read | Only `PATCH_RULESET_DISABLED` turns the branch rulesets off | Not tracked yet |

## Planned rules

These are not applied by `gh-patcher` today.

| Rule | Target | Purpose | Record |
|---|---|---|---|
| `gitleaks / Gitleaks Scan` required | `main`, `dev` | Secrets block a merge | [CI/CD standard](standard.md#required-checks) |
| `pr-checks / validate-pr` required | `main`, `dev` | A wrong head branch or an unmerged hotfix blocks the merge, not only turns the check red | [CI/CD standard](standard.md#limits-and-gaps) |

Two rules that used to be listed here are now in place:

- Release tags cannot be moved or deleted: `gh-release-tag-ruleset`, above.
- Only `dev`, `uat` and `hotfix/*` may open a pull request into `main`: this is
  checked by `pr-checks.yml` (gha-workflows #180), not by a ruleset rule, and
  only in a repository that has `dev`. The check is not required yet.

`main` does not require linear history: ADR-091 promotes `dev` into `main` with
merge commits.

## References

- [GitHub: about rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)
- [GitHub: available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [GitHub REST API: repository rulesets](https://docs.github.com/en/rest/repos/rules)
- [GitHub: about protected branches — strict and loose status checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches#require-status-checks-before-merging)
