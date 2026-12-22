# AGENTS.md

Repository facts and shared gates for agents working in `homelab`. Procedures
live in the skills under `.agents/skills/` (Claude Code finds them through the
`.claude/skills/` symlinks; sub-agents sit in `.agents/agents/`). Keep one source
per rule: link to it, don't restate it. Repository conventions win over generic
IDE skills.

The owner's working rules, the runbooks (release, gates, Kind, dependency
review, ship) and the `git-pr` and `git-worktrees` skills come from the
duynhlab Claude Code plugin, [duynhlab/skills](https://github.com/duynhlab/skills);
its `platform-mode` router loads at session start. The repository's
`.claude/settings.json` declares the marketplace and enables the plugin;
personal permissions belong in `.claude/settings.local.json`. Install it once
per machine at user scope and switch it off there, so this repository and
every worktree of it turn it on and other folders do not:
`claude plugin install duynhlab@duynhlab --scope user` then
`claude plugin disable duynhlab@duynhlab --scope user`. A `--scope project`
install is tied to one folder path, so a new worktree would load without it.
This file holds what is true of homelab itself.

## Project overview

- `homelab` is the platform's GitOps, observability, databases/secrets and docs
  hub (Flux Operator + Kustomize + OCI). It holds no application source.
- The platform: 10 Go services, a React storefront and a back-office portal,
  with Keycloak as the identity provider. Service repos, `duynhlab/pkg`,
  `duynhlab/helm-charts`, `duynhlab/gha-workflows` and `duynhlab/images` are
  indexed in [`docs/README.md` § Repositories](docs/README.md#repositories).
- API contracts: [`docs/api/README.md`](docs/api/README.md). Trust it over the
  service repos' READMEs.
- Stack: Kind, Flux Operator, CloudNativePG + PgDog, OpenBao + External Secrets,
  Envoy Gateway, Temporal, ClickHouse, and VictoriaMetrics/Logs/Traces + Grafana
  + Pyroscope for telemetry (services instrument through `pkg/obsx`).

## Repository layout

```text
kubernetes/clusters/  # Flux bootstrap + Kustomization CRDs per cluster: the dependency chain
kubernetes/infra/     # controllers + configs: monitoring, databases, secrets, kyverno, envoy-gateway
kubernetes/apps/      # domain ResourceSets + per-service InputProviders + frontend
scripts/              # Kind/Flux/k6 helpers called by the Makefile
terraform/            # OpenTofu root that bootstraps the Flux Operator and FluxInstance
local-stack/          # Docker Compose e2e stack
docs/                 # start at docs/README.md
```

## Build, test, deploy

```bash
make validate     # manifest dry-run; run before every push
make up / down    # Kind + Flux + apps / delete the cluster
make seed         # demo data on Kind (not desired state, so Flux never runs it)
make e2e GATE=compose|kind   # k6 assertion layer for both gates
make flux-status  # flux get all -A
make docs-check   # changed docs pages; CI runs the same script
cd local-stack && docker compose up -d --build   # SPA :3001, edge :8080
```

In a service repo: `GOTOOLCHAIN=auto go build ./... && go test ./...`.

- Flux bootstrap is OpenTofu (`make flux-up` → `tofu apply` in `terraform/`),
  not `kubectl apply`. Edit the FluxInstance in
  `kubernetes/clusters/<cluster>/flux-system/instance.yaml`, never in Terraform.
- Release gate: before tagging any change to a service repo, a `pkg` module,
  gateway config, `compose.yaml` or the SPA, run the full local-stack E2E audit
  ([`local-stack/docs/e2e-audit.md`](local-stack/docs/e2e-audit.md)) and the Kind
  audit ([`docs/platform/kind-e2e-audit.md`](docs/platform/kind-e2e-audit.md))
  against the exact SHAs being released. An audit of PR worktrees is early
  feedback and does not qualify a tag. A failed row blocks the tag. The release
  flow itself (`dev` → `main`, promote the tested digest) is in
  [`docs/platform/ci-cd/branching-and-release.md`](docs/platform/ci-cd/branching-and-release.md).
- Phase B of the local-stack audit drives a real browser: run
  `agent-browser skills get core` first.
- Keep a row's pass bar in the runbook, not only in the k6 code
  ([`docs/testing/k6.md`](docs/testing/k6.md)).
- Demo login: `alice` / `password123`, by username.

## Kyverno admission rules

Every manifest must pass admission: an explicit namespace (never `default`);
images `ghcr.io/duynhlab/<repo>/<image>:<sha|X.Y.Z>`, never `:latest`;
`requests.{cpu,memory}` and `limits.memory` on every container; liveness and
readiness probes on the main container; PSS baseline. `pss-restricted-apps` is
disabled until the images run as non-root (conditions in the policy header).
Need an exception? Add one under `kubernetes/infra/configs/kyverno/exceptions/`
with an owner and `expires-at`, and update
[`docs/security/policy-exceptions.md`](docs/security/policy-exceptions.md).
Never loosen the policy. Catalog:
[`docs/security/policy-catalog.md`](docs/security/policy-catalog.md).

## Gotchas & non-obvious rules

- `wait: true` silently disables `healthChecks` (Flux runs one or the other), and
  `wait` only checks what the Kustomization applies. A wave that must gate on
  objects an operator creates later lists them in `healthChecks` and omits
  `wait`.
- Wave order is `dependsOn` in `kubernetes/clusters/local/*.yaml`; the graph is in
  [`docs/platform/setup.md`](docs/platform/setup.md). `cdc` must not depend on
  `apps-local` (analytics' `/ready` reads its views), and `databases-cnpg-dr` is
  the last wave. Count waves at run time (`kubectl get ks -A`) rather than
  trusting a number in prose.
- CHANGELOG: `### Category` → `#### Component`, in the order the template comment
  at the top of `CHANGELOG.md` gives (that comment also contains these headings,
  so anchor inserts below it). New entries go at the top of their group in
  `[Unreleased]`; released sections are append-only. Cutting a release renames
  `[Unreleased]` to `[X.Y.Z] - YYYY-MM-DD` and opens a fresh `[Unreleased]`.
- Image names are multi-level: `<name>-service/<name>-service`; the `migrate`
  init container reuses the service image. Tags carry no `v`.
- Add a service: namespace in `kubernetes/infra/controllers/namespaces.yaml`
  (`platform.duynhlab.dev/tier: app`), then a `ResourceSetInputProvider` in
  `kubernetes/apps/services/<name>.yaml` with its domain label
  ([guide](docs/platform/application-delivery.md)).

## Working in this repo

- **Which repository.** Handlers, logic and their tests live in the matching
  `*-service` or `frontend` repo; shared Go libraries in `duynhlab/pkg`; the
  `duynh` and `slo` charts in `duynhlab/helm-charts`; reusable CI in
  `duynhlab/gha-workflows`. Cluster manifests, pins, ingress, NetworkPolicy and
  a service's observability live here. Sibling repos sit next to homelab
  (`../<name>-service`, `../pkg`).
- **API truth is `docs/api/`**, not service READMEs: routes, payloads, the call
  graph and ownership. Explain a contract in your own words and link its file;
  change the owning `docs/api/` file in the PR that changes the contract. Before
  an API-facing edit (routes, gateway, NetworkPolicy, service manifests), read
  the service's file and [`api.md` edge exposure](docs/api/api.md#edge-exposure).
- **One primary domain per task**; cross-domain work states ownership and the
  Flux wave order. Start from the domain hub in [Reference](#reference).
- **Match the gate to the change:** a focused PR for a fix, a bump or a narrow
  docs correction; an RFC/ADR when the design is substantial or contested
  ([homelab-proposals](.agents/skills/homelab-proposals/SKILL.md)). A new
  component or signal brings its alerts, runbook, SLO and dashboard.
- **The edge is Envoy Gateway and the Gateway API**; Kong is history.
- **Before you stop**, the tracking issue has the evidence, what is left and the
  next action ([work tracking](docs/platform/work-tracking.md#complete-and-resume-work)).

## Contribution workflow

- Never push to `main`: branch, PR, squash-merge. Branch names, commit and PR
  text follow the plugin's `git-pr` skill; worktrees follow its
  `git-worktrees` skill.
- Commits are authored `duynhne <108656040+duynhne@users.noreply.github.com>`
  (pass `--author`; agent machines default to the bot) with one trailer,
  `Co-Authored-By: duynhbot <bot@duynh.me>`. Run `gh auth switch --user duynhne`
  before opening PRs.
- The PR body follows `.github/pull_request_template.md`: the issue it serves,
  the tradeoffs, and gate evidence as counts. Issues, labels, priorities and
  titles follow [work tracking](docs/platform/work-tracking.md); tradeoffs an ADR
  left open go on its tracker
  ([ADR working log](docs/proposals/adr/README.md#working-log)).

### Skill versioning

Each skill keeps a semver `metadata.version` in its `SKILL.md` frontmatter and a
`CHANGELOG.md` beside it. Bump it in the PR that changes the skill: patch for
wording or a link, minor for a new reference, trap, eval or mode, major for a
changed contract or required input. A lesson found mid-task goes under
`## [Unreleased]` until the next PR releases it.

## Docs conventions

Docs are a deliverable here. English only, Mermaid by default (Draw.io only when
asked for by name or for an existing `.drawio`), accurate to what is deployed
(**planned** for the rest), no third-party links beyond official docs. The full
rules for pages, evidence, manifest comments and diagrams are in
[homelab-docs › conventions](.agents/skills/homelab-docs/references/conventions.md);
write and review docs with that skill.

## Reference

| Topic | Start here |
|-------|-----------|
| Working rules and runbooks | the duynhlab plugin's `platform-mode` router ([duynhlab/skills](https://github.com/duynhlab/skills)) |
| Writing, editing and reviewing docs | [homelab-docs](.agents/skills/homelab-docs/SKILL.md) |
| RFC / ADR lifecycle | [homelab-proposals](.agents/skills/homelab-proposals/SKILL.md), research via the [proposals-researcher](.agents/agents/proposals-researcher.md) sub-agent |
| Incidents and debug-note cleanup | [homelab-troubleshooting](.agents/skills/homelab-troubleshooting/SKILL.md) |
| Draw.io diagrams | [homelab-drawio](.agents/skills/homelab-drawio/SKILL.md) |
| Branches, commits, PRs / worktrees | the plugin's `git-pr` / `git-worktrees` skills |
| Work intake, labels, issue names | [work tracking](docs/platform/work-tracking.md) |
| Setup and the wave graph | [`docs/platform/setup.md`](docs/platform/setup.md) |
| API | [`docs/api/api.md`](docs/api/api.md), [`docs/api/README.md`](docs/api/README.md#service-contracts) |
| Observability / alerts | [`docs/observability/README.md`](docs/observability/README.md), [alert catalog](docs/observability/alerting/alert-catalog.md) |
| Databases / secrets / edge | [databases](docs/databases/architecture.md), [secrets](docs/secrets/README.md), [envoy-gateway](docs/platform/envoy-gateway.md) |
| Controllers / security / bootstrap | [`kubernetes/infra/README.md`](kubernetes/infra/README.md), [`docs/security/README.md`](docs/security/README.md), [`terraform/README.md`](terraform/README.md) |
| Local e2e / CI/CD and releases | [`local-stack/README.md`](local-stack/README.md), [branching and release](docs/platform/ci-cd/branching-and-release.md) |
| Docs index / proposals | [`docs/README.md`](docs/README.md), [`docs/proposals/`](docs/proposals/) |
