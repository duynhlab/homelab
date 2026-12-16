# Rulesets

Branch protection for the application repositories is one GitHub repository
ruleset, `gh-standard-branch-ruleset`, that the `duynhlab/gh-patcher` tool
creates or updates in each matching repository every night. Change the rules
in `gh-patcher`, not by hand in one repository: the next run overwrites a
hand edit.

| Quick facts | |
|---|---|
| **Page type** | Reference + how-to |
| **Applied by** | `gh-patcher`, workflow `apply-rulesets.yml`, daily at 02:00 UTC and on `workflow_dispatch` |
| **Repositories matched** | `REPO_PATTERN: ".*-service frontend pkg"`, `REPO_EXCLUDE_PATTERN: "^$"`; archived repositories are always skipped |
| **Required check** | `STATUS_CHECK_CONTEXTS: "check / Test"` (gh-patcher #35), one context for Go and Node repositories |
| **Evidence context** | `gh-patcher` `9d09367` plus PR #35; rulesets read with `gh api repos/duynhlab/<repo>/rulesets`, 2026-12-16 |
| **Known fault** | The nightly run has failed with `401 Bad credentials` since at least 2026-10-25 and still reports success — see [Known faults](#known-faults) |

## What the ruleset enforces

The rules `gh-patcher` applies; every rule except the required check was read
from `user-service` on 2026-12-16:

| Rule | Setting |
|---|---|
| **Targets** | `~DEFAULT_BRANCH`, `refs/heads/main`, `refs/heads/dev` |
| **Block force pushes** | `non_fast_forward` |
| **Block deletion** | `deletion` |
| **Require a pull request** | 1 approval; code-owner review; approval of the last push by someone other than its author; stale approvals dismissed on push; all threads resolved |
| **Allowed merge methods** | merge, squash, rebase |
| **Required status checks** | `check / Test`, branch must be up to date (strict) |
| **Bypass** | Organization admins and repository admins, for pull requests only (`bypass_mode: pull_request`): they can merge a pull request that fails the rules, but cannot push directly |

`refs/heads/dev` is already a target, so creating `dev` under
[ADR-091](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md)
protects it with no ruleset change.

The author of a pull request cannot approve it. With one maintainer, merging
needs the admin bypass (`gh pr merge --admin`).

### What each repository actually has

| Repository | Ruleset | Required checks |
|---|---|---|
| `user-service`, `product-service`, `cart-service`, `order-service`, `review-service`, `shipping-service`, `notification-service`, `pkg`, `frontend` | `gh-standard-branch-ruleset` | `check / Test` |
| `inventory-service`, `payment-service`, `checkout-service`, `analytics-service`, `admin-service` | **None** — `gh-patcher` creates it once its token is replaced ([`duynhlab/gh-patcher#31`](https://github.com/duynhlab/gh-patcher/issues/31)) | None |
| `auth-service` (archived, skipped) | `gh-standard-branch-ruleset` from before it was archived | `go-check / Test` (the retired check name) |

Read from the live rulesets on 2026-12-16. While the token fault in
[Known faults](#known-faults) blocks `gh-patcher`, the existing rulesets were
switched by hand to `check / Test`, each right before that repository's
migration PR merged, and five repositories still have no ruleset at all.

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
run fails with `401 Bad credentials`.

## Known faults

| Fault | Effect | Fix |
|---|---|---|
| `GH_PATCHER_TOKEN` rejected (`401 Bad credentials`) on every run checked from 2026-10-25 to 2026-12-15 | No ruleset has been created or updated since; five repositories have none (table above) | Issue a new token and update the secret; run with `dry_run: false` — [`duynhlab/gh-patcher#31`](https://github.com/duynhlab/gh-patcher/issues/31) |
| A failed run exits 0: `worker.go` logs the start error and shuts down with the default exit code, and per-repository failures under `CONTINUE_ON_ERROR: "true"` also end in 0 | The failed run shows success, so the fault went unnoticed | Exit non-zero on a start error or any failed patch — [`duynhlab/gh-patcher#31`](https://github.com/duynhlab/gh-patcher/issues/31) |

## Planned rules

These are not applied by `gh-patcher` today.

| Rule | Target | Purpose | Record |
|---|---|---|---|
| Restrict creation, update and deletion of `v*` tags | Tags `refs/tags/v*` | A release tag cannot be moved or removed | [CI/CD standard](standard.md#branches-and-releases) |
| Only `dev`, `uat` and `hotfix/*` may open a pull request into `main` | `main` | Releases go through promotion | **Planned — ADR-091**, enforced by `pr-checks.yml`, not a ruleset rule |
| `gitleaks / Gitleaks Scan` required | `main`, `dev` | Secrets block a merge | [CI/CD standard](standard.md#required-checks) |

`main` does not require linear history: ADR-091 promotes `dev` into `main` with
merge commits.

## References

- [GitHub: about rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)
- [GitHub: available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [GitHub REST API: repository rulesets](https://docs.github.com/en/rest/repos/rules)
