---
type: how-to
summary: "Go service changes must pass CI tests, linting and quality checks before merge."
applies_to: "The 11 Go services. The React SPAs call the same `check.yml` with `language: node`: `npm run build` in `Test`, `npm run lint` in `Lint`, no unit tests or coverage yet"
unit_tests: "`go test -race -coverprofile=coverage.out ./...` — stdlib `testing`, table-driven, hand-written mocks"
integration_tests: "`//go:build integration`, testcontainers PostgreSQL, `./internal/core/repository/...`"
lint: "`golangci-lint` (the `check.yml` default is v2.14.0; a repo that pins it in `tools/go.mod` uses that) plus the fleet lint policy"
coverage_gate: "SonarQube Cloud, ≥ 80% on new code — measured, not enforced"
not_this_page: "The pipeline jobs ([Pipeline](pipeline.md)); the release gate ([Branching and release](branching-and-release.md))"
---

# Testing and quality gates

How the Go services are tested, linted and measured in CI, and what a change
must pass before it merges. Use it to write tests that match the existing
repositories and to reproduce a CI failure on your machine.

## Pre-push checklist

Run these in the service repository before you push. CI runs the same commands.

```bash
GOTOOLCHAIN=auto go build ./...
golangci-lint run --timeout=5m --config=.golangci.yml ./...
go test -race ./...
go test -tags=integration ./internal/core/repository/...   # needs a Docker daemon
```

All four must pass. Then compute new-code coverage for the lines you changed; a
change below 80% turns the SonarQube Cloud gate red on `main`.

## What to test where

Tests follow the service's three layers; each layer boundary is the seam where
you replace the layer below with a mock.

| Layer | Package | Test type | Replaced by a mock |
|---|---|---|---|
| Web | `internal/web/v1` | Unit — `httptest` + Gin test mode | The Logic service interface |
| gRPC | `internal/grpc/v1` | Unit — call the handler directly | The Logic service interface |
| Logic | `internal/logic/v1` | Unit — pure | The repository interface |
| Middleware, config | `middleware`, `config` | Unit — table-driven | — |
| Repository | `internal/core/repository` | **Integration** — real PostgreSQL | Nothing |

Conventions:

- Use the standard library `testing` package. No testify, no gomock.
- Write mocks by hand: a struct that implements the interface with fields for
  the result and the error.
- Use table-driven subtests.
- testcontainers is the only test-only dependency, and only behind the
  `integration` build tag.

## Integration tests

The repository layer runs against a real PostgreSQL started by testcontainers,
with the repository's own migrations applied.

1. Put the test next to the code it tests, with the build tag on the first
   line:

   ```go
   //go:build integration
   ```

2. Start PostgreSQL, apply `db/migrations/sql/*.up.sql`, and test each repository
   method, including not-found and idempotent paths.
3. Wait on the log line, twice. PostgreSQL opens its port during the first
   start of `initdb`, then restarts; waiting on the port gives you a connection
   that is reset a moment later.

   ```go
   testcontainers.WithWaitStrategy(
       wait.ForLog("database system is ready to accept connections").
           WithOccurrence(2).
           WithStartupTimeout(90 * time.Second),
   )
   ```

In CI, the `check / Integration Test` job runs on the runner's own Docker
daemon, and PostgreSQL starts as a sibling container. Ryuk is disabled
(`TESTCONTAINERS_RYUK_DISABLED=true`): the runner is thrown away after the run,
and Ryuk's connect step hung on hosted runners. Each test's `t.Cleanup` removes
its container.

Each run pulls the PostgreSQL image, which is most of the job's time.

**If local runs start to hang,** leftover containers have filled the Docker
daemon. Remove them:

```bash
docker rm -f $(docker ps -aq --filter label=org.testcontainers=true)
```

The integration build tag keeps the Docker SDK out of the service binary;
`go build ./...` does not link it.

## Lint

The `check / Lint` job runs only on pull requests and runs two passes:

1. `golangci-lint` with the repository's `.golangci.yml`.
2. The fleet lint policy, `.github/lint/golangci-policy.yml` from
   `gha-workflows` at the pinned SHA (`policy-lint: true`). With
   `policy-lint-blocking: true`, which every Go service sets, a policy finding
   fails the job.

**`unparam` trap.** If a test calls an unexported helper with the same constant
arguments production uses, `unparam` reports that the parameter always receives
that value. Test the helper with varied arguments.

## SonarQube Cloud gate

Each Go service has a SonarQube Cloud project `duynhlab_<repo>`, in the US
region that `sonarqube.yml` targets by default, with a Quality Gate
of **at least 80% coverage on new code**, plus the default reliability,
security and duplication conditions. New code means the lines the pull request
changed, so the gate asks for tests on what you touch, not a backfill.

The `sonar` job merges both coverage files, so integration-tested repository
code counts:

```yaml
sonar:
  needs: [check, gitleaks]
  uses: duynhlab/gha-workflows/.github/workflows/sonarqube.yml@<sha> # main
  with:
    project-key: 'duynhlab_${{ github.event.repository.name }}'
    organization: 'duynhlab'
    fail-on-quality-gate: false
    integration-coverage: true   # coverage.out + coverage-integration.out
  secrets:
    SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
```

- **The gate is measured, not enforced.** Every service passes
  `fail-on-quality-gate: false`, so a red gate does not fail CI or block a
  merge. A red gate on `main` in the SonarQube Cloud UI is still the signal to add
  tests. Enforcing it means setting `true` and adding the check to the
  [ruleset](rulesets.md).
- **Coverage exclusions** count against the percentage only; the files are
  still analysed. Set them with the `coverage-exclusions` input: `**/cmd/**`,
  `**/internal/core/database.go`, `**/db/migrations/**`, `**/mocks/**`,
  `**/*_mock.go`. The repository layer is not excluded.
- **Automatic Analysis must be off** in the SonarQube Cloud project
  (Administration → Analysis Method). SonarQube Cloud refuses a CI analysis while
  Automatic Analysis is on.
- The workflow needs the `SONAR_TOKEN` repository secret.

## References

- [testcontainers-go: PostgreSQL module](https://golang.testcontainers.org/modules/postgres/)
- [golangci-lint](https://golangci-lint.run/)
- [SonarQube Cloud: test coverage](https://docs.sonarsource.com/sonarqube-cloud/enriching/test-coverage/overview/)
