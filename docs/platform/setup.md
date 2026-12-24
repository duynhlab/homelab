---
summary: "Bring the platform up with GitOps on the Flux Operator."
---

# Platform setup

Comprehensive guide to deploying the microservices platform using **GitOps**, **Flux Operator**, and **Kustomize** on Kind (Kubernetes in Docker).

---

## Command Reference

### Quick Start (Makefile)

- **Bootstrap Environment**: `make up` (cluster-up + flux-push + flux-up — the OCI registry is pushed **before** the Flux bootstrap so the first reconcile finds the manifests)
- **Synchronize Changes**: `make sync` (flux-push + flux-sync)
- **Tear Down Environment**: `make down` (cluster-down)
- **Validate Manifests**: `make validate`

### Detailed Commands (Makefile)

- **Cluster Management**: `make cluster-up`, `make cluster-down`, `make hosts`, `make seed`
- **Flux Operations**: `make flux-up`, `make flux-push`, `make flux-sync`, `make flux-status`, `make flux-logs`
- **Audit sweeps**: `make db-isolation`, `make edge-isolation` (`ARGS=--live`)
- **OpenTofu (Flux bootstrap)**: `make tf-init`, `make tf-plan`, `make tf-apply`, `make tf-destroy`
- **Utilities**: `make prereqs`, `make help`

---

## Workspace Configuration (Polyrepo)

Since the project utilizes a polyrepo architecture, you must clone all component repositories to facilitate local development.

### 1. Initialize Workspace Directory

```bash
mkdir -p ~/Working/duynhlab
cd ~/Working/duynhlab
```

### 2. Clone Repositories

Execute the following script to clone all required components:

```bash
# Infrastructure Repositories
git clone https://github.com/duynhlab/homelab.git
git clone https://github.com/duynhlab/gha-workflows.git
git clone https://github.com/duynhlab/pkg.git

# Microservices Repositories
for service in user product inventory cart order review notification shipping payment checkout; do
  git clone https://github.com/duynhlab/${service}-service.git
done

# Frontend and Backoffice portal (local-stack builds both from ../../<repo>)
git clone https://github.com/duynhlab/frontend.git
git clone https://github.com/duynhlab/admin-service.git
git clone https://github.com/duynhlab/helm-charts.git
```

This creates a structured local environment with all necessary source code.

---

## Deployment Workflow

### Prerequisites

Before the first `make up`, one host-side prerequisite must be in place:

1. **`/etc/hosts` entries for `*.duynh.me`** — the Envoy Gateway edge Service is a NodePort and Kind maps host ports 80/443. Use the helper:
   ```bash
   make hosts               # sudo scripts/setup-hosts.sh — adds the marker block
   make hosts ARGS=remove   # cleans it up
   ```

   **Fallback: port-forward.** Every UI has an HTTPRoute, so the hosts file is
   the whole access story; `kubectl port-forward` covers the three cases it does
   not:
   ```bash
   # No hosts file or no 80/443 mapping: forward the edge itself. The Host
   # header must still be a *.duynh.me name — localhost:PORT never matched a route.
   EDGE=$(kubectl -n envoy-gateway get svc -l gateway.envoyproxy.io/owning-gateway-name=platform -o name | head -1)
   kubectl -n envoy-gateway port-forward "$EDGE" 8443:443 &
   curl -k --resolve grafana.duynh.me:8443:127.0.0.1 https://grafana.duynh.me:8443/api/health

   # Past the gateway (no CIDR SecurityPolicy, no TLS): any Service directly.
   kubectl -n frontend port-forward svc/frontend 3001:80

   # The RustFS S3 API. Only the console has a route (source.duynh.me);
   # every in-cluster S3 client uses the Service DNS, so :9000 stays off the edge.
   kubectl -n rustfs port-forward svc/rustfs-svc 9000:9000
   ```

2. **Podman instead of Docker (macOS)** — `kind-up.sh` speaks the Docker CLI, so
   point it at the podman socket. Two kernel settings inside the podman machine
   are load-bearing; both were found the hard way on the 2026-08-20 bring-up:
   ```bash
   export DOCKER_HOST="unix://$(podman machine inspect --format '{{.ConnectionInfo.PodmanSocket.Path}}')"
   # kind-up.sh maps container 30080/30443 -> host 80/443; rootless podman
   # refuses privileged ports, failing at "Preparing nodes" with
   # "rootlessport cannot expose privileged port 80".
   podman machine ssh 'sudo sysctl -w net.ipv4.ip_unprivileged_port_start=80'
   # Each container claims a session keyring and the default quota is 200 keys
   # per user, which the full platform exhausts: CNPG's postgres container
   # crash-loops with exit 128 and "unable to join session keyring:
   # disk quota exceeded" — a runtime error, not a Postgres or manifest fault.
   podman machine ssh 'sudo sysctl -w kernel.keys.maxkeys=20000 kernel.keys.maxbytes=4000000'
   ```
   `DOCKER_HOST` is enough — do **not** set `KIND_EXPERIMENTAL_PROVIDER=podman`.
   With the socket exported, kind's Docker provider drives podman's
   Docker-compatible API, and the 2026-09-01 rebuild (`make down && make up`,
   full platform) ran clean without the variable. It is also worth knowing that
   the machine must be **rootful** (`podman machine inspect --format
   '{{.Rootful}}'`), which is what actually makes the privileged-port mapping
   possible.

   Neither sysctl survives a `podman machine stop` — after a restart
   `kernel.keys.maxkeys` is back to 200, the exact value that crash-loops CNPG,
   so re-apply both before bringing a cluster up. Persist them in the VM's
   `/etc/sysctl.conf` if you do this often.

   **Check VM disk before a rebuild.** A full bring-up on a near-full machine
   fails in ways that name the wrong culprit — RBAC `Forbidden`, API `EOF`,
   Flux dependencies stalling — none of which mention disk, and `kubectl` cannot
   see the host filesystem. On 2026-09-01 the machine was at 94 % (6.2 G free)
   with 36 GB of unused images; `podman image prune -a -f` took it to 26 %.
   ```bash
   podman machine ssh 'df -h /'
   podman system df          # RECLAIMABLE column
   ```

On **local Kind** that is enough: `envoy-gateway-config.yaml` in the `clusters/local` overlay patches the `platform-edge-tls` Certificate to the self-signed **`homelab-ca`** issuer, so the edge terminates HTTPS with a self-signed wildcard (expect a browser warning unless `homelab-ca` is trusted). **No Cloudflare token or Let's Encrypt is needed locally.**

**Prod only — Cloudflare API token in OpenBAO:** on prod the `letsencrypt-prod` ClusterIssuer uses Cloudflare DNS-01 to issue a publicly-trusted wildcard `*.duynh.me` cert. That token is **bootstrap-only** (not in Git) and must be re-seeded after every fresh cluster:
   ```bash
   ROOT=$(kubectl get secret -n openbao openbao-init-keys -o jsonpath='{.data.root_token}' | base64 -d)
   kubectl exec -n openbao openbao-0 -- sh -c \
     "BAO_TOKEN=$ROOT bao kv put secret/local/infra/cloudflare/api-token api_token=cfut_..."
   flux reconcile ks secrets-local --with-source
   flux reconcile ks cert-manager-local --with-source
   ```
   ESO syncs the token to `Secret/cloudflare-api-token` in the `cert-manager` namespace via `kubernetes/infra/configs/secrets/cluster-external-secrets/cloudflare.yaml`. Without it, the `letsencrypt-*` issuers stay NotReady on prod — but this is **not** a local bring-up blocker (`homelab-ca` issues `platform-edge-tls` locally).

---

**On a ZFS Docker root** (this repo's main dev host) two host traps break a
bring-up before any manifest is involved:

- kubelet 1.36/1.37 crash-loops with `failed to get rootfs info` on ZFS
  (kind#4229), so `scripts/kind-up.sh` pins `kindest/node:v1.35.8`. Keep that
  pin until cAdvisor ships the fix ([RFC-0032](../proposals/rfc/RFC-0032/README.md)).
- An uncapped ZFS ARC can hold ~11 GB and push the host into swap mid-bring-up.
  Check `/sys/module/zfs/parameters/zfs_arc_max` first; a 4 GB cap
  (`options zfs zfs_arc_max=4294967296` in `/etc/modprobe.d/zfs.conf`) left
  ~20 GB free for Kind (measured 2026-10-18). Setting it needs root.

### Step 1: Provision Kind Cluster

```bash
make cluster-up
```

**Actions Performed:**
- Initializes a local OCI registry (`localhost:5050`).
- Provisions a 4-node Kubernetes cluster named `homelab`.
- Establishes network connectivity between the registry and the Kind cluster.

**Verification:**
```bash
kubectl cluster-info
kubectl get nodes
docker ps | grep homelab-registry
```

---

### Step 2: Publish Manifests to the OCI Registry

```bash
make flux-push
```

**Actions Performed:**
- Publishes three OCI artifacts to the local registry:
  - `flux-cluster-sync:local` (Source: `kubernetes/clusters/local/`)
  - `flux-infra-sync:local` (Source: `kubernetes/infra/`)
  - `flux-apps-sync:local` (Source: `kubernetes/apps/`)

**Verification:**
```bash
docker ps | grep homelab-registry   # registry serving the pushed artifacts
```

> **Merging is not deploying.** Flux serves the artifacts this step builds
> from your **working tree**, not from `main`. A merged PR reaches the cluster
> only after `make flux-push` (or `make sync`) from a tree that contains it, and
> uncommitted edits ship too. Confirm a change landed by reading the live
> object back, not by the merge.

---

### Step 3: Bootstrap Flux Operator

```bash
make flux-up
```

**Actions Performed:**
- Runs `tofu init` + `tofu apply` in `terraform/` (the
  `controlplaneio-fluxcd/flux-operator-bootstrap` module).
- A bootstrap `Job` installs the Flux Operator and applies the `FluxInstance`
  from `kubernetes/clusters/local/flux-system/instance.yaml`.
- Flux then adopts those resources and reconciles steady-state.
- Awaits readiness of the `FluxInstance` / Flux controllers.
- Flux then reconciles the pushed artifacts in dependency order:
  - **Phase 1: Foundation** — `controllers-local`: namespaces + operators (cert-manager, CNPG, VictoriaMetrics/Grafana operators, OpenBAO + ESO, Kyverno, ClickHouse operator).
  - **Phase 2: Security & configs** — `secrets-local` (bootstrap Job + ClusterSecretStore + ExternalSecrets), `cert-manager-local`, `monitoring-local` (observability configs + Sloth SLO CRs).
  - **Phase 3: Platform services** — Envoy Gateway, Keycloak, Valkey, RustFS, tracing/profiling, ClickHouse, databases, Temporal.
  - **Phase 4: Applications** — `apps-local`: ResourceSets + standalone workloads (`order-worker` and `checkout-worker` — each a `WorkerDeployment` on the cluster-wide `ClusterConnection` `temporal-mop` — plus `mockpay`).

> OpenTofu owns only the ephemeral bootstrap mechanism; re-running `make flux-up`
> with unchanged manifests is a no-op (`make tf-plan` shows zero diff). See
> [`terraform/README.md`](../../terraform/README.md).

**Verification:**
```bash
kubectl get pods -n flux-system
make flux-status
flux get kustomizations --watch
```

**Estimated Duration:** 5-10 minutes.

---

### Step 4: Validate Deployment

```bash
make flux-status
```

**Resource Inspection:**
```bash
# Verify ResourceSet Status
kubectl get resourcesets -A

# Inspect auto-generated HelmReleases
kubectl get helmrelease -A

# Verify SLO configuration
kubectl get prometheusservicelevel -n monitoring
```

**Expected State:**
- Namespaces for every domain provisioned (user, product, **inventory**, cart, **checkout**, order, review, notification, shipping, payment, frontend, **backoffice**, **identity**, **platform**, **cache-system**, **rustfs**, envoy-gateway, cert-manager, openbao, external-secrets-system, monitoring, cloudnative-pg, database, kyverno, **policy-reporter**, **temporal**, **keda** — source of truth: `kubernetes/infra/controllers/namespaces.yaml`; `flux-system` is created by the bootstrap).
- 7 ResourceSets (`rs-identity`, `rs-catalog`, `rs-checkout`, `rs-fulfillment`, `rs-comms`, `rs-frontend`, `rs-backoffice`) successfully reconciled.
- HelmReleases for the **10 microservices** + frontend + back-office portal, plus **`mockpay`** (in the `payment` namespace), in `Ready` state. Also in `temporal`: **`temporal-worker-controller-crds`** then **`temporal-worker-controller`** (ADR-054).
- In `order`: a **`WorkerDeployment`** (`order-fulfillment`) — *not* a HelmRelease — on the cluster-scoped **`ClusterConnection`** `temporal-mop` (`kubectl get clusterconnection`). `kubectl -n order get wd order-fulfillment` must show `CURRENT` populated. `checkout` carries the same for `checkout-worker` (`checkout-abandon`, ADR-064).
- 3 CloudNativePG clusters (`platform-db`, `product-db`, `product-db-replica`) operational.
- ClusterIssuers `selfsigned-bootstrap`, `homelab-ca`, `letsencrypt-staging`, `letsencrypt-prod` Ready; `platform-edge-tls` Certificate Ready — signed by `homelab-ca` on local Kind (`letsencrypt-prod` on prod).

> **`make up` needs no worker step.** This used to be the one thing it did not do:
> a fresh cluster had a fresh Temporal database, so `order-fulfillment` had no
> Current version, new workflows targeted *unversioned* workers of which there
> were none, and every order sat `pending` with the pod `Ready` and nothing
> logged. The fix was a hand-run Job, on **every** bring-up.
>
> Since [ADR-054](../proposals/adr/ADR-054-temporal-worker-controller/) the
> Temporal Worker Controller registers the version and sets Current itself, so
> activation is desired state reconciled from git. **Do not run an activation
> Job** — the CronJob is deleted, and a hand-run `set-current-version` now
> competes with the controller rather than helping it.
>
> Verify instead:
>
> ```bash
> kubectl -n order get wd order-fulfillment
> #   NAME               CURRENT     TARGET      RAMP %
> #   order-fulfillment  <build id>  <build id>   (empty once settled)
> ```
>
> `CURRENT` populated with no human step is the whole point, and it is what audit
> row [K1.7](kind-e2e-audit.md#k1--bring-up) now proves. If it is empty, suspect
> the controller or the `ClusterConnection` before the saga —
> [`OrderSagaNotCompleting`](../observability/runbooks/microservices/OrderSagaNotCompleting.md).

---

## Accessing Services

All user-facing endpoints go through the Envoy Gateway edge on `*.duynh.me` (on local Kind, terminated with the self-signed `homelab-ca` wildcard — expect a browser warning; prod uses the Let's Encrypt wildcard). Make sure `scripts/setup-hosts.sh` has been run.

| Service | URL | Credentials |
|---------|-----|-------------|
| Frontend (React SPA) | https://local.duynh.me | alice / password123 (Keycloak login) |
| Back-office portal | https://backoffice.duynh.me | duyne / p@ss1234 (`duynhlab-staff` realm, dev-only placeholder) |
| API Gateway | https://gateway.duynh.me | Keycloak realm token — `local-stack/scripts/keycloak-token.sh` or sign in through the SPA |
| Keycloak (issuer) | https://id.duynh.me | realm `duynhlab` — demo users below |
| Temporal UI | https://temporal.duynh.me | - |
| Grafana | https://grafana.duynh.me | **Sign in with Keycloak** — `duyne` / `p@ss1234` (staff realm; `infra-team`→Admin, ADR-062). Anonymous = read-only Viewer; user/password form hidden |
| VictoriaMetrics UI | https://vmui.duynh.me | - |
| VictoriaTraces UI | https://victoriatraces.duynh.me | - |
| VictoriaLogs UI | https://logs.duynh.me | - |
| Flux UI | https://ui.duynh.me | Keycloak SSO (`duynhlab-staff`; infra-team → flux-web-admin, sre/dev-team → flux-web-user) |
| OpenBAO UI | https://openbao.duynh.me | Method **OIDC** → Keycloak `duyne` / `p@ss1234` (policy `infra-team` via group, ADR-062); CLI: `bao login -method=oidc` |

This table is a selection — the full host inventory (17 hostnames, one per HTTPRoute the envoy-gateway kustomization enables) lives in `scripts/setup-hosts.sh`; the per-host HTTPRoutes live in `kubernetes/infra/configs/envoy-gateway/routes/` (edge guide: [envoy-gateway.md](./envoy-gateway.md)).

---

## Seed Data & Demo Accounts

### Service seed commands and demo data

Demo data is not part of the schema. Each service has a `seed` subcommand
that runs its embedded `db/seed/sql/*.up.sql` against its database and refuses
to run when `ENV=production`. Nothing runs it automatically on the cluster:

- **local-stack** runs eight one-shot `seed` services (`command: ["seed"]` in
  `compose.yaml`).
- **Kind** has none, because a seed is a one-time act rather than desired
  state. Run `make seed` once after `make up` (`scripts/kind-seed.sh`, which
  refuses any non-`kind-*` context). Without it, checkout confirm fails closed
  with 503 for lack of product and inventory rows.

### Demo Users

5 test users are available for authentication:

| User | Email | Password | Purpose |
|------|-------|----------|---------|
| Alice Johnson | `alice@example.com` | `password123` | Active shopper (2 orders, cart items) |
| Bob Smith | `bob@example.com` | `password123` | Cart only, no orders yet |
| Carol White | `carol@example.com` | `password123` | Frequent reviewer |
| David Brown | `david@example.com` | `password123` | Recent order with tracking |
| Eve Davis | `eve@example.com` | `password123` | Inactive user |

**Login** (binds `username`, not `email`): identity is the realm's job — the SPA
redirects to Keycloak (`https://id.duynh.me`, realm `duynhlab`) and there is no
password-grant endpoint to curl, because Direct Access Grants are disabled on the
realm's clients. Sign in through the SPA, or mint a token headlessly with the
Authorization Code + PKCE helper (the same one the local release audit uses):

```bash
KC_URL=https://id.duynh.me USERNAME=alice PASSWORD=password123 \
  ./local-stack/scripts/keycloak-token.sh
```

> On Kind this flow is a row of the cluster gate (K4.5), which has passed end to
> end since the RFC-0024 bring-up — see
> [kind-e2e-audit.md § Kind audit history](kind-e2e-audit.md#kind-audit-history). On
> local-stack the same flow is verified end to end (`KC_URL` defaults to
> `http://localhost:8081`).

### Seeded Data Summary

| Service | Table | Records | Description |
|---------|-------|---------|-------------|
| **Product** | `products` | 8 | Electronics, peripherals, accessories |
| **Product** | `categories` | 4 | Electronics, Computers, Accessories, Peripherals |
| **Identity** | Keycloak realm import | 5 | Demo users, fixed UUIDs `a11ce000-0000-4000-8000-00000000000N` (ADR-042) |
| **User** | `user_profiles` | 5 | Complete profiles with addresses |
| **Cart** | `cart_items` | 5 | Alice (3 items), Bob (2 items) |
| **Order** | `orders` | 5 | Mix of pending/completed/shipped |
| **Order** | `order_items` | 8 | Order line items |
| **Review** | `reviews` | 12 | Product reviews (3-5 stars) |
| **Notification** | `notifications` | 8 | Order/shipping/promo notifications |
| **Shipping** | `shipments` | 3 | USPS, FedEx, UPS tracking |

### Data Relationships

Cross-service references use fixed IDs for consistency:

```mermaid
flowchart TD
    RealmUsers["Keycloak duynhlab realm<br/>(5 demo users, sub = a11ce000-0000-4000-8000-00000000000N)"]
    ProductProducts["product.products (IDs: 1-8)"]

    UserProfiles["user.user_profiles"]
    CartItems["cart.cart_items"]
    Orders["order.orders"]
    Reviews["review.reviews"]
    Notifications["notification.notifications"]

    OrderItems["order.order_items"]
    Shipments["shipping.shipments"]

    %% Top-down: sources -> consumers (services store the realm sub as string user_id)
    RealmUsers -->|user_id = sub| UserProfiles
    RealmUsers -->|user_id = sub| CartItems
    RealmUsers -->|user_id = sub| Orders
    RealmUsers -->|user_id = sub| Reviews
    RealmUsers -->|user_id = sub| Notifications

    ProductProducts -->|product_id| CartItems
    ProductProducts -->|product_id| Reviews
    ProductProducts -->|product_id| OrderItems

    %% Orders -> downstream relations
    Orders -->|order_id| OrderItems
    Orders -->|order_id| Shipments
```

### Example Seeded Products

| ID | Name | Price | Category | Stock |
|----|------|-------|----------|-------|
| 1 | Wireless Mouse | $29.99 | Electronics | 50 |
| 2 | Mechanical Keyboard | $79.99 | Peripherals | 30 |
| 3 | USB-C Hub | $39.99 | Computers | 25 |
| 4 | Laptop Stand | $44.99 | Accessories | 40 |
| 5 | Webcam HD | $59.99 | Electronics | 20 |
| 6 | Monitor 24" | $149.99 | Electronics | 15 |
| 7 | Gaming Headset | $89.99 | Accessories | 35 |
| 8 | External SSD 1TB | $99.99 | Computers | 18 |

### Alice's Cart (Example)

```json
{
  "user_id": "a11ce000-0000-4000-8000-000000000001",
  "items": [
    {"product_id": 1, "product_name": "Wireless Mouse", "quantity": 2, "price": 29.99},
    {"product_id": 2, "product_name": "Mechanical Keyboard", "quantity": 1, "price": 79.99},
    {"product_id": 5, "product_name": "Webcam HD", "quantity": 1, "price": 59.99}
  ],
  "subtotal": 169.97,
  "shipping": 5.00,
  "total": 174.97
}
```

### Idempotency

Every seed statement uses `ON CONFLICT DO NOTHING`, so re-running
`make seed` (or a local-stack seed service) never inserts a row twice. The
same rule means a seed cannot top stock back up after load runs consume it:
use `make e2e-restock` for that.

### Environment Configuration

The `seed` subcommand refuses `ENV=production` ("seed refused in production —
demo data is dev-only"). The cluster runs services with `ENV=production`, so
`scripts/kind-seed.sh` sets `ENV=development` on its one-off Jobs; its Kind-only
context guard is what keeps that override off a real cluster.

### Migration Files

Schema and seed live apart in each service:

```text
{service}-service/db/
├── migrations/sql/000001_init_schema.up.sql   # schema, applied by `migrate`
└── seed/sql/000001_seed_*.up.sql              # demo data, applied by `seed`
```

The seed does not use golang-migrate, so it never touches the
`schema_migrations` version table.

### Verification

```bash
# Check products (Kind edge; on local-stack use http://localhost:8080)
curl -k https://gateway.duynh.me/product/v1/public/products

# Mint Alice's realm token (Authorization Code + PKCE — no password grant exists)
TOKEN=$(KC_URL=https://id.duynh.me USERNAME=alice PASSWORD=password123 \
  ./local-stack/scripts/keycloak-token.sh)

# Check Alice's cart
curl -k https://gateway.duynh.me/cart/v1/private/cart \
  -H "Authorization: Bearer $TOKEN"

# Check Alice's orders
curl -k https://gateway.duynh.me/order/v1/private/orders \
  -H "Authorization: Bearer $TOKEN"
```

`-k` because local Kind terminates TLS with the self-signed `homelab-ca`
wildcard; drop it once `homelab-ca` is trusted, and on prod.


---

## Project Architecture

```text
homelab/
├── kubernetes/
│   ├── infra/                          # Core infrastructure definitions
│   │   ├── controllers/                # Operators and CRD definitions (Flux wave 1)
│   │   │   ├── namespaces.yaml         # Cluster-wide namespace definitions
│   │   │   ├── metrics/                # VictoriaMetrics + Grafana + Sloth operators
│   │   │   ├── logging/                # Vector DaemonSet HelmRelease (VictoriaLogs comes from the VM operator)
│   │   │   ├── databases/              # CloudNativePG operator
│   │   │   ├── secrets/                # OpenBAO + External Secrets Operator HelmReleases
│   │   │   ├── cert-manager/
│   │   │   ├── clickhouse-operator/    # Altinity ClickHouse operator (CRDs)
│   │   │   ├── temporal/               # Temporal server + Worker Controller HelmReleases
│   │   │   └── kyverno/
│   │   │   # tracing/, profiling/, caching/, storage/, gateway-api-crds/, envoy-gateway/, keycloak/, keda/, policy-reporter/, mcp/ — separate Flux Kustomizations
│   │   ├── configs/                    # Component instances and configurations
│   │   │   ├── observability/          # Metrics, logging, tracing, Grafana, Sloth SLO CRs
│   │   │   ├── databases/              # PostgreSQL clusters and PgDog poolers
│   │   │   ├── secrets/                # Bootstrap Job, ClusterSecretStore, ExternalSecrets
│   │   │   ├── cert-manager/           # ClusterIssuers
│   │   │   ├── clickhouse/             # ClickHouseInstallation CR (operator lives in controllers/)
│   │   │   └── envoy-gateway/          # Gateway, HTTPRoutes, policies, platform-edge-tls Certificate
│   │   └── kustomization.yaml
│   ├── apps/                           # Application definitions (Hybrid ResourceSet)
│   │   ├── domains/                    # Domain ResourceSets (template + inputsFrom selector)
│   │   │   ├── identity-rs.yaml        # rs-identity: user
│   │   │   ├── catalog-rs.yaml         # rs-catalog: product, review
│   │   │   ├── checkout-rs.yaml        # rs-checkout: cart, checkout, order, payment
│   │   │   ├── fulfillment-rs.yaml     # rs-fulfillment: inventory
│   │   │   └── comms-rs.yaml           # rs-comms: notification, shipping
│   │   ├── services/                   # Per-service InputProviders (Static)
│   │   │   ├── user.yaml               # domain=identity
│   │   │   ├── product.yaml            # domain=catalog
│   │   │   ├── review.yaml             # domain=catalog
│   │   │   ├── cart.yaml               # domain=checkout
│   │   │   ├── checkout.yaml           # domain=checkout
│   │   │   ├── order.yaml              # domain=checkout
│   │   │   ├── payment.yaml            # domain=checkout
│   │   │   ├── inventory.yaml          # domain=fulfillment
│   │   │   ├── notification.yaml       # domain=comms
│   │   │   └── shipping.yaml           # domain=comms
│   │   ├── mockpay.yaml                # mockpay HelmRelease (payment ns)
│   │   ├── order-worker.yaml          # WorkerDeployment (order ns) — ONE file
│   │   │                                # forever; the controller creates one Deployment
│   │   │                                # per derived build id (ADR-054)
│   │   ├── checkout-worker.yaml        # WorkerDeployment checkout-abandon (checkout ns)
│   │   ├── order-fulfillment-scaler.yaml / checkout-abandon-scaler.yaml  # WorkerResourceTemplates → KEDA ScaledObject per version (ADR-055)
│   │   ├── frontend-rs.yaml            # rs-frontend (standalone, namespace: frontend)
│   │   └── backoffice-rs.yaml          # rs-backoffice (back-office portal, namespace: backoffice)
│   └── clusters/                       # Environment-specific Flux configurations
│       └── local/                      # Kind local environment (32 Kustomization CRs declared — see kustomization.yaml; mcp commented out so 31 apply, and a cluster shows 32 incl. flux-system)
│           ├── flux-system/            # Bootstrap FluxInstance resource
│           ├── sources/                # OCI and Helm source definitions
│           ├── controllers.yaml        # Operator orchestration
│           ├── secrets.yaml            # Secrets bootstrap configs
│           ├── openbao-oidc-config.yaml # OpenBAO staff OIDC configurator (ADR-062)
│           ├── cert-manager-config.yaml / cnpg-barman-plugin.yaml / pgroles-operator.yaml
│           ├── gateway-api-crds.yaml / envoy-gateway.yaml / envoy-gateway-config.yaml
│           ├── flux-web.yaml / keycloak.yaml
│           ├── caching.yaml / storage.yaml
│           ├── clickhouse-keeper.yaml / clickhouse.yaml / clickhouse-schema.yaml
│           ├── tracing.yaml / profiling.yaml
│           ├── databases.yaml / databases-cnpg-dr.yaml
│           ├── monitoring.yaml / grafana-dashboards-as-code-folders.yaml / grafana-dashboards-as-code-dashboards.yaml
│           ├── kyverno.yaml / policy-reporter.yaml / network-policies.yaml
│           ├── mcp.yaml (commented out) / keda.yaml / temporal.yaml / temporal-config.yaml / cdc.yaml / apps.yaml
│           └── kustomization.yaml
├── Makefile                            # Centralized automation entrypoint
└── scripts/                            # Implementation logic for automation tasks
```

**Dependency Graph:**
1. `controllers-local`: Provisions namespaces and operators (cert-manager, CNPG, VictoriaMetrics/Grafana/Sloth, OpenBAO + ESO **HelmReleases**, Kyverno, ClickHouse operator). The Temporal operator was retired (ADR-030) — Temporal now ships as a HelmRelease in `temporal-local`. **Does not** install the edge or Tempo/Pyroscope (those are separate Kustomizations to avoid deadlocks).
2. `secrets-local`: Applies `./configs/secrets` — OpenBAO bootstrap Job, ClusterSecretStore, ExternalSecrets (depends on `controllers-local` for the OpenBAO/ESO operators).
3. `cert-manager-local`: ClusterIssuers (`selfsigned-bootstrap`, `homelab-ca`, `letsencrypt-staging`, `letsencrypt-prod`), trust-manager Bundle (depends on `controllers-local`, `secrets-local` — needs the synced `cloudflare-api-token` Secret on prod).
3a. `keycloak-local`: the `duynhlab` realm — Keycloak on `platform-db` with the deterministic realm import (depends on `controllers-local`, `databases-local`, `secrets-local`, `monitoring-local` — the keycloak scrape needs the ServiceMonitor CRD).
4. `gateway-api-crds-local`: Gateway API CRDs chart (depends on `controllers-local`).
5. `envoy-gateway-local`: the Envoy Gateway controller (depends on `gateway-api-crds-local`, `cert-manager-local`).
5a. `envoy-gateway-config-local`: GatewayClass + Gateway + HTTPRoutes + SecurityPolicies + BackendTrafficPolicies + the `platform-edge-tls` Certificate, with the local `homelab-ca` issuer patch (depends on `envoy-gateway-local`, `cert-manager-local`, `keycloak-local` — the JWT SecurityPolicy's `remoteJWKS` endpoint must resolve). Also carries the ADR-062 issuer hairpin: the stable `edge` Service and the CoreDNS rewrite that resolves `id.duynh.me` onto it in-cluster.
5b. `openbao-oidc-config-local`: the OpenBAO staff-OIDC configurator Job (ADR-062) — writes `auth/oidc/config` + the team external groups via the `oidc-configurator` k8s-auth role, no root token. Depends on `secrets-local` (role + KV client secret) and `envoy-gateway-config-local` (the discovery fetch hairpins `id.duynh.me` through the edge, with Keycloak behind it).
5c. `flux-web-local`: the Flux web UI SSO objects (`configs/flux-web` — rendered Web Config Secret, `flux-web-idp-trust` live-CA trust Certificate, group→role ClusterRoleBindings). Depends on `secrets-local` (ESO) and `cert-manager-local` (ClusterIssuer). The operator consumes the Secret via `--web-config-secret-name`, wired in `terraform/main.tf`.
6. `monitoring-local`: Observability **configs** — Grafana dashboards, VMAlert rules, Sloth **PrometheusServiceLevel** CRs (depends on `controllers-local`; Sloth **operator** is in `controllers-local`).
6a. `grafana-dashboards-as-code-folders-local` → `grafana-dashboards-as-code-dashboards-local`: the Grafana folders, then the dashboards, from the `duynhlab/grafana-dashboards` OCI artifact (both depend on `monitoring-local`; the dashboards wave also waits on the folders).
7. `storage-local`: Provisions RustFS (S3) object storage (depends on `controllers-local`, `secrets-local`).
7a. `caching-local`: Valkey (product cache-aside, db 0 — the edge does not use it) (depends on `controllers-local`, `monitoring-local`).
8. `network-policies-local`: Per-namespace NetworkPolicies (depends on `controllers-local`).
8a. `clickhouse-keeper-local`: the `ClickHouseKeeperInstallation` (3-node quorum),
    in its own wave ahead of the CHI. The operator resolves the CHI's
    `zookeeper.keeper.name` reference **once**, on its first reconcile, and it
    fails open — if the keeper pods are not up it renders an empty
    `<zookeeper></zookeeper>` and reports the reconcile successful, with no
    `ErrKeeperNotReady` event and no retry. Nothing repairs that afterwards, so
    every `ENGINE = Replicated` DDL fails with `No hosts passed to ZooKeeper
    constructor` until a human restarts the operator (observed on the 2026-09-01
    cold rebuild: `readyTimeout` is 120 s, the keepers took ~4 min). Gating the
    CHI behind this wave removes the race instead of betting on that timeout.
    Same `wait`/`healthChecks` rule as 8b. Depends on `controllers-local`,
    `secrets-local`.
8b. `clickhouse-local`: ClickHouse OLAP for OTel logs+traces SQL — the `ClickHouseInstallation` at 1 shard × 3 replicas. This wave deliberately carries **no `wait: true`**: `wait` and `healthChecks` are mutually exclusive in Flux and `wait` wins, and because this overlay applies only custom resources — whose status kstatus cannot assess — `wait` made it report Ready in 371 ms with zero StatefulSets in existence. Its three explicit health checks (the ClickHouse StatefulSets, operator-created and so never in the applied set) are the only thing that can gate the wave, and they matter: releasing `tracing-local` early let the collector run `CREATE ... ON CLUSTER` before every replica had joined the distributed-DDL queue ([RFC-0028](../proposals/rfc/RFC-0028/README.md)). Depends on `controllers-local`, `secrets-local`, **`clickhouse-keeper-local`**, and — since the RustFS cold tier — `storage-local`, because the S3 disk's startup access check needs the `clickhouse-otel` bucket before the first replica can start.
8c. `clickhouse-schema-local`: the **DDL bootstrap Job** for the `otel` database
    and its tables (`configs/clickhouse-schema`). Its own wave because it needs
    `wait: true` to gate anything, while `clickhouse-local` must NOT have it —
    see 8b. The collector runs `create_schema: false`, so this Job is what makes
    the schema exist; it creates the database on each replica individually (no
    `ON CLUSTER`, so the distributed-DDL queue is never involved) and the tables
    once inside a `Replicated` database. Depends on `clickhouse-local`,
    `secrets-local` ([ADR-065](../proposals/adr/ADR-065-clickhouse-replicated-topology/README.md)).
9. `tracing-local`: OTel Collector config — the only workload left after [RFC-0027](../proposals/rfc/RFC-0027/README.md) retired Tempo and Jaeger. Depends on **`clickhouse-schema-local`** (the collector no longer creates schema, so it must not start before the schema exists — it can no longer self-heal by creating what it is missing) and **`secrets-local`** (a non-optional `secretKeyRef` on the ESO-managed `clickhouse-credentials`). `storage-local` was dropped 2026-08-24 — it dated from Tempo's RustFS buckets and nothing here reads S3 any more.
10. `profiling-local`: Pyroscope (depends on `secrets-local`, `storage-local`).
11. `cnpg-barman-plugin-local`: CNPG Barman Cloud Plugin + `ObjectStore` CRD (depends on `controllers-local`, `cert-manager-local`).
11a. `pgroles-operator-local`: the pgroles operator and its `PostgresPolicy` CRD (ADR-088), ahead of the policies in `databases-local` (depends on `controllers-local`).
12. `databases-local`: CNPG `platform-db` and `product-db` clusters (depends on `secrets-local`, `monitoring-local`, `cnpg-barman-plugin-local`, `pgroles-operator-local`, `storage-local`, `network-policies-local`). It must apply nothing that names an app table: it has `wait: true`, and those tables exist only after `apps-local`'s migrations.
13. `databases-cnpg-dr-local`: CNPG DR replica (depends on `databases-local`, `secrets-local`, `apps-local`). It is the last wave: nothing depends on it, and by the time the apps are up product-db's first base backup exists for the replica to restore from.
13b. `keda-local`: KEDA 2.20.2 — the `temporal` scaler that sizes the versioned workers from task-queue backlog ([ADR-055](../proposals/adr/ADR-055-keda-worker-autoscaling/README.md)); its own wave because the chart ships a ServiceMonitor (depends on `controllers-local`, `monitoring-local`). `temporal-local` depends on it so the controller's `scaledobjects.keda.sh` RBAC names an API group that exists, and `apps-local` depends on it so the `WorkerResourceTemplate`s can render a `ScaledObject`.
14. `temporal-local`: Temporal server via the official `temporalio` HelmRelease (server 1.31.2 — ADR-030), `mop` namespace created by the chart's namespace Job, persistence on `platform-db-rw.platform:5432` (depends on `controllers-local`, `databases-local`, `monitoring-local`, `keda-local`). **Also ships the Temporal Worker Controller** — CRDs chart first via `dependsOn`, then the manager (ADR-054). That placement is load-bearing: `apps-local` `dependsOn: temporal-config-local`, which in turn depends on `temporal-local` — and that chain is the only thing ordering the CRDs and manager before any `WorkerDeployment` is applied. Note the `healthChecks` list names only the Temporal HelmRelease and frontend Deployment, so `wait: true` — not a health check — is what covers the manager.
14a. `temporal-config-local`: the Temporal config half (`./configs/temporal` — server alerts + the `temporal-search-attributes` Job registering the custom Search Attributes `OrderId`/`SessionId` on namespace `mop` and `MirrorName` on namespace `peerdb`; the Web UI HTTPRoute lives in `configs/envoy-gateway/routes/temporal.yaml`) (depends on `temporal-local`).
14b. `cdc-local`: PeerDB (upstream chart), the CDC publications on product-db (`configs/cdc/source/`) and the `peerdb-bootstrap` + `analytics-views` Jobs ([Commerce CDC](../databases/cdc/README.md)). Depends on `databases-local`, `temporal-config-local`, `secrets-local`, `storage-local`, `cert-manager-local`; health-checks the `peerdb` HelmRelease, no `wait`. It must **not** depend on `apps-local`: analytics-service's readiness reads the views this wave creates. The publications converge once the migrations have created the tables, and `peerdb-bootstrap` waits for them.
15. `kyverno-policies-local`: Admission policies (depends on `controllers-local`, `monitoring-local`). See [kyverno.md](kyverno.md).
15a. `mcp-local`: MCP servers (depends on `monitoring-local`) — **not applied**: commented out of `kustomization.yaml` since 2026-08-21. See [mcp-servers.md](mcp-servers.md).
15b. `policy-reporter-local`: Policy Reporter UI for Kyverno's PolicyReports (depends on `kyverno-policies-local`).
16. `apps-local`: Business logic — ResourceSets + workers (`dependsOn` `databases-local`, `monitoring-local`, `temporal-config-local`, `keda-local`; workers dial Temporal at startup, and services stamp Search Attributes that must be registered first — the config half's Job, which its `wait: true` covers).

> **`make flux-sync`** reconciles the three OCI sources `make flux-push` publishes
> (`flux-system`, `infrastructure-oci`, `apps-oci`) and then every Kustomization
> that is not suspended — about 80 s on an idle cluster (29 Kustomizations,
> measured 2026-10-01). Reconcile one layer alone with
> `flux reconcile kustomization <name>-local --with-source`.

---

For detailed API specifications, refer to [api.md](../api/api.md).  
For persistence layer details, refer to [architecture.md](../databases/architecture.md).
