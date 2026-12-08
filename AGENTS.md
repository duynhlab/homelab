# AGENTS.md

Source of truth for **repository facts and shared contribution gates** AI
agents need in homelab: layout, build commands, admission rules, Flux gotchas,
documentation conventions, PR workflow and Git/GitHub identity.

Read [platform-engineer](.agents/skills/platform-engineer/SKILL.md) before any
non-trivial task for operating procedure, the owner's working rules, API trust,
and domain routing. When a design record is the gate, authoring the RFC/ADR
lifecycle follows
[homelab-proposals](.agents/skills/homelab-proposals/SKILL.md). For commit
messages, branch names and PR text, follow the skill routing in
[Contribution workflow](#contribution-workflow).

Repository skills live under `.agents/skills/`; Claude Code discovers them
through matching `.claude/skills/` symlinks. Repository sub-agents live
under `.agents/agents/` with matching `.claude/agents/` symlinks, a path
Cursor also reads. Keep one source per skill or sub-agent.
Generic IDE skills supplement these instructions; repository conventions
take precedence when they differ.

This repo (`homelab`) is the platform's **Infrastructure, GitOps,
Observability, and Docs** hub; application code lives in separate repos — see
[`docs/README.md` § Repositories](docs/README.md#repositories). API contracts:
[`docs/api/README.md`](docs/api/README.md) (trust over service-repo READMEs;
details in platform-engineer, not duplicated here).

## Project overview

- **`duynhlab` microservices platform** — **10 deployed Go microservices** + a React storefront + a back-office portal, with Keycloak as the identity provider (auth-service retired, RFC-0024 P5). All 10 run in local-stack and the cluster; checkout P5 shipped (API + checkout-worker).
- **This repo (`homelab`):** GitOps (Flux Operator + Kustomize + OCI), observability, databases/secrets infra, and docs. No application source here.
- **Service repos:** `user-service`, `product-service`, `inventory-service`, `cart-service`, `order-service`, `review-service`, `shipping-service`, `notification-service`, `payment-service`, `checkout-service`, and `frontend` (`auth-service` is archived — Keycloak replaced it); shared Go library `duynhlab/pkg`; charts in `duynhlab/helm-charts` (`duynh` for the workloads, `slo` for each service's request SLOs). Reusable CI in `duynhlab/gha-workflows`. Platform-built images (the ClickHouse DDL image volume) in `duynhlab/images`, pinned `ghcr.io/duynhlab/images/<image>:<semver>@sha256:…` and signature-checked by `.github/workflows/platform-images.yml`.
- Full index: [`docs/README.md` § Repositories](docs/README.md#repositories), [`docs/api/README.md`](docs/api/README.md).

## Repository layout

```text
kubernetes/
  clusters/   # Flux bootstrap + Kustomization CRDs per cluster (local/prod) — the dependency chain
  infra/      # Controllers + configs: monitoring, APM, databases, secrets, SLO, kyverno, envoy-gateway
  apps/       # Domain ResourceSets + per-service InputProviders + frontend
scripts/      # Kind/Flux helpers (called by the Makefile)
terraform/    # OpenTofu root: Flux Operator + FluxInstance bootstrap (flux-operator-bootstrap module)
local-stack/  # Docker Compose e2e stack (Postgres + Valkey + 10 services + mockpay + standalone Envoy Gateway + Keycloak + SPA)
docs/         # Documentation (start at docs/README.md)
```

## Build, test, deploy

```bash
make validate     # Kustomize/manifest dry-run — run before every push
make up           # Kind + Flux + apps (one-command bring-up)
make flux-up      # OpenTofu bootstrap of Flux Operator + FluxInstance (terraform/)
make tf-plan      # Flux bootstrap drift check — zero diff once applied
make flux-status  # flux get all -A
make flux-push    # publish manifests to the OCI registry
make flux-sync    # force reconciliation
```

- **Flux bootstrap is OpenTofu, not `kubectl apply`.** `make flux-up` runs
  `tofu apply` in `terraform/`; a bootstrap `Job` installs the operator and the
  `FluxInstance` (`kubernetes/clusters/<cluster>/flux-system/instance.yaml`),
  then Flux adopts and reconciles steady-state. Edit the `FluxInstance` in that
  YAML, never duplicate it in Terraform. See [`terraform/README.md`](terraform/README.md).

- **e2e:** `cd local-stack && docker compose up -d --build` → SPA at `:3001`, API gateway at `:8080`. Demo login `alice` / `password123` (by **username**).
  An early integration audit may run on sibling PR worktrees, but its evidence
  does not qualify a release tag. **Before tagging** any change touching a
  service repo, **any `pkg` module**, gateway config, `compose.yaml`, or the SPA,
  run the **full E2E release audit** (API contract + real browser + telemetry
  sanity) in [`local-stack/docs/e2e-audit.md`](local-stack/docs/e2e-audit.md)
  against the exact merged commit SHAs intended for release. All A/B/C rows
  must pass; paste the evidence table into the PR or release record. A failed
  row blocks the tag. **Phase B (browser):** read the **agent-browser** skill
  from the agent IDE and run `agent-browser skills get core`, then follow the
  Phase B commands in the local-stack E2E runbook.
- **k6 assertion layer:** the HTTP-shaped rows of both gates are asserted by
  `make e2e GATE=compose|kind` ([`scripts/k6/`](scripts/k6/),
  [`docs/testing/k6.md`](docs/testing/k6.md), ADR-056). A failed row exits
  non-zero and prints the evidence table — prefer it over pasting `curl` by hand,
  and keep a row's pass bar in the runbook rather than only in code.
- **Service dev:** in the service repo, `GOTOOLCHAIN=auto go build ./... && go test ./...`.

## Platform architecture & conventions

- **Observability (platform stack):** VictoriaMetrics, Grafana, VictoriaTraces, VictoriaLogs, ClickHouse, Pyroscope, Vector (Loki, Tempo and Jaeger all removed — RFC-0027 / ADR-058 + ADR-059; the retired manifests sit beside their kustomization as `*.yaml.bak`). SLO via Sloth. Envoy Gateway emits edge spans (OTLP gRPC, W3C, ParentBased). Application instrumentation policy (otel middleware chain, OTLP export, trace/log correlation) lives in service repos via `pkg/obsx` — see the platform-engineer skill when editing ingress, NetworkPolicy, or observability docs.
- **Diagrams:** **Mermaid is the default — never ASCII art** (`flowchart`, `sequenceDiagram`, etc.). Palette and workflow in Docs conventions below. **Draw.io (`.drawio`) is the exception, only when asked for by name or when editing a `.drawio` that already exists** — route that work through the [`homelab-drawio` skill](.agents/skills/homelab-drawio/SKILL.md). The skill plans each diagram as a YAML model (`<name>.ir.yaml`) and generates the `.drawio` from it, top-down or as a sequence view of one scenario; edit the IR, never the generated XML.
- **Stack:** Go 1.27 (services, not authored here), PostgreSQL (CloudNativePG operator, PgDog pooler, Barman backups), OpenTelemetry, Flux Operator + Kustomize + OCI, Kind + Helm 3, OpenBAO + External Secrets Operator.

## Kyverno admission rules

Every manifest applied to the cluster must satisfy admission:
- Explicit namespace, never `default`.
- Image `ghcr.io/duynhlab/<repo>/<image>:<sha|vX.Y.Z>` — **never `:latest`**.
- `resources.requests.{cpu,memory}` + `resources.limits.memory` on every container.
- `livenessProbe` + `readinessProbe` on the main container.
- PSS baseline (no `privileged`/`hostNetwork`/`hostPID`/`hostIPC`/`hostPath`). The stricter `pss-restricted-apps` policy is **disabled since 2026-08-17** — the Kind audit showed the platform cannot satisfy `runAsNonRoot` until the service images ship a non-root `USER`, so it only produced findings nobody could act on. Conditions for bringing it back are in the policy file's header.
- Need an exception? PR under `kubernetes/infra/configs/kyverno/exceptions/` with `platform.duynhlab.dev/owner` + `expires-at`; update [`docs/security/policy-exceptions.md`](docs/security/policy-exceptions.md). Do **not** loosen the policy itself. Catalog: [`docs/security/policy-catalog.md`](docs/security/policy-catalog.md).

## Gotchas & non-obvious rules

- **`wait: true` silently disables `healthChecks`.** They are mutually exclusive
  in Flux and `wait` wins. `wait` checks only the resources the Kustomization
  *applies*, so an overlay that applies only custom resources whose status kstatus
  cannot assess reports Ready instantly — measured 2026-08-28 on
  `clickhouse-local`: **371ms, zero StatefulSets in existence**, downstream
  released. If a wave must gate on objects an operator creates later (StatefulSets
  behind a CR), list them in `healthChecks` and **omit `wait`**. A wave carrying
  both is a wave that gates on nothing.
- **Flux enforces deployment order via `dependsOn`** — apps won't start until infra is ready. Chain (in `kubernetes/clusters/local/`):
  ```text
  flux-system → controllers-local → {secrets, monitoring, network-policies,
  gateway-api-crds, pgroles-operator, ...}
  secrets → {cert-manager, clickhouse-keeper, storage, profiling}
  clickhouse-keeper → clickhouse (also after storage: RustFS cold-tier bucket) →
  clickhouse-schema (DDL bootstrap Job) → tracing
  cert-manager → {envoy-gateway (also after gateway-api-crds),
  cnpg-barman-plugin}
  databases (after secrets + monitoring + cnpg-barman-plugin + pgroles-operator +
  storage + network-policies) → {keycloak, temporal}
  envoy-gateway-config (after envoy-gateway + cert-manager + keycloak)
  openbao-oidc-config (after secrets + envoy-gateway-config) — ADR-062
  flux-web (after secrets + cert-manager) — Flux web UI SSO objects
  monitoring → {kyverno-policies, mcp, caching, keda,
  grafana-dashboards-as-code-folders → grafana-dashboards-as-code-dashboards}
  keda (ADR-055) → {temporal, apps-local}
  temporal → temporal-config
  cdc (after databases + temporal-config + secrets + storage + cert-manager) —
  PeerDB, RFC-0030; must NOT depend on apps-local (analytics /ready reads its views)
  kyverno-policies → policy-reporter
  apps-local (depends: databases + monitoring + temporal-config + keda)
  databases-cnpg-dr (after databases + secrets + apps-local) — the DR replica comes last
  ```
  (Re-counted 2026-10-26: 32 Kustomization CRs are declared in `clusters/local/`;
  `mcp-local` has been commented out of its kustomization since 2026-08-21, so 31
  apply; `flux-system` is created by the FluxInstance rather than this directory,
  and a cluster therefore reports **32**. The figure was
  stale twice before, each time because it was derived by adding one to the
  last rather than re-counting — the exact failure the next sentence warns
  about. Count them at run time rather than trusting this number; full graph in
  [`docs/platform/setup.md`](docs/platform/setup.md).)
- **CHANGELOG.** Entries grouped **`### Category` → `#### Component`** per the hidden template comment at the top of `CHANGELOG.md` (categories, fixed order: `Breaking Change`/`Feature`/`Bugfix`/`Performance`/`Dependency`/`Deprecation`; components: GitOps, Gateway, Observability, Databases, Secrets, Security, Services, Temporal, Local-stack, Docs, Proposals, CI). New entries go at the **top** of the matching group in `[Unreleased]`. **Released sections are append-only** — never edit or remove `[X.Y.Z]` history (older releases keep the format they shipped with). Cutting a release = rename `[Unreleased]` → `[X.Y.Z] - YYYY-MM-DD` (condensing the entries then is fine) and add a fresh empty `[Unreleased]` under the template comment.
- **Image naming:** `ghcr.io/duynhlab/<repo>/<image>` (multi-level). The domain ResourceSets render `<name>-service/<name>-service` into the `duynh` chart; the `migrate` init container reuses that same image, so there is no second image per service.
- **Add a service:** declare its namespace in `kubernetes/infra/controllers/namespaces.yaml` (with `platform.duynhlab.dev/tier: app`; that file is the only owner, and the domain templates render no Namespace), then create `kubernetes/apps/services/<name>.yaml` (`ResourceSetInputProvider`, label `platform.duynhlab.dev/domain: <domain>`); the domain ResourceSet auto-discovers it. `make validate && make sync`. Guide: [`docs/platform/application-delivery.md`](docs/platform/application-delivery.md).
- **Demo creds:** `alice` / `password123` — login by `username`, not email.

## Contribution workflow

When writing or reviewing branch names, commit messages, squash messages, or
PR titles and descriptions, read [the git-pr skill](.agents/skills/git-pr/SKILL.md),
the source of truth for their conventions. For creating, using, or cleaning up worktrees
(including proving a squash-merged branch landed before deletion), read
[the git-worktrees skill](.agents/skills/git-worktrees/SKILL.md).

- **Never push to `main`.** Branch → PR → squash-merge.
- **PR body** follows `.github/pull_request_template.md` (how to write it:
  [git-pr § Pull requests](.agents/skills/git-pr/SKILL.md#pull-requests)): `Part of #<sub-issue>`
  (or `Closes #N`), the tradeoffs made, and the gate evidence as counts. Work
  under a design record links its owning initiative or independent ADR tracker;
  independently verifiable outcomes become native sub-issues. Follow
  [work tracking](docs/platform/work-tracking.md) for intake, priorities, and
  completion. Tradeoffs the ADR did not settle go on that issue, not only in the PR
  ([`docs/proposals/adr/README.md` § Working log](docs/proposals/adr/README.md#working-log)).
- Author every commit as `duynhne <108656040+duynhne@users.noreply.github.com>`
  (set `--author` explicitly — agent machines default to the bot identity) with a
  `Co-Authored-By: duynhbot <bot@duynh.me>` trailer; **`gh auth switch --user duynhne`**
  for PRs. See [git-pr](.agents/skills/git-pr/SKILL.md).

### Skill versioning

Each repository skill carries a semver `metadata.version` in its `SKILL.md`
frontmatter (the portable Agent Skills field; no Git tags) and a
`CHANGELOG.md` beside it. Bump it in the PR that changes the skill's
behaviour: **patch** for wording, a link or a corrected route; **minor** for a
new reference, trap, eval or mode; **major** for a changed contract, entry
mode or required input. A lesson found mid-task goes under `## [Unreleased]`
in that skill's changelog, so the next PR can release it.

### Issue naming

Use one bracketed prefix and an English title when creating or renaming issues:

| Work | Title | GitHub issue type |
|------|-------|-------------------|
| Failure | `[Bug] <component and symptom>` | `Bug` |
| Implementation, operations or audit | `[Task] <action and outcome>` | `Task` |
| Documentation or research | `[Docs] <action and subject>` | `Task` |
| Independent accepted ADR implementation tracker | `[ADR-NNN] <decision title>` | `adr` |
| RFC implementation index | `[RFC-NNNN] <tracking purpose>` | `Task` |

Use the matching [issue form](.github/ISSUE_TEMPLATE/); its title is a default,
not an enforcement rule. Replace the ADR number placeholder. An RFC index uses
`Task` and links its ADR trackers; it does not replace them or approve a design.
ADR documentation obligations remain native `Task` sub-issues with the `[Docs]`
prefix and the task form's acceptance and verification sections.

The prefix helps readers scan titles; the native type supports filtering.
Labels describe affected areas and other attributes. Preserve automation-owned
labels. Native issue types classify work; `area/*` labels identify domains and one
`priority/*` label ranks triaged work. Existing legacy labels remain compatible;
new usage follows the [label policy](docs/platform/work-tracking.md#labels).
Track dependencies with native parent, sub-issue and blocked-by relationships
rather than status flags in titles.

## Docs conventions

Docs are a first-class deliverable in this repo. Write, edit and review them
with the [homelab-docs](.agents/skills/homelab-docs/SKILL.md) skill, which
routes to the rules below and owns verification, page shapes and prose. When
writing or refactoring them:
- **English only**; **Mermaid is the default** for diagrams (never ASCII art — see Platform architecture). Reach for **Draw.io** only when it is asked for by name or an existing `.drawio` is being edited → [`homelab-drawio` skill](.agents/skills/homelab-drawio/SKILL.md).
- Architecture guides use the house shape (model: [`docs/observability/profiling/README.md`](docs/observability/profiling/README.md)): hook → quick facts → concept → architecture → platform behavior → operations → references. Adapt to the reader's task: hubs prioritize navigation, runbooks prerequisites/actions/expected results/recovery, and references lookup. Include diagrams where they answer a useful question.
- **Be accurate to the deployed reality.** Mark designed-but-not-yet-deployed things as **planned** (don't describe targets as current); cross-check claims against the manifests.
- **Synthesize external material in-house** — learn from articles/newsletters, then write it in our own words + Mermaid; **don't embed third-party links** (official product docs already in a References section are fine).
- One hub per area; link every new doc from [`docs/README.md`](docs/README.md) and the area index.
- **New pages start from [`docs/_templates/`](docs/_templates/README.md)** (the ADR-083 reader contracts: tutorial, how-to, reference, explanation) or the area's own template. Run `make docs-check` before pushing a docs change; CI runs the same script on the changed pages.
- **RFC domain spin-off:** when an owner promotes research to `docs/<area>/<topic>/README.md`, use the house shape above, English only, link `RFC-NNNN/research.md` + `RFC-NNNN/README.md`. Diagrams may repeat research — keep labels accurate to deployed vs **planned** reality.

### Documentation history and evidence

- Use Git history and PRs for editorial change history. Ordinary guides,
  references and indexes do not need a manually maintained update footer.
- Update explanations in place to describe the resulting system. Release
  changes belong in CHANGELOG; design rationale belongs in the owning ADR/RFC.
- Keep dates that belong to decisions, incidents, releases and measurements,
  including RFC/ADR lifecycle metadata and historical evidence records.
- Record verification beside the relevant claim or procedure: scope, date,
  source or environment/version, and evidence reference. Distinguish repository
  review from runtime testing; refresh the date only when that check is repeated.
- Before removing a narrative footer, preserve unique operational knowledge in
  its owning section and unique evidence in its existing record. Consolidate
  the useful content instead of relocating the editing diary verbatim.

### Manifest comments

- Explain a current, non-obvious constraint, its reason or the consequence of
  changing it, beside the relevant field. Prefer 1–3 lines per explanation;
  retain more when necessary to make an operational warning unambiguous.
- Keep one explanation per concern. Update or replace comments attached to
  changed fields so they describe the resulting configuration; omit comments
  that merely restate YAML. Review within the task's scope.
- Put long operational guidance in the owning guide/runbook and link it.
  Release history, incident timelines, logs and validation evidence belong in
  commits, PRs or the owning record, not accumulated beside a value.
- Keep disabled configuration when it represents an intentional current state,
  with a short reason and a reference for re-enabling it. Remove obsolete
  alternatives only after checking their purpose.
- Preserve tooling directives (including Flux image-policy markers), license
  notices and comments inside embedded scripts/configuration with their own
  semantics. Comment cleanup must preserve parsed and rendered configuration.

### Diagram workflow

Treat every architecture diagram as an executable summary of the repository,
not decoration. [`docs/api/api.md`](docs/api/api.md#platform-api-topology) is the
reference style.

1. **Choose one question.** State whether the diagram explains topology, a
   request path, ownership, lifecycle, or a historical migration. Split a
   diagram that tries to answer more than one of these.

   **Repeating a diagram in another file is allowed**, and is not the same as
   splitting one badly. Two files may draw the same system when each owns a
   different question about it — `docs/api/workflows.md` owns the work layer's
   topology, `docs/api/temporal.md` owns how a task finds its build, and
   `docs/proposals/rfc/RFC-NNNN/` owns why the shape was chosen. When you carry a
   diagram across, say in the lead-in which question *this* copy answers, and
   **link** the canonical explanation rather than restating it. What is forbidden
   is two files claiming the same answer, because then only one can be right after
   the next change. `docs/api/` is the trusted source for every microservice, so a
   diagram it lacks is a gap worth closing even when a proposal already has one.
2. **Verify current reality.** Check service code, `docs/api/{service}.md`,
   `local-stack/compose.yaml`, and the relevant Kubernetes manifests. A current
   topology must include every relevant deployed service, worker, backend, and
   protocol. Historical diagrams must say **historical** in the surrounding
   text.

   For anything not deployed, the label follows the **design record's status**,
   not your confidence in it:

   | Record state | Label | Example |
   |---|---|---|
   | ADR/RFC `Accepted`, not yet applied | **`planned`** | a decided rollout that has not landed |
   | ADR `Proposed` under an `Accepted` RFC | **`planned`** + name the record + **`not installed`** | `planned — ADR-055, not installed` |
   | Research phase, direction still open | **`reference`** + **`not deployed`** | shapes explored in `research.md` |

   A `Proposed` ADR is committed in *direction* and not in *decision*, so its
   nodes may be drawn — naming the record is what keeps that honest, and it gives
   a reader one place to check whether the answer has changed.
3. **Use semantic structure.** The outermost subgraph/frame is the system
   boundary (the cluster); only off-platform nodes (browser, Git, registry,
   third parties) sit outside it. Prefer domain/layer subgraphs nested in it, stable node IDs,
   quoted labels, `<br/>` for intentional line breaks, and database shapes for
   persistent stores. Label edges with protocols or ports only when that detail
   helps answer the diagram's question.
4. **Use semantic colors.** Architecture flowcharts use the shared palette
   below. Signal-specific observability diagrams may additionally use the
   metric/log/trace/profile classes. Do not invent decorative per-node colors
   or rely on color alone to communicate state.

   ```text
   classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
   classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
   classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
   classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
   classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
   classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
   classDef metric fill:#ffe8cc,color:#111,stroke:#e8590c;
   classDef log fill:#d3f9d8,color:#111,stroke:#2f9e44;
   classDef trace fill:#c5f6fa,color:#111,stroke:#0c8599;
   classDef profile fill:#f3d9fa,color:#111,stroke:#9c36b5;
   classDef collector fill:#e0f2fe,color:#0c4a6e,stroke:#1971c2;
   classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
   ```

5. **Make state explicit.** Solid arrows are current paths. Dotted arrows mean
   optional, indirect, reference, or documented exceptions and must have a
   label. Planned nodes and edges must also contain the word `planned`; a dashed
   border is supplementary, not the only signal. In Draw.io, **moving** dashes
   (`flowAnimation`) mark a current primary flow and are not a dotted arrow; a
   static PNG shows them as dashes, so read the legend (house style § Edges in
   the [`homelab-drawio` skill](.agents/skills/homelab-drawio/references/house-style.md#edges)).
6. **Provide a legend at the right level.** A platform-wide architecture with
   four or more semantic classes needs a compact legend. Area-level and smaller
   diagrams may rely on the nearest area legend when they use exactly the same
   palette. Sequence diagrams and data charts do not need class
   definitions.
7. **Render before review.** Render every changed Mermaid block with `mmdc` or
   Kroki, inspect the output for clipping and ambiguous crossings, then run
   link/fence checks. For an area-wide refactor, render every Mermaid block in
   that area, including unchanged diagrams, to catch shared-reader regressions.

## Reference

| Topic | Start here |
|-------|-----------|
| Work intake, Project views, labels, and completion | [Track platform work](docs/platform/work-tracking.md) |
| Agent operating procedure | [`.agents/skills/platform-engineer/SKILL.md`](.agents/skills/platform-engineer/SKILL.md) |
| Incident troubleshooting / debug-note cleanup | [homelab-troubleshooting](.agents/skills/homelab-troubleshooting/SKILL.md) |
| Branch names, commits, PR titles and descriptions | [git-pr](.agents/skills/git-pr/SKILL.md) |
| Worktree lifecycle and cleanup | [git-worktrees](.agents/skills/git-worktrees/SKILL.md) |
| Writing, editing and reviewing docs | [homelab-docs](.agents/skills/homelab-docs/SKILL.md) |
| RFC / ADR authoring lifecycle | [homelab-proposals](.agents/skills/homelab-proposals/SKILL.md) |
| RFC research phase | [proposals-researcher](.agents/agents/proposals-researcher.md) sub-agent |
| Draw.io diagrams (asked by name, or an existing `.drawio`) | [homelab-drawio](.agents/skills/homelab-drawio/SKILL.md) |
| Docs index | [`docs/README.md`](docs/README.md) |
| Setup / commands | [`docs/platform/setup.md`](docs/platform/setup.md) |
| API (shared rules and service contracts) | [`docs/api/api.md`](docs/api/api.md), [`docs/api/README.md`](docs/api/README.md#service-contracts) |
| Observability | [`docs/observability/README.md`](docs/observability/README.md) |
| Databases | [`docs/databases/architecture.md`](docs/databases/architecture.md) |
| Secrets | [`docs/secrets/README.md`](docs/secrets/README.md), [`docs/secrets/openbao.md`](docs/secrets/openbao.md) |
| Platform edge (gateway) | [`docs/platform/envoy-gateway.md`](docs/platform/envoy-gateway.md) |
| Caching | [`docs/api/caching.md`](docs/api/caching.md) · [`docs/caching/README.md`](docs/caching/README.md) |
| Alerts catalog | [`docs/observability/alerting/alert-catalog.md`](docs/observability/alerting/alert-catalog.md) |
| Proposals (RFC/ADR) | [`docs/proposals/`](docs/proposals/) |
| Repos | [`docs/README.md` § Repositories](docs/README.md#repositories) |
