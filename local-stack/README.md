# Local end-to-end verification

`local-stack` is the pre-release verification environment for the duynhlab
application platform: validate the exact source candidate here before creating
an immutable release tag and promoting its image to Kind.

| Attribute | Value |
|-----------|-------|
| **Runtime** | Docker Compose; no Kubernetes cluster required |
| **Purpose** | Full application-path, browser, and telemetry verification before a service or frontend tag |
| **Source under test** | Current checkouts of the sibling service, `pkg`, and frontend repositories |
| **Required gate** | Every required Phase A, B, and C row in the [E2E audit](docs/e2e-audit.md) passes; a row marked conditional there is `N/A` when its trigger is absent |
| **Successful outcome** | Evidence recorded and the tested commit set is eligible for tagging |
| **Next environment** | Local Kind, reconciled by Flux after the released image is pinned in homelab |

`local-stack` proves application integration. Kind remains a separate deployment
gate for Kubernetes admission, NetworkPolicy, TLS, CNPG, secrets, ResourceSet,
and Flux behavior.

## Delivery position

```mermaid
flowchart LR
    Worktree["Candidate source<br/>exact commit set"] --> Compose["Docker Compose<br/>build and readiness"]
    Compose --> Audit["Full E2E audit<br/>Phases A + B + C"]
    Audit --> Decision{"Every row passes?"}
    Decision -->|"FAIL: fix and rebuild"| Worktree
    Decision -->|"PASS"| CI["dev build: test, scan,<br/>sign sha-&lt;short&gt; image"]
    CI --> Pin["Pin sha-&lt;short&gt; in<br/>homelab manifests"]
    Pin --> Validate["make validate"]
    Validate --> Kind["make up / make sync<br/>Flux → Kind"]
    Kind --> Verify["Kind E2E audit"]
    Verify --> Tag["Promote dev → main,<br/>tag vX.Y.Z on the same digest"]

    subgraph Legend["Legend"]
        LSource["Source / decision"]
        LLocal["Local verification"]
        LRelease["Immutable release"]
        LPlatform["GitOps / Kind"]
    end

    classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    class Worktree,Decision,LSource external;
    class Compose,Audit,LLocal service;
    class Tag,CI,LRelease worker;
    class Pin,Validate,Kind,Verify,LPlatform platform;
```

Kind runs the `dev` images through explicit `sha-<short>` pins; a push or a
release tag does **not** deploy anything by itself, and image automation is
planned, not active.

## Prerequisites

- Docker with Docker Compose v2. Podman with its compose provider is a supported
  substitute — every command in this document and in the audit is written as
  `docker compose` and works unchanged when podman's socket is exported as
  `DOCKER_HOST`.
- All application repositories checked out beside `homelab/`, including the 10
  service repositories, the two SPAs (`frontend`, `admin-service`), and the
  shared `pkg` repository.
- Enough CPU, memory, and disk to build the full fleet and run its observability
  stack.
- Outbound internet on the first gateway start: Envoy Gateway standalone fetches
  the Envoy binary at runtime and caches it in a named volume.
- `agent-browser` for the mandatory real-browser phase.

Build contexts resolve sibling repositories such as `../../order-service`,
`../../frontend`, and `../../admin-service`. A missing checkout fails before the
application gate starts.

Before a release audit, record the exact candidate commits. If a squash or merge
changes a commit, rerun the audit against the commit that will be tagged.

```bash
for repo in ../../*-service ../../frontend ../../pkg; do
  git -C "$repo" status --short --branch
  git -C "$repo" rev-parse HEAD
done
```

## Quick start

Run from `homelab/local-stack`:

```bash
BUILDX_BUILDER=throttled docker compose up -d --build --wait
docker compose ps
make -C .. e2e GATE=compose      # the k6 assertion layer
```

Build on a CPU-capped buildx builder: ten Go builds in parallel can exhaust the
host's memory, and `COMPOSE_PARALLEL_LIMIT` alone does not prevent it. Create it
once, then `docker update` caps its BuildKit container:

```bash
docker buildx create --name throttled --driver docker-container --bootstrap
docker update --cpus 4 buildx_buildkit_throttled0
```

Each repository builds one image, `local-stack/<repo>:dev`, on the service of the same name; its migrate,
seed, worker and mockpay containers reuse it with `pull_policy: never`, so
starting one of those alone needs a `docker compose build <service>` first.

The first build compiles the complete application fleet and can take several
minutes. `--wait` returns once every container with a healthcheck is `healthy`
and every run-once container has exited `0`. The run-once set is wider than the
migrate and seed jobs: the `*-authz` grant jobs, `temporal-schema`,
`temporal-bootstrap` and `gateway-ready` also exit `0` and gate the containers
behind them. `gateway-ready` stands in for the healthcheck the distroless
`gateway` image cannot run: it exits once the edge serves a public route, and
both SPAs wait for it (see [Gateway](#gateway)). Service healthchecks probe
`/ready`, like the cluster's readiness probe.

Every published port binds `127.0.0.1` only; nothing in the stack is reachable
from the LAN.

This is the **canonical published-port table** — every host port the stack
opens, nothing else in `docs/` repeats it. The first group is what a person
opens; the second is machine surfaces (probed by the audit or by tooling, not
browsed).

| Component | URL | Notes |
|-----------|-----|-------|
| Storefront SPA | http://localhost:3001 | Demo login `alice` / `password123`, by username, against the `duynhlab` realm |
| Backoffice Portal | http://localhost:3009 | The staff SPA (RFC-0023). Operator `duyne` / `p@ss1234` against the **`duynhlab-staff`** realm; a store account cannot sign in here |
| API gateway (Envoy) | http://localhost:8080 | Pass-through edge for the application services; the root path has no route, so `/` answers 404 by design |
| Keycloak | http://localhost:8081 | Two realms: `duynhlab` for customers and `duynhlab-staff` for operators (ADR-050). The origin both SPAs log in against and the `iss` in every token |
| Temporal Web UI | http://localhost:8233 | Order and checkout workflows |
| Grafana | http://localhost:3002 | **Compose diverges from the cluster here (deliberate):** anonymous Admin, no login — the cluster runs staff SSO with anonymous Viewer ([ADR-062](https://knowledge-base.duyne.workers.dev/guides/proposals/adr/ADR-062-staff-groups-sso/)); compose keeps the frictionless gate flow. 18 dashboards in six folders, named as on the cluster: API Gateway (3 vendored Envoy boards + Edge Overview), ClickHouse (6, incl. **Server / Engine**), Business & Product (business, Inventory Service — Stock Authority, Order Saga & Payment — Cutover Baseline), Platform / Infrastructure (Keycloak — Identity, OTel Collector health), Microservices / Golden Signals (2 RED boards), Workflows / Async (Temporal incl. server row); Explore over VictoriaMetrics, VictoriaLogs, VictoriaTraces, ClickHouse, and Pyroscope |
| VictoriaTraces | http://localhost:10428 | Trace storage, Jaeger query API, and vmui |
| VictoriaMetrics | http://localhost:8428 | OTLP/remote-write metrics, PromQL, and vmui |
| VictoriaLogs | http://localhost:9428 | OTLP and container logs with LogsQL — via its own vmui or the Grafana `VictoriaLogs` datasource (plugin installed at container start, needs outbound internet once, like the gateway's Envoy image download) |
| ClickHouse | http://localhost:8123 | SQL over `otel.otel_logs` and `otel.otel_traces`; credentials `default` / `otel` |
| vmagent | http://localhost:8429 | Scrape-target UI + `/api/v1/targets` (audit C20) |
| vmalert | http://localhost:8880 | Ported cluster alert rules; UI + `/api/v1/alerts` (audit C21) |
| Pyroscope | http://localhost:4040 | Continuous profiling |

| Machine surface | Address | Notes |
|-----------------|---------|-------|
| ClickHouse Prometheus | http://localhost:9363/metrics | The engine's own metric families (`ClickHouseMetrics_*`, `ClickHouseProfileEvents_*`, …); scraped in-network by vmagent |
| ClickHouse native protocol | localhost:9000 (TCP) | The collector's `clickhouse` exporter; also `clickhouse-client --port 9000` |
| Temporal frontend gRPC | localhost:7233 (gRPC) | `temporal` CLI from the host; the audit uses `temporal-admintools` instead |
| Temporal server metrics | temporal:8000 (in-network only) | `service_*` / `persistence_*` families via `PROMETHEUS_ENDPOINT`; scraped by vmagent's `temporal` job (audit C10/C20) |
| OTLP HTTP receiver | http://localhost:4318 | Host-side `telemetrygen` smoke tests; the fleet sends in-network |
| Gateway control plane | http://localhost:8099/readyz | Envoy Gateway standalone readiness — the data plane's readiness gate before Phase A |

PostgreSQL, Valkey, the application services, workers, mockpay, and the
collector's gRPC receiver (`:4317`) are internal-only. Reach the application
through the gateway unless an audit step explicitly probes a container.

## Gateway

The edge is **Envoy Gateway in standalone mode** — one container that runs both
the `envoy-gateway` control plane and, as its child process, the Envoy data
plane. It reads the same Gateway API dialect as the cluster edge from
`gateway/eg/`: `GatewayClass`, `Gateway`, `HTTPRoute`, `SecurityPolicy` (edge JWT
+ CORS), `BackendTrafficPolicy` (local rate limit + 10Mi request buffer). Kong and
its bespoke `kong.yml` are gone; there is no second config dialect to keep in
sync any more.

| Aspect | local-stack | Local Kind |
|--------|-------------|------------|
| Control plane | `envoy-gateway server --config-path` reading files | Envoy Gateway controller watching the Kubernetes API |
| Data plane | one Envoy child process in the same container | `EnvoyProxy`-shaped Deployment, 2 replicas |
| Route backends | `Backend` resources with `fqdn` endpoints (Compose DNS) | Kubernetes `Service` references |
| Listener | one plain-HTTP listener on 8000, published as 8080 | HTTPS on 443 with a wildcard certificate, plus a 301 redirect listener |
| Edge JWT | `remoteJWKS` against `http://keycloak:8080/...`, issuer `http://localhost:8081/realms/duynhlab` | `remoteJWKS` against the in-cluster Service, issuer `https://id.duynh.me/realms/duynhlab` |
| Rate limit | 50/s, one window, one in-process bucket | 25/s per replica (~50/s across 2 replicas), one window |

The **one honest divergence** is the backend reference: Compose has no
Kubernetes Services, so HTTPRoutes point at `Backend` resources naming the
compose service (`hostname: cart`, `port: 8080`). Everything else — the route
paths, the JWT provider shape, the policy kinds — is the same YAML the cluster
reconciles.

Two consequences worth knowing before an audit:

- **The gateway container declares no healthcheck.** The upstream image is
  distroless, with no shell and no `wget`/`curl`, so a Compose healthcheck is
  impossible; `frontend` waits on `service_started` and the container only ever
  reports `Up`. Verify the edge yourself with
  `curl -sf http://localhost:8080/product/v1/public/products` before Phase A.
- **A cold start needs outbound internet.** Standalone mode obtains the Envoy
  binary at runtime and caches it in the `envoy-gateway-data` volume, so
  `docker compose down -v` makes the next boot download it again.

Identity is unchanged by the edge swap: the SPA logs in against Keycloak
(`http://localhost:8081`, realm `duynhlab`, keycloak-js PKCE) with the same demo
credentials `alice` / `password123` by username, and both the edge and the
services verify the realm's tokens. For a token in a shell — the audit's Phase A
path — use `scripts/keycloak-token.sh`; the realm's clients have Direct Access
Grants disabled, exactly as in the cluster, so there is no password-grant
shortcut.

## Architecture

The stack mirrors the application, workflow, edge, and telemetry paths needed
for release verification. It intentionally does not reproduce Kubernetes-only
controls.

```mermaid
flowchart LR
    SPA["Storefront SPA<br/>:3001"] --> EDGE["Envoy Gateway standalone<br/>:8080"]
    SPA -->|"login, PKCE<br/>realm duynhlab"| KC["Keycloak :8081<br/>realms duynhlab<br/>+ duynhlab-staff"]
    PORTAL["Backoffice Portal<br/>:3009"] -->|"protected routes only"| EDGE
    PORTAL -->|"login, PKCE<br/>realm duynhlab-staff"| KC
    EDGE -->|"JWKS, edge JWT"| KC
    EDGE --> SVC["10 HTTP services"]
    SVC -->|"verify realm token"| KC
    SVC -->|"gRPC, no edge route"| INV["inventory<br/>gRPC only"]
    SVC -->|"payment provider HTTP"| MP["mockpay<br/>provider stub"]
    MP -->|"signed webhook"| EDGE
    SVC --> PG[("PostgreSQL<br/>13 databases")]
    KC -->|"realm state"| PG
    SVC -->|"product cache"| VALKEY[("Valkey")]
    SVC -->|"order + checkout"| TMP["Temporal server :7233<br/>+ UI :8233"]
    TMP -->|"durable state"| PG
    TMP --> OW["order-worker<br/>checkout-worker"]
    SVC -->|"OTLP/HTTP<br/>traces · metrics · logs"| COL["OTel Collector<br/>:4318 HTTP · :4317 gRPC"]
    MP -->|"OTLP/HTTP"| COL
    EDGE -->|"OTLP/gRPC<br/>root span, 100% sampled"| COL
    TAILED["infra containers<br/>without an OTel SDK"] -->|"container stdout"| VEC["Vector"]
    COL --> VT["VictoriaTraces<br/>:10428"]
    COL -->|"native + span metrics"| VM["VictoriaMetrics<br/>:8428"]
    COL -->|"app logs<br/>(edge access logs dropped)"| VL["VictoriaLogs<br/>:9428"]
    COL -->|"logs incl. edge access logs<br/>+ traces SQL"| CH[("ClickHouse<br/>:8123")]
    VEC -->|"jsonline ingest"| VL
    VMA["vmagent :8429<br/>+ vmalert :8880"] -->|"scrape: clickhouse, collector,<br/>edge ×2, temporal :8000"| VM
    VT --> GRAF["Grafana<br/>:3002"]
    VM --> GRAF
    VL --> GRAF
    CH --> GRAF
    SVC -->|"pprof"| PYRO["Pyroscope<br/>:4040"]
    PYRO --> GRAF

    subgraph Legend["Legend"]
        LEdge["Edge"]
        LService["Service"]
        LWorker["Workflow / worker"]
        LPlatform["Observability platform"]
        LData[("Data store")]
        LExternal["External / provider stub"]
    end

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
    class SPA,PORTAL,EDGE,KC,LEdge edge;
    class SVC,INV,LService service;
    class TMP,OW,LWorker worker;
    class COL,VEC,TAILED,VT,VM,VL,VMA,GRAF,PYRO,LPlatform platform;
    class PG,VALKEY,CH,LData data;
    class MP,LExternal external;
```

For canonical routes, payloads, and service ownership, use
[api](https://knowledge-base.duyne.workers.dev/guides/api/). `local-stack` documentation owns only the
local execution and verification procedure.

## Release gate

The default stack runs analytics-service against a fixture, not CDC:
`analytics-fixture` seeds the `analytics` tables in PeerDB's shape and
`analytics-heartbeat` writes the three source heartbeats; rows A25, B11 and C23
read them. RFC-0030 also has a separate, opt-in [commerce CDC qualification stack](https://knowledge-base.duyne.workers.dev/guides/proposals/rfc/RFC-0030/phase0/) (historical).
Its fixed disposable Compose project and `make e2e-analytics GATE=compose` gate
do not replace the release audit below or qualify CNPG deployment.

Run the [full E2E audit](docs/e2e-audit.md) after the stack is ready. The gate is
mandatory for any change touching a service repository, `pkg`, the frontend,
gateway/edge configuration (`gateway/eg/` here or
`kubernetes/infra/configs/envoy-gateway/` in the cluster), the realm
(`keycloak/duynhlab-realm.json`), or `compose.yaml`.

The audit always includes:

1. **Phase A — API contract:** authentication, edge enforcement, public/private
   routes, the 11-service path, checkout, saga, idempotency, abandonment,
   cancellation unwind, and Temporal durability across a server restart. Every
   `temporal ...` command in the audit runs inside `temporal-admintools`, because
   the `temporalio/server` image ships no client binary.
2. **Phase B — real browser:** UI login, single-flight silent refresh, and
   server-side logout.
3. **Phase C — telemetry:** collector health, business counters, DB metrics,
   dashboards, traces, and ClickHouse ingestion.

Every required row must pass. One row is conditional — the Worker Deployment
Versioning drill, which applies when a change touches versioning, the saga's
activity set, or the rollout runbook — and is recorded `N/A` when its trigger is
absent. Record the evidence table and tested commit SHAs before declaring the
candidate eligible for Kind; with the Kind audit it is eligible for promotion
and a tag. A failed row is never a partial pass.

## Promote a passing candidate to Kind

The candidate is a set of commits on the application repositories' `dev`
branches. Kind runs the images `dev` built; the release tag comes after Kind
passes too
([Branching and release](https://knowledge-base.duyne.workers.dev/guides/platform/ci-cd/branching-and-release/#cut-a-release)).

1. Confirm the `dev` commits you will pin are exactly the commits recorded in
   the audit evidence. If one differs, rerun the full audit on the new set.
2. Wait for each `dev` build to finish and sign the image.
3. Read each candidate's `sha-<short>` image tag from the `build` job summary of
   its `dev` push. Never pin `latest` or the floating `X.Y` alias.
4. Update the explicit pin in homelab. Service API pins live in
   `kubernetes/apps/services/<service>.yaml`. Keep `checkout-worker` aligned
   with checkout and `mockpay` aligned with payment; frontend has its own pin.
   Both Temporal workers are one file each under the Temporal Worker Controller
   (ADR-054 for `order-worker`, ADR-064 for `checkout-worker`): a release edits
   the image tag line and nothing else, and the controller derives the Build ID,
   creates the new Worker Deployment Version, moves Current per `spec.rollout`
   and deletes the drained one. The ADR-030 procedure this step used to
   describe — a new versioned manifest per build, deployed side by side and
   activated by a Job — retired with those ADRs; there is no file per build any
   more.
5. Validate and reconcile the local Kind environment:

   ```bash
   make validate
   make up       # create/bootstrap Kind when it is not running
   # or: make sync  # publish and reconcile manifests on an existing cluster
   make flux-status
   ```

6. Verify the affected HelmRelease, pod rollout, and exact running image. A Kind
   failure blocks the homelab PR even though the source candidate passed
   `local-stack`.
7. Run the [Kind E2E audit](https://knowledge-base.duyne.workers.dev/guides/platform/kind-e2e-audit/) on the pinned
   set. Both audits `ELIGIBLE` is what lets the `dev` commits be promoted and
   tagged.

See [Application Delivery — Run dev images on
Kind](https://knowledge-base.duyne.workers.dev/guides/platform/application-delivery/#run-dev-images-on-kind)
for the authoritative manifest and Flux procedure. Promotion to `main` and the
release tag, which adds `X.Y.Z` to the same digest, are in
[Branching and release](https://knowledge-base.duyne.workers.dev/guides/platform/ci-cd/branching-and-release/).

## Operations

### Inspect and rebuild

```bash
docker compose ps
docker compose logs --since 10m <service>
docker compose up -d --build <service>
docker compose up -d --build gateway frontend
```

Rebuilding one service is useful while fixing a failure, but the final release
decision always comes from a fresh full-stack audit.

### Stop or reset

```bash
docker compose down       # stop containers and keep named volumes
docker compose down -v    # delete local data for a clean audit baseline
```

Named volumes contain only telemetry, the Envoy binary cache and Grafana's
plugins. PostgreSQL has no volume, so a plain `docker compose down` already
drops application and Temporal state while telemetry survives; `down -v` resets
both. Reset before the release audit when earlier exploratory traffic would make
counters or state ambiguous.

## Environment differences

| Concern | local-stack | Local Kind |
|---------|-------------|------------|
| Runtime | Docker Compose | Kubernetes + Flux Operator |
| Application image | Built from sibling source checkout | Released semver image pinned in manifests |
| Database | One PostgreSQL 18.6 container on Debian trixie (glibc, the CNPG image's libc) initialised with locale `C` like the CNPG clusters, 13 databases (including Keycloak's and Temporal's two). All ten services use the owner/migrator/runtime split (the order and checkout workers share their service's runtime login); Keycloak and Temporal keep one role each. Log lines carry `user@db app=<application_name> client=<host>`, with connection and disconnection logging on | CloudNativePG clusters and poolers, with the same role split per service; CNPG logs the same identity as JSON `record` fields |
| Database TLS | None (`DB_SSLMODE=disable`) | `require` on every `migrate` container and on payment; verify-full is planned under RFC-0029 |
| Database client name | `PGAPPNAME` per service, `-migrate`, `-seed`, `db-authz` (audit A24) | The same names from the domain ResourceSets and workers; platform consumers follow later |
| Temporal | `temporalio/server` on that PostgreSQL, all roles in one container, `numHistoryShards: 4` | Official Helm chart, four role Deployments, `numHistoryShards: 512` |
| Secrets | Inline development values | OpenBAO + External Secrets Operator |
| Network controls | Single Compose network | NetworkPolicy + Gateway route boundaries |
| Admission | None | Kyverno and PSS policies |
| TLS | Plain HTTP on localhost | Gateway TLS termination using the local `homelab-ca` issuer |
| Edge | Envoy Gateway standalone, one container, file-driven | Envoy Gateway controller + `EnvoyProxy` Deployment reconciled by Flux |
| Telemetry | Local single-node backends; the edge samples every request (100%) and its access log is unfiltered, so a failed audit row is diagnosable | Cluster observability controllers and CRs; the edge samples 50% in the cluster baseline and a CEL filter drops successful probe access logs at source |

Passing one environment never implies that the other environment passes.

## References

- [E2E release audit](docs/e2e-audit.md)
- [Application delivery](https://knowledge-base.duyne.workers.dev/guides/platform/application-delivery/)
- [Platform setup](https://knowledge-base.duyne.workers.dev/guides/platform/setup/)
- [Canonical API contracts](https://knowledge-base.duyne.workers.dev/guides/api/)
- [Observability](https://knowledge-base.duyne.workers.dev/guides/observability/)
- [agent-browser CLI](https://github.com/vercel-labs/agent-browser)
