# Pipeline

What runs when you open a pull request, merge it, or push a release tag in an
application repository, and what each shared workflow does. Read this when a
check fails and you need to know which job owns it, or before you change a
caller workflow.

| Quick facts | |
|---|---|
| **Page type** | Explanation |
| **Workflow files** | `check.yml` (`pull_request`), `build.yml` (`push`) |
| **Shared library** | `duynhlab/gha-workflows`, called at SHA `33b9ec6` by all 13 repos on 2026-12-16 |
| **Registry** | GHCR, `ghcr.io/duynhlab/<repo>/<repo>` |
| **Evidence context** | `user-service`, `frontend` and `admin-service` workflows on `origin/main`, 2026-12-16 |
| **Not this page** | The rules ([CI/CD standard](standard.md)); moving a change to a release ([Branching and release](branching-and-release.md)) |

## Mental model

The pipeline answers two questions in two files. `check.yml` asks **is this
change good?** and produces only check results. `build.yml` asks **what exactly
are we shipping?** and produces a signed image whose tag names the commit or the
release.

Nothing in either file deploys. An environment runs an image only after a
pull request in `homelab` pins its tag and Flux reconciles it.

```mermaid
flowchart LR
    pr["Pull request"] --> check["check.yml<br/>test · lint · scan · analyse"]
    merge["Merge to main"] --> build["build.yml<br/>build · scan · push · sign"]
    tag["Tag vX.Y.Z"] --> build
    build --> ghcr[("GHCR<br/>sha-&lt;short&gt; · X.Y.Z")]
    ghcr -.->|"pin PR in homelab"| kind["Kind"]

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    class pr,merge,tag edge;
    class check,build worker;
    class ghcr data;
    class kind platform;
```

The diagram shows today's triggers. Under
[ADR-091](../../proposals/adr/ADR-091-dev-and-main-branch-promotion/README.md)
(Proposed, not adopted), pushes to `dev` also run `build.yml`, and Kind pins the
`sha-<short>` images they publish.

## On a pull request: `check.yml`

| Job | Shared workflow | What it proves | Blocks the merge |
|---|---|---|---|
| `pr-checks` | `pr-checks.yml` | The branch name starts with an allowed prefix (`feat/`, `fix/`, `chore/`, `docs/`, `refactor/`, `ci/`, `hotfix/`, …); posts the PR to Slack | No |
| `go-check` | `go-check.yml` | Unit tests with `-race` (`Test`), `golangci-lint` plus the fleet lint policy (`Lint`), integration tests (`Integration Test`) | `go-check / Test` only |
| `gitleaks` | `gitleaks.yml` | No secret in the commits; findings go to the Security tab as SARIF | No |
| `sonar` | `sonarqube.yml` | SonarCloud analysis with unit and integration coverage; waits for `go-check` and `gitleaks` | No (gate not enforced) |
| `notify` | `status.yml` | Posts the run's result to Slack and a Google Sheet | No |

The React SPAs run an inline `lint` job (`npm ci`, `npm run lint`,
`npm run build`) in place of `go-check` and have no `sonar` job.

`go-check` uploads `coverage.out` as an artifact, and `sonar` downloads it, so
tests run once per pipeline and the analysis reuses their coverage.

## On a merge to `main`: `build.yml`

```mermaid
flowchart LR
    gocheck["go-check"] --> sonar["sonar"]
    gitleaks["gitleaks"] --> sonar
    sonar --> build["docker-build<br/>--load · Trivy · push"]
    gocheck --> build
    build -->|"digest"| sign["docker-sign<br/>Cosign keyless"]
    build -->|"scan passed"| report["trivy-report<br/>SARIF"]
    sign --> notify["notify"]
    report --> notify
```

1. **`go-check`, `gitleaks`, `sonar`** run again on the merged commit, because
   the merge result is not the commit the pull request tested.
2. **`docker-build`** builds a single-platform image into the runner's Docker
   (`--load`), not the registry. Trivy scans that local image. If a fixable
   `CRITICAL` finding exists, the job fails and nothing is pushed. Otherwise it
   runs a second, multi-platform build, pushes it, and outputs `tags`, `digest`
   and `scan-status`. The pushed digest is therefore a rebuild, not the scanned
   image ([standard § Limits and gaps](standard.md#limits-and-gaps)).
3. **`docker-sign`** signs the pushed digest with Cosign keyless signing. The
   signing certificate names the workflow and commit that built the image.
4. **`trivy-report`** rescans the pushed digest for `CRITICAL`, `HIGH` and
   `MEDIUM`, without failing, and uploads SARIF to the Security tab.
5. **`notify`** runs even when an earlier job failed.

A push to `main` publishes `sha-<short>` from the Go builder. The Node builder
also publishes `main` and `latest`, and `frontend` and `admin-service` add
`main-<run>-<sha>`.

## On a release tag `vX.Y.Z`

The same `build.yml` runs from the tag, so a release image is built, scanned and
signed fresh from the tagged commit rather than copied from an earlier build.

| Output | Value |
|---|---|
| Image tags | `X.Y.Z`, `X.Y` (no leading `v`), `sha-<short>` moved to this rebuild, and `latest` (Go builder — a gap) |
| Binary (Go services) | `release-binary` runs `goreleaser.yml`: `<repo>-<version>-linux-amd64.tar.gz`, `checksums.txt`, and a Cosign keyless signature over the checksums, attached to a GitHub Release |

`X.Y` moves to the newest patch. Pin `X.Y.Z`.

## Shared workflows

| Workflow | Called by application repos | Purpose |
|---|---|---|
| `pr-checks.yml` | Yes | Branch-name check, Slack PR events |
| `go-check.yml` | Go services | Unit tests, lint, fleet lint policy, integration tests, coverage artifact |
| `gitleaks.yml` | Yes | Secret scan, SARIF upload |
| `sonarqube.yml` | Go services | SonarCloud scan; merges integration coverage; optional gate |
| `docker-build-go.yml`, `docker-build-node.yml` | Go services / SPAs | Build, pre-push Trivy gate, push with provenance, optional SBOM |
| `trivy-scan.yml` | Yes | Post-push report, SARIF and Google Sheet |
| `docker-sign.yml` | Yes | Cosign keyless signing of the pushed digest |
| `goreleaser.yml` | Go services, tags only | Binary release |
| `status.yml` | Yes | Final Slack and Google Sheet status |
| `go-security.yml` (CodeQL, dependency review, govulncheck) | No — `pkg` calls `codeql.yml` | Available, not wired into services |
| `tf-lint.yml`, `actionlint.yml` | No | Terraform lint; lint of `gha-workflows` itself |

Every builder returns the same outputs (`tags`, `digest`, `scan-status`), so
`docker-sign` and `trivy-scan` work the same after a Go or a Node build.

## Check names

A required check is matched by the name `<caller job id> / <job name>`, for
example `go-check / Test`. The GitHub UI shows a longer form,
`Check / go-check / Test (pull_request)`, but rulesets match the short one. Read
the exact names with:

```bash
gh pr checks <number> --repo duynhlab/<repo>
```

Renaming a caller job id renames the check and breaks the ruleset until
[Rulesets](rulesets.md#change-the-required-checks) is updated.

## SBOM

`docker-build-*` attaches a BuildKit provenance attestation to every pushed
image, and an SPDX SBOM when the caller passes `sbom: true`. `frontend` and
`admin-service` pass it; the Go services do not. Read the SBOM with:

```bash
docker buildx imagetools inspect ghcr.io/duynhlab/frontend/frontend:<tag> \
  --format '{{ json .SBOM }}'
```

## Run a workflow locally

`act` runs a workflow file in containers and catches YAML and wiring mistakes.
It has no OIDC token, no real `GITHUB_TOKEN` scopes and no artifact passing
between jobs, so signing, pushing and SonarCloud steps fail or are skipped.

```bash
act pull_request -W .github/workflows/check.yml
```

## References

- [GitHub Actions: reusing workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)
- [Trivy: image scanning](https://trivy.dev/latest/docs/target/container_image/)
- [Sigstore Cosign: signing containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/)
- [GoReleaser](https://goreleaser.com/)
