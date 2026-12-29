# Documentation

The documentation moved out of this repository on 2026-12-24. It is written in
`duynhlab/knowledge-base` and read at
**<https://knowledge-base.duyne.workers.dev/docs/>**. This folder is the
signpost. The `.kb-use-snapshot` marker tells the documentation MCP server to use the index from the knowledge-base checkout.

## Where things are

A page's address is its file path: `docs/runbooks/keda/KedaScalerErrors.md` is
`/docs/runbooks/keda/KedaScalerErrors/`. An old `/guides/...` link still
redirects.

| I want to | Go to |
|-----------|-------|
| Bring the platform up on Kind | [platform/setup](https://knowledge-base.duyne.workers.dev/docs/platform/setup/) |
| Handle a firing alert | [runbooks](https://knowledge-base.duyne.workers.dev/docs/runbooks/), one folder per component, one page per alert name |
| Look up an API contract | [services](https://knowledge-base.duyne.workers.dev/docs/services/) |
| PostgreSQL, ClickHouse, Valkey | [databases](https://knowledge-base.duyne.workers.dev/docs/databases/) |
| Envoy Gateway, NetworkPolicy, TLS | [networking](https://knowledge-base.duyne.workers.dev/docs/networking/) |
| Metrics, logs, traces, dashboards | [observability](https://knowledge-base.duyne.workers.dev/docs/observability/) |
| Kyverno, Keycloak, OpenBao | [security](https://knowledge-base.duyne.workers.dev/docs/security/) |
| Temporal workflows and worker scaling | [workflows](https://knowledge-base.duyne.workers.dev/docs/workflows/) |
| Pipelines, branching and releases | [ci-cd](https://knowledge-base.duyne.workers.dev/docs/ci-cd/) |
| SLOs, k6 and the release audits | [reliability](https://knowledge-base.duyne.workers.dev/docs/reliability/) |
| Why something was built this way | [decisions](https://knowledge-base.duyne.workers.dev/docs/decisions/): ADRs and RFCs |

## What stays in this repository

- [E2E fixtures for Kind and Compose](../local-stack/docs/e2e-seed-data.md) covers test users, data and seed behavior.

- [`local-stack/docs/`](../local-stack/docs/): the Compose stack's own audit
  and parity notes.
- The `README.md` beside a set of manifests, such as
  [`kubernetes/infra/README.md`](../kubernetes/infra/README.md) and
  [`terraform/README.md`](../terraform/README.md).
- [`AGENTS.md`](../AGENTS.md): the rules for working here.
- [`img/topology.svg`](img/topology.svg): a copy of the request-path diagram
  for the root README. Its Draw.io source is on the
  [platform diagrams](https://knowledge-base.duyne.workers.dev/docs/platform/diagrams/)
  page; copy the exported SVG here again when the diagram changes.

## Changing a page

A change here that makes a page wrong (a route, a pin, an alert, a wave) is
finished when the page is changed too, in the docs repository, with the two
pull requests linked. See [AGENTS.md § Docs](../AGENTS.md#docs).
