# CI/CD

How code in the application repositories is checked, built, signed, released
and pinned into the cluster. Every application repository calls the shared
reusable workflows in `duynhlab/gha-workflows`; this repository (`homelab`)
decides which image each environment runs.

| Quick facts | |
|---|---|
| **Repositories covered** | 13 application repos: 11 Go services, and two React SPAs (`frontend`, `admin-service`). Libraries and infrastructure repos are trunk-based and out of scope |
| **Workflow files per repo** | `check.yml` (pull requests) and `build.yml` (pushes and `v*` tags) |
| **Shared library** | `duynhlab/gha-workflows`, pinned by commit SHA and bumped by Dependabot. One `check.yml` (`language: go` or `node`), `security.yml` and `build.yml` serve every repository |
| **Branches today** | `main` only — feature branches squash-merge into `main` |
| **Branches planned** | `dev` + `main`, optional `uat` — [ADR-091](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md) (Accepted, not adopted); a release tags the tested image — [ADR-092](../../proposals/adr/ADR-092-promote-the-tested-image-on-release/README.md) (Accepted, not adopted) |
| **Environments** | Kind runs the `homelab` pins; the mini-PC homelab that will run tags is [RFC-0011](../../proposals/rfc/RFC-0011/) (provisional, not deployed) |
| **Release artifact** | Image `ghcr.io/duynhlab/<repo>/<repo>:X.Y.Z`, Cosign-signed; Go services also publish a GoReleaser binary on GitHub Releases |

## Pages

| Page | Read it when you need to |
|---|---|
| [CI/CD standard](standard.md) | Know what a repository MUST do: pinning, permissions, image security, required checks, adoption checklist |
| [Pipeline](pipeline.md) | Understand what runs on a pull request, a push and a tag, and what each shared workflow does |
| [Branching and release](branching-and-release.md) | Start a change, promote it, cut a release, ship a hotfix or roll back |
| [Testing and quality gates](testing-and-quality.md) | Write tests that pass CI, run integration tests, and meet the SonarQube Cloud gate |
| [Rulesets](rulesets.md) | Change branch protection or the required checks across the org |

Reference workflows for a new repository:
[`templates/check.yml`](templates/check.yml) and
[`templates/build.yml`](templates/build.yml).

## Related

- [Application delivery](../application-delivery.md) — how a pinned image tag
  becomes a HelmRelease.
- [Kind E2E audit](../kind-e2e-audit.md) — the cluster gate a release must pass.
- [Kyverno](../kyverno.md) — the admission rules every pinned image must meet.
