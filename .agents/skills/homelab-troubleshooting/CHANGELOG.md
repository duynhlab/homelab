# homelab-troubleshooting changelog

The skill's version is `metadata.version` in [SKILL.md](SKILL.md); the rules
for bumping it are in [AGENTS.md § Skill versioning](../../../AGENTS.md#skill-versioning).
Newest first.

## [Unreleased]

## [0.4.4] - 2026-12-30

- The Kind gate, the k6 commands and the telemetry checklist are linked in
  `docs/operations/`, where they moved from the docs site.

## [0.4.3] - 2026-12-29

- The demo-data link goes to `local-stack/docs/e2e-seed-data.md`, where the
  seed page moved.

## [0.4.2] - 2026-12-25

- Links follow the rewritten guides: renamed sections, and the pages split out
  of setup, the Envoy Gateway guide and the CDC guide. Labels name a section
  instead of its old number.

## [0.4.1] - 2026-12-25

- The demo-data link follows the k6 page's split: running the checks is
  `reliability/k6-run`.

## [0.4.0] - 2026-12-24

- The docs were refiled: runbooks are `docs/runbooks/<component>/`, decisions
  `docs/decisions/`, guides one folder per domain (`databases/postgresql/`,
  `networking/`), and a page's address is `/docs/<path>/`. Every path, link
  and link label in the skill follows. Alert-led routing opens a runbook with
  `read_doc` by the alert's name.

## [0.3.0] - 2026-12-24

- The pages left this repository: a `docs/...` name is a file in the docs
  repository, read through the `duynhlab-kb` MCP server or on the docs site.
  Alert-led routing searches with `search_docs` instead of grepping a tree,
  links to pages are site addresses, and the page edit goes to the
  `homelab-docs` skill there.

## [0.2.3] - 2026-12-22

- Point at the duynhlab plugin's `git-pr` skill and AGENTS.md § Working in
  this repo: `git-pr`, `git-worktrees` and `platform-engineer` left
  homelab.

## [0.2.2] - 2026-12-22

- Point docs-hygiene at `homelab-docs` `references/conventions.md` for the
  history, evidence and manifest-comment rules moved from AGENTS.md.

## [0.2.1] - 2026-12-04

- PostgreSQL domain: pg_stat_ch decodes ZSTD responses since v0.4.1, so the
  "LZ4 only" trap no longer holds.

## [0.2.0] - 2026-11-01

- Route `CertManager*` alerts to Secrets / TLS (their runbooks sit under
  `runbooks/gitops/`) and list all nine gitops runbooks.
- Correct three stale facts: services log through `pkg/logger/slogx`, not an
  otelzap tee; ClickHouse manifests live in `configs/clickhouse*/`; alert
  counts come from `scripts/alert-catalog-counts.sh`, which includes the
  Temporal rules.
- Loki joins the historical list; the keycloak runbook index gap is closed.
- The Record step and Cleanup mode hand the page edit to homelab-docs.
- Link to git-pr after the git-commits rename (#1473).

## [0.1.0] - 2026-10-29

- Added a **Known traps** section to seven domain references (22 traps): merge
  vs deploy, Flux `force`, chart renames, ZFS hosts, `cpu: null`, the Kind
  seed, alert-signal traps (`absent()`, count-once `increase()`, re-born
  series, label values, missing metrics, scrape intervals), mockpay
  discrepancies, Collector and Grafana traps, CNPG monitoring, pooler TLS,
  pg_stat_ch, CDC mirror status and stale slots, ClickHouse users, engines,
  XML comments and lazy log tables. Each trap was re-checked against the repo
  and links the doc that owns it; traps no doc owned were written there first.
- Added six evals (11 total) for the most common traps.
- SKILL.md tells the reader to check a domain's known traps before forming a
  new hypothesis.

## [0.0.1] - 2026-10-28

- Baseline: first draft, added in #1402. Entry modes, non-negotiables, ten domain routes and five evals.
