---
summary: "Shared HTTP and gRPC rules define how clients reach services and how services call one another."
---

# API and service communication

One place to learn how HTTP and gRPC contracts work across the duynhlab platform.

| Attribute | Value | RFC / ADR |
|-----------|-------|-----------|
| **Status** | Living shared contract for behavior deployed in local-stack and the cluster | — |
| **Scope** | Shared HTTP conventions, gRPC conventions, and the current service call graph | — |
| **Public transport** | HTTP/JSON through the edge (Envoy Gateway) on `:8080` | — |
| **Internal transport** | gRPC on `:9090`; one documented cart REST exception remains (worker cart clear) | — |
| **Canonical contract** | `docs/api/`; service routers, protobufs, manifests, and tests are verification evidence | — |
| **Audience** | Readers learning the platform and engineers changing an API | — |
| **Design record** | — | None |

## HTTP and gRPC contract layers

There are two complementary contract layers:

| Layer | Used by | Format | Why |
|-------|---------|--------|-----|
| Edge API | Browser, provider webhooks, operational clients | HTTP/JSON | Easy to inspect directly from a browser or `curl` |
| East-west API | One microservice calling another | gRPC/Protobuf | Typed contracts, deadlines, code generation, and efficient long-lived connections |

A service owns its data and its business rules. Calling another service does
not transfer that ownership. For example, checkout can ask shipping for a
quote, but only shipping defines the quote; checkout can ask order to create an
order, but only order writes the order.

`docs/api/` is the platform contract that every service repository follows.
A service README or code comment does not override it. When implementation
evidence disagrees, record and fix the drift in the owning contract or service;
do not silently create a second source of truth. Cross-service feature authority
is indexed in [microservices.md](./microservices.md).

## Architecture

### Platform API Topology

```mermaid
flowchart TB
    %% ===== Layer 1: External actors =====
    Internet((Shoppers / operators))

    %% ===== Layer 2: Clients =====
    Internet --> Storefront["Storefront SPA"]
    Internet --> Backoffice["Backoffice SPA"]

    %% ===== Layer 3: Gateway =====
    Storefront -->|"HTTP/JSON"| Edge["Envoy Gateway<br/>edge"]
    Backoffice -->|"HTTP/JSON"| Edge

    %% ===== Layer 4: Application platform =====
    subgraph Platform["duynhlab application platform"]
        direction TB

        subgraph Identity["Identity domain"]
            User["user"]
            Keycloak["Keycloak"]
        end

        subgraph Catalog["Catalog domain"]
            Product["product"]
            Review["review"]
        end

        subgraph CheckoutDomain["Checkout domain"]
            Cart["cart"]
            Checkout["checkout"]
            Order["order"]
            Payment["payment"]
            MockPay["mockpay<br/>payment provider (in-cluster)"]
            CheckoutWorker["checkout-worker"]
            OrderWorker["order-worker"]
        end

        subgraph Fulfillment["Fulfillment domain"]
            Inventory["inventory"]
        end

        subgraph Comms["Comms domain"]
            Shipping["shipping"]
            Notification["notification"]
        end

        subgraph AnalyticsDomain["Analytics domain"]
            Analytics["analytics<br/>read only"]
        end

        Temporal["Temporal"]
        PeerDB["PeerDB CDC<br/>namespace peerdb"]
    end

    %% Edge -> domain entry points
    Edge -->|"HTTP :8080"| User
    Edge -->|"OIDC"| Keycloak
    Edge -->|"HTTP :8080"| Product
    Edge -->|"HTTP :8080"| Review
    Edge -->|"HTTP :8080"| Cart
    Edge -->|"HTTP :8080"| Checkout
    Edge -->|"HTTP :8080"| Order
    Edge -->|"HTTP :8080"| Shipping
    Edge -->|"HTTP :8080"| Payment
    Edge -->|"HTTP :8080"| Notification
    Edge -->|"protected HTTP :8080"| Inventory
    Edge -->|"protected HTTP :8080"| Analytics

    %% Async / workflow layer
    Checkout -->|"start abandonment workflow"| Temporal
    Order -->|"start order workflow"| Temporal
    Temporal -->|"checkout task queue"| CheckoutWorker
    Temporal -->|"order task queue"| OrderWorker

    %% Payment provider loop: mockpay runs in the payment namespace
    Payment -->|"provider HTTP<br/>charge · capture · refund"| MockPay
    MockPay -->|"HMAC webhook"| Payment
    MockPay -.->|"local-stack only:<br/>webhook via the edge"| Edge

    %% ===== Layer 5: Data stores =====
    subgraph Data["Data stores"]
        direction TB
        PlatformDB[("platform-db")]
        ProductDB[("product-db")]
        Valkey[("Valkey")]
        ClickHouse[("ClickHouse<br/>analytics serving views")]
    end

    User --> PlatformDB
    Keycloak --> PlatformDB
    Review --> PlatformDB
    Shipping --> PlatformDB
    Notification --> PlatformDB
    Temporal --> PlatformDB

    Product --> ProductDB
    Product --> Valkey
    Cart --> ProductDB
    Checkout --> ProductDB
    Inventory --> ProductDB
    Order --> ProductDB
    Payment --> ProductDB
    CheckoutWorker -.->|"expire sessions"| ProductDB
    Analytics -->|"native :9000 · analytics_reader"| ClickHouse
    PeerDB -->|"reads CDC via product-db-pooler-cdc"| ProductDB
    PeerDB -->|"raw tables :9000"| ClickHouse
    PeerDB -->|"namespace peerdb"| Temporal

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
    class Storefront,Backoffice,Edge edge;
    class User,Product,Review,Cart,Checkout,Order,Inventory,Shipping,Payment,Notification,Analytics,MockPay service;
    class CheckoutWorker,OrderWorker worker;
    class Keycloak,Temporal,PeerDB platform;
    class PlatformDB,ProductDB,Valkey,ClickHouse data;
    class Internet external;
```

```mermaid
graph LR
    subgraph Legend["Diagram legend"]
        Edge["Edge / client"]:::edge
        Service["Go service"]:::service
        Worker["Worker"]:::worker
        PlatformNode["Workflow platform"]:::platform
        DataNode[("Database / cache")]:::data
        External["External system"]:::external
    end

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
```

Read the diagram **top-down**: shoppers and operators → their application
services → the edge → identity, Go services, and workflows → data stores. It
names every deployed application service, Go service, and worker. Exact
east-west edges are intentionally shown only in
[Current East-West Call Graph](#current-east-west-call-graph); feature and data
authority lives in [microservices.md](./microservices.md).

The Draw.io view below puts the two together:
- the SPAs' routes through the gateway;
- every documented gRPC method between services;
- the order worker's activity calls;
- the payment ↔ mockpay loop, which runs in-cluster: mockpay posts its webhook
  straight to payment, not through the edge.

Calls are drawn caller → callee and animated; stores and workflow starts are
left to their own diagrams.

[![Platform API topology: SPAs, gateway, Keycloak, the eleven services and the gRPC calls between them, the order worker and mockpay](../architecture/api/platform-api.svg)](../architecture/api/platform-api.svg)

Source: [`api/platform-api.drawio`](../architecture/api/platform-api.drawio) · [PNG](../architecture/api/img/platform-api.png)

### Inside Each Service

Every Go microservice follows the same dependency direction. HTTP and gRPC are
transport peers: both validate input and call the logic layer.

```mermaid
flowchart LR
    Browser --> Edge["Envoy Gateway"]
    Edge -->|"HTTP/JSON :8080"| Web["web/v1"]
    Caller["another service"] -->|"gRPC :9090"| GRPC["grpc/v1"]
    Web --> Logic["logic/v1"]
    GRPC --> Logic
    Logic --> Core["core"]
    Core --> DB[(service database)]

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    class Browser,Edge edge;
    class Caller,Web,GRPC,Logic,Core service;
    class DB data;
```

| Layer | Responsibility | Must not do |
|-------|----------------|-------------|
| `web/v1` | HTTP routing, JSON validation, auth middleware, status mapping | Own business rules or query another service's database |
| `grpc/v1` | Protobuf validation, gRPC status mapping, metadata handling | Duplicate logic already in `logic/v1` |
| `logic/v1` | Business rules, orchestration inside one service boundary | Depend on Gin or transport-specific types |
| `core` | Domain types, repositories, database and cache access | Reach upward into handlers |

## HTTP URL Model

The canonical v1 shape is:

```text
/{service}/v1/{audience}/{resource...}
```

Example:

```text
/product/v1/public/products/42
```

| Segment | Meaning | Example |
|---------|---------|---------|
| `service` | Deployable service and namespace | `product`, `order`, `payment` |
| `v1` | Contract major version | `v1` |
| `audience` | Who may call the route | `public`, `private`, `internal`, `protected` |
| `resource` | Plural collection noun, then identifiers or subresources | `orders/42/details` |

The edge passes the path through unchanged — no `URLRewrite` filter is
configured on any `HTTPRoute`, which is Gateway API's default behavior. A
route mounted by a service must use the same path that the browser sends;
there is no gateway rewrite to hide a different internal URL.

### Audience segments

| Audience | Authentication | Reachability | Typical use |
|----------|----------------|--------------|-------------|
| `public` | None, or a route-specific credential such as webhook HMAC | The edge may expose it | Login, catalog browsing, provider webhook |
| `private` | Valid RS256 access token | Edge and service | Signed-in user acting on owned data |
| `protected` | Valid token plus privileged policy | Edge and service | Administrative operations |
| `internal` | Service-specific internal rules | Cluster only | Reconciliation, trusted service operation |

`internal` must never be given an `HTTPRoute`. The real security fence is
NetworkPolicy, not merely the absence of a route.

### Collection noun rule

Resources use plural nouns after the audience segment.

| Prefer | Avoid | Reason |
|--------|-------|--------|
| `/products` | `/product` | The path names a collection |
| `/orders/:id/details` | `/getOrderDetails` | HTTP method plus resource expresses the action |
| `/payments/:id/refunds` | `/refundPayment` | A refund is a subordinate resource |
| `/checkout/sessions/:id/confirm` | A forced generic noun | Confirm is an explicit process transition |

The ADR-069 analytics route `/analytics/v1/protected/commerce/overview` is a
read-model exception: one bounded report resource, not a CRUD collection. Its
owning contract is [analytics.md](analytics.md).

Auth and checkout are deliberate process-oriented exceptions. Do not copy
those exceptions into ordinary CRUD services.

mockpay is the third exception, and a different kind. It plays an external
payment provider, so its `/charges…`, `/refunds`, `/transactions` and
`/health` routes copy a provider's shape and carry no service, version or
audience segment. Nothing outside payment-service calls them and no edge route
exposes them ([payments.md § mockpay provider API](./payments.md#mockpay-provider-api)).

### Hostnames

| Environment | Browser entry point | In-cluster service name |
|-------------|---------------------|-------------------------|
| Local-stack | `http://localhost:8080` | Docker Compose service name |
| Kubernetes | Edge `Gateway` hostname (`gateway.duynh.me`) | `<service>.<namespace>.svc.cluster.local:8080` |
| Kubernetes gRPC | Not browser-accessible | `dns:///<service>.<namespace>.svc.cluster.local:9090` |

## Common HTTP Contracts

### Authentication

**Token issuer (RFC-0024 P3):** the verification contract fleet-wide is the
Keycloak realm — `iss https://id.duynh.me/realms/duynhlab` (local-stack:
`http://localhost:8081/realms/duynhlab`), audience `duynhlab-platform`
(vocabulary unchanged), `user_id` = the token `sub` (string UUID,
[ADR-042](../proposals/adr/ADR-042-oidc-sub-as-user-id/)). The auth-service surface is
**deleted** (RFC-0024 P5): no manifest, no namespace, no database, no edge
route — `/auth/v1/*` matches nothing at either environment's edge. The realm
is the only issuer; the retired contract stays readable in
[auth.md](./auth.md) as an archived record.

The full identity contract — both realms, the client and claim inventory, the
`OIDC_*` env pair every service needs, and how to mint a token — lives in
[identity.md](./identity.md). Platform deployment and ops:
[Keycloak (platform)](../platform/keycloak.md).

Private routes use the same layered model:

```mermaid
sequenceDiagram
    participant B as Browser
    participant K as Edge gateway
    participant S as Service
    participant A as Keycloak realm JWKS
    B->>K: Request with RS256 JWT
    K->>A: remoteJWKS auto-refresh (cluster edge)
    K->>K: Coarse edge JWT check
    K->>S: Forward request
    S->>A: Fetch or refresh cached JWKS when needed
    S->>S: Authoritative signature and claims check
    S-->>B: Owner-scoped response
```

| Rule | Meaning |
|------|---------|
| Identity source | Read `user_id` from verified JWT claims (`sub`, string UUID), never from a private request body |
| Authoritative check | Each service verifies the token locally with `pkg/authmw` using `OIDC_ISSUER`/`OIDC_AUDIENCE`/`OIDC_JWKS_URL` |
| Gateway check | The edge's `SecurityPolicy.jwt` (`remoteJWKS`) verifies **signature and issuer** against the realm's JWKS, with no provisioned key material. It does **not** verify the audience — no policy declares `audiences`, deliberately, so the edge cannot reject a token the services would accept; `aud` is enforced in-service. Verified end-to-end in local-stack **and on Kind** (K4.1–K4.5, K4.8; gate run 2026-08-25) — [ADR-044](../proposals/adr/ADR-044-envoy-gateway-platform-edge/) |
| Auth gRPC | Removed; services do not call auth `GetMe` |
| Failure mode | Missing, invalid, or unverifiable credentials fail closed |

### Error envelope

All service handlers use `pkg/httpx`:

```json
{
  "error": "Human-readable explanation",
  "code": "MACHINE_READABLE_CODE"
}
```

| Field | Intended reader | Stability |
|-------|-----------------|-----------|
| `error` | Human and logs | Wording may improve |
| `code` | Frontend and automated clients | Stable contract; renaming is breaking |

Common codes include:

| HTTP | Codes | Meaning |
|------|-------|---------|
| `400` | `VALIDATION_ERROR`, `IDEMPOTENCY_KEY_REQUIRED` | Request is malformed or misses a required condition |
| `401` | `UNAUTHORIZED` | Authentication failed |
| `403` | `FORBIDDEN` | Identity is known but not allowed |
| `404` | `NOT_FOUND`, `PROMO_INVALID` | Resource does not exist or is intentionally hidden by owner scoping |
| `409` | `CONFLICT`, `INVALID_TRANSITION`, `PRICE_CHANGED`, `STOCK_UNAVAILABLE`, `PROMO_EXPIRED`, `PROMO_EXHAUSTED`, `ITEM_NOT_ORDERABLE` | Current state conflicts with the requested change |
| `410` | `SESSION_EXPIRED` | Checkout session existed but its TTL elapsed |
| `422` | `PAYMENT_DECLINED` | Request is valid but the provider declined it |
| `500` | `INTERNAL_ERROR` | Unexpected server failure without leaked internals |

A service may add domain-specific codes, but it must keep the same envelope.

### List pagination

List endpoints use `page` and `page_size`.

| Setting | Value |
|---------|-------|
| Default page | `1` |
| Default page size | `20` |
| Maximum page size | `100` |
| Invalid values | Fall back to defaults |
| Empty list | `"items": []`, never `null` |

```json
{
  "items": [],
  "page": 1,
  "page_size": 20,
  "total_items": 0,
  "total_pages": 0
}
```

### Data conventions

| Concern | Convention | Why |
|---------|------------|-----|
| JSON fields | `snake_case` | One predictable wire style |
| Timestamps | RFC 3339 strings in UTC | Portable and unambiguous |
| Money in service internals | `int64` minor units | Avoid floating-point accounting errors |
| Money in existing browser contracts | Follow the owning service file | Some v1 responses still expose decimal values |
| IDs | Positive numeric IDs unless a contract explicitly says otherwise | Matches current PostgreSQL keys |
| Empty collections | `[]` | Stable frontend rendering |
| State-changing retries | `Idempotency-Key` where duplicate effects matter | Survives double-clicks, timeouts, and retries |

### Idempotency

An idempotency key identifies one logical command, not one network attempt.

| Situation | Expected result |
|-----------|-----------------|
| Same key and same request | Replay the original result |
| Same key and different request | `409 IDEMPOTENCY_CONFLICT` |
| Same key still in flight | `409`, usually with a retry hint |
| Transient network failure | Retry with the same key |
| Business rejection before an effect | Contract decides whether the key remains reusable; document it in the service file |

Checkout, order, and payment have additional crash-recovery rules described in
their service documents.

### Protected route conventions

**Status: live** — [RFC-0023](../proposals/rfc/RFC-0023/) /
[ADR-047](../proposals/adr/ADR-047-protected-apis-on-owning-services/). The
first protected surface is **inventory** ([inventory.md](./inventory.md#http-api),
slice A); these conventions bind every `/{service}/v1/protected/…` route as it
ships, and the owning `docs/api/{service}.md` documents each as-built contract.

| Concern | Convention |
|---------|------------|
| Guard chain | Edge `jwt-edge-staff` SecurityPolicy (coarse signature/issuer against the **workforce realm** `duynhlab-staff`, [ADR-050](../proposals/adr/ADR-050-separate-staff-identity-realm/)) → in-service `pkg/authmw` staff verifier (authoritative) → `MiddlewareRequireRole("backoffice_admin")`. A customer-realm token is wrong-issuer at the edge — it never reaches the role gate |
| Role miss | `403` with the shared envelope, code `FORBIDDEN`; never retried by clients |
| Verifier config | The staff verifier needs **both** variables declared, and they are not interchangeable. `OIDC_STAFF_ISSUER` is an identity claim — it must equal the `iss` the realm stamps, so it stays the public host. `OIDC_STAFF_JWKS_URL` is a network path — it must be fetchable from inside the pod, so it names the in-cluster Keycloak Service. Left unset, the service derives the JWKS from the issuer and hairpins to the public host, which resolves in-cluster to `127.0.0.1`; the fail-closed verifier then answers every `/protected/` request `503 Authentication temporarily unavailable`. Fixed 2026-08-22 by declaring both on all six services that serve `/protected/` |
| Actor | `actor_sub` = the verified token `sub`; a body-supplied actor is ignored |
| Pagination | The standard `page`/`page_size` envelope above — including on services whose public reads diverge (product's `limit`) |
| Idempotency | Retryable commands use `Idempotency-Key` (payment-lineage style) **or** body `command_id` (inventory style); the owning contract names which |
| Concurrency | Edits that can overwrite carry an expected `version`; mismatch returns the conflict for the operator to reconcile |
| Reason | Stock- and state-changing commands require a bounded `reason` (+ optional note) |
| Audit | A durable audit record commits in the **same transaction** as the write; a failed audit insert fails the command |
| Caller | The Backoffice browser only ever calls `/protected/` — never `/internal/` ([ADR-048](../proposals/adr/ADR-048-admin-portal-no-bff/): no BFF in between) |

## Service Contract Index

The per-service contract index and platform deployment rollup live in
[README.md § Service Contracts](./README.md#service-contracts). Each service
file's **At a glance** **Deployment** row is the per-service source of truth.

## Choosing HTTP or gRPC

| Question | Use HTTP/JSON | Use gRPC |
|----------|---------------|----------|
| Can a browser or the edge reach it? | Yes | No |
| Is it an internal typed machine contract? | Sometimes for a documented legacy exception | Preferred |
| Is it a provider webhook? | Yes | No |
| Is easy manual inspection the main need? | Strong fit | Use reflection and `grpcurl` |
| Does it need generated clients and compile-time shape checks? | Weaker | Strong fit |

The rule is simple: browser traffic stays HTTP. New east-west calls use gRPC
unless an ADR documents a reason not to.

## Current East-West Call Graph

The order-worker edges below are Temporal activities. Checkout's edges are on
the synchronous request path; checkout-worker has no service edge because its
expiry activity is DB-local. The workflow registry (owners, task queues, and
participants) is [workflows.md](./workflows.md).

```mermaid
flowchart TB
    subgraph Reads["Read composition"]
        direction LR
        ProductRead["product"] -->|"GetProductReviews"| ReviewRead["review"]
        ProductRead -->|"BatchGetAvailability"| InventoryProduct["inventory"]
        OrderRead["order API"] -->|"GetShipmentByOrder"| ShippingRead["shipping"]
        OrderRead -->|"GetPayment"| PaymentRead["payment"]
        OrderRead -->|"GetReservation"| InventoryOrder["inventory"]
    end

    subgraph Purchase["Checkout validation and handoff"]
        direction LR
        Checkout -->|"GetCart"| CartRead["cart"]
        Checkout -->|"BatchGetCurrentPrices"| ProductPrice["product"]
        Checkout -->|"CheckAvailability"| InventoryCheck["inventory"]
        Checkout -->|"GetQuote"| ShippingQuote["shipping"]
        Checkout -->|"CreateOrder"| OrderCreate["order API"]
    end

    subgraph FulfillmentCalls["Fulfillment worker activities"]
        direction LR
        Worker["order worker"] -->|"Reserve / Commit / Release / GetReservation"| InventoryWork["inventory"]
        Worker -->|"CreateShipment / CancelShipment"| ShippingWork["shipping"]
        Worker -->|"SendEmail"| NotificationWork["notification"]
        Worker -->|"Authorize / Capture / Void / Refund"| PaymentWork["payment"]
        Worker -.->|"REST clear exception"| CartClear["cart"]
    end

    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    class ProductRead,ReviewRead,InventoryProduct,OrderRead,ShippingRead,PaymentRead,InventoryOrder service;
    class Checkout,CartRead,ProductPrice,InventoryCheck,ShippingQuote,OrderCreate service;
    class InventoryWork,ShippingWork,NotificationWork,PaymentWork,CartClear service;
    class Worker worker;
```

Every solid edge is current in local-stack and the cluster and uses gRPC. The
dotted order-worker → cart edge is the one current REST exception. Implemented
RPCs without a caller are not drawn; they remain documented under the serving
service's **Known gaps**. A service box may repeat across groups so each caller's
contract stays readable without crossed edges.

The order→cart pricing read died with the legacy REST create (RFC-0021 P5);
the worker's clear-cart is the one remaining REST exception on the order side.

Auth has no gRPC server. The former `auth.GetMe` dependency was retired when
services moved to local JWT verification.

## Edge exposure

- No `/internal/` audience is exposed at either edge — verified in
  [local-stack routes.yaml](../../local-stack/gateway/eg/routes.yaml) and
  [cluster routes/api.yaml](../../kubernetes/infra/configs/envoy-gateway/routes/api.yaml).
- **The route path is what enforces this, not NetworkPolicy.** Every route in
  both environments is declared on an audience-scoped prefix
  (`/product/v1/public/`, `/cart/v1/private/`, `/order/v1/private/`, …), so an
  `/internal/` path simply has no `HTTPRoute` to match. NetworkPolicy is the
  second fence, and in local-stack there is no NetworkPolicy at all — a bare
  service-wide prefix there would expose the internal audience outright.
- That is not hypothetical: until 2026-08-11 local-stack routed product, cart and
  order on bare prefixes. `POST /product/v1/internal/products` answered with **no
  JWT** (its route carried no edge JWT policy), and `DELETE
  /cart/v1/internal/cart/:userId` answered for any shopper's token — the path
  carries the target user id, so one shopper could clear another's cart. The
  routes are now audience-scoped and the audit's **A8** row probes both.
- Service paths are identical in both environments (Variant A pass-through, no
  `URLRewrite` filter configured anywhere).

## End-to-end user journeys

Four user journeys — sign in, browse, checkout, fulfill — traced as sequence
diagrams across every service they touch. HTTP edges use the canonical shape
`/{service}/v1/{audience}/{resource...}` (see [HTTP URL Model](#http-url-model));
east-west edges use gRPC on `:9090` (see [gRPC Runtime Model](#grpc-runtime-model)).
Durable workflows are indexed in [workflows.md](./workflows.md). Per-component
deployment status is in each service **At a glance** table and the
[hub rollup](./README.md#service-contracts).

The four flows chain into one shopping journey: a JWT from flow 1 authorizes the
cart writes in flow 2, the cart becomes a checkout session in flow 3, and the
confirmed order drives the saga in flow 4.

### 1. Sign in with PKCE → authenticated API call

Owner: [identity.md](./identity.md). Storefront and Backoffice both use
Authorization Code + PKCE through `keycloak-js`; the selected realm and client
differ, but the browser trust model is the same. No password grant, auth-service,
or BFF participates.

```mermaid
sequenceDiagram
    participant B as Browser
    participant SPA as Storefront or Backoffice SPA
    participant K as Keycloak realm
    participant E as Edge gateway
    participant S as Owning service

    B->>SPA: Open an authenticated screen
    SPA->>K: Authorization request + PKCE S256 challenge
    K-->>B: Login and consent UI
    B->>K: Submit realm credentials
    K-->>SPA: Redirect with authorization code
    SPA->>K: Exchange code + PKCE verifier
    K-->>SPA: RS256 access token + rotating refresh token
    Note over SPA: Tokens stay in adapter memory
    SPA->>E: API request + Authorization: Bearer
    E->>E: Verify issuer + signature
    E->>S: Forward request
    S->>S: Verify issuer + signature + audience + expiry
    S-->>SPA: Owner-scoped response
```

### 2. Browse → cart CRUD

Owners: [product.md](./product.md), [cart.md](./cart.md).

```mermaid
sequenceDiagram
    participant SPA as Browser SPA
    participant Edge as Edge gateway
    participant Prod as product
    participant Rev as review
    participant Inv as inventory
    participant Cart as cart

    SPA->>Edge: GET /product/v1/public/products?page=1
    Edge->>Prod: pass-through (public)
    Prod-->>SPA: 200 paginated catalog

    SPA->>Edge: GET /product/v1/public/products/:id/details
    Edge->>Prod: pass-through
    Prod->>Rev: gRPC ReviewService/GetProductReviews
    Rev-->>Prod: reviews + summary (soft-fail to [])
    Prod->>Inv: gRPC InventoryService/BatchGetAvailability
    Inv-->>Prod: availability (soft-fail to status unknown)
    Prod-->>SPA: 200 product + stock + reviews + related

    SPA->>Edge: POST /cart/v1/private/cart (Bearer)
    Note over Edge: jwt-edge SecurityPolicy on /private/
    Edge->>Cart: pass-through
    Cart-->>SPA: 200 item added (upsert on user_id + product_id)

    SPA->>Edge: PATCH /cart/v1/private/cart/items/:itemId (Bearer)
    Edge->>Cart: set quantity
    Cart-->>SPA: 200 item quantity set

    SPA->>Edge: GET /cart/v1/private/cart/count (Bearer)
    Cart-->>SPA: 200 badge count
```

### 3. Checkout session → confirm → order pending

Owners: [checkout.md](./checkout.md), [order.md](./order.md).

```mermaid
sequenceDiagram
    participant SPA as Browser SPA
    participant Edge as Edge gateway
    participant CK as checkout
    participant Cart as cart
    participant Prod as product
    participant Inv as inventory
    participant Ship as shipping
    participant Ord as order
    participant TMP as Temporal

    SPA->>Edge: POST /checkout/v1/private/checkout/sessions (Bearer)
    Edge->>CK: pass-through (jwt-edge)
    CK->>Cart: gRPC CartService/GetCart (read-only snapshot)
    CK->>Prod: gRPC ProductService/BatchGetCurrentPrices (cache-bypass re-validation)
    CK->>Inv: gRPC InventoryService/CheckAvailability (fail-closed)
    CK->>TMP: Signal-With-Start AbandonedCheckoutWorkflow (30 min TTL)
    CK-->>SPA: 201 session open (200 if an active session already exists)

    SPA->>Edge: PUT /checkout/v1/private/checkout/sessions/:id/address
    CK-->>SPA: 200 address_set
    SPA->>Edge: PUT /checkout/v1/private/checkout/sessions/:id/shipping
    CK->>Ship: gRPC ShippingService/GetQuote (method × region)
    CK-->>SPA: 200 shipping_set (fee + tax composed in SQL)
    SPA->>Edge: PUT /checkout/v1/private/checkout/sessions/:id/payment
    CK-->>SPA: 200 ready (opaque tok_ reference only)

    SPA->>Edge: POST /checkout/v1/private/checkout/sessions/:id/confirm<br/>(Idempotency-Key required)
    CK->>Prod: gRPC BatchGetCurrentPrices — final price re-check
    CK->>Inv: gRPC CheckAvailability — final availability re-check (fail-closed)
    alt price or stock changed
        CK-->>SPA: 409 PRICE_CHANGED / STOCK_UNAVAILABLE / ITEM_NOT_ORDERABLE (requoted, key NOT consumed)
    else validated
        CK->>Ord: gRPC OrderService/CreateOrder (idempotent handoff)
        Ord->>Ord: persist order status=pending
        Ord->>TMP: StartWorkflow order-fulfillment-orderID
        Ord-->>CK: order_id
        CK-->>SPA: 201 session completed + order_id
    end
```

Confirm details: [checkout.md § Confirm](./checkout.md). The handoff is
asynchronous — the SPA polls `GET /order/v1/private/orders/:id` until the saga
lands the order in `confirmed` or `failed`.

### 4. Order fulfillment saga

Owner: [order.md](./order.md); step order and compensations:
[temporal.md](./temporal.md).

```mermaid
sequenceDiagram
    participant W as order-worker (saga)
    participant Pay as payment
    participant Inv as inventory
    participant Ship as shipping
    participant Ord as order DB
    participant Not as notification
    participant Cart as cart

    W->>Pay: gRPC Authorize (hold funds)
    Note over Pay: declined → order failed, nothing else touched
    W->>Inv: gRPC Reserve (inventory)
    W->>Ship: gRPC CreateShipment
    W->>Pay: gRPC Capture (take the money)
    W->>Ord: ConfirmOrder — PIVOT (failure compensates, success commits)
    Note over W: post-pivot, forward-only best-effort
    W->>Not: gRPC SendEmail (confirmation)
    W->>Not: gRPC SendEmail (receipt)
    W->>Cart: DELETE /cart/v1/internal/cart/:userId (REST exception)
    W->>Inv: gRPC Commit (mandatory forward — retried to completion)
```

## gRPC Runtime Model

### Dual-port services

| Port | Name | Purpose | Exposure |
|------|------|---------|----------|
| `:8080` | `http` | HTTP API and probes | The edge or allowed internal callers |
| `:9090` | `grpc` | Internal Protobuf RPC | Allowed namespaces only |

A service starts its gRPC server whenever it implements one. There is no
`GRPC_ENABLED` feature flag and no REST fallback for migrated RPCs.

### Contract ownership

| Item | Location | Rule |
|------|----------|------|
| Proto source | `duynhlab/pkg/proto/<service>/v1/*.proto` | The callee owns the contract |
| Generated Go stubs | Committed beside the proto output in `duynhlab/pkg` | Service CI does not regenerate them |
| Package name | `<service>.v1` | Mirrors HTTP major version |
| Compatibility check | Buf lint and breaking checks | Breaking changes require a new version |

Keeping protos in a shared module avoids copying request structs across ten
repositories. Since the per-module split, `proto` releases on its own tag line,
so a contract change moves only the services that speak that contract — see
[pkg.md](./pkg.md).

### Kubernetes HTTP/2 load balancing

A normal ClusterIP balances TCP connections. gRPC multiplexes many RPCs over
one long-lived HTTP/2 connection, so a client may remain pinned to one pod.

```mermaid
flowchart TB
    subgraph Problem["ClusterIP connection pinning"]
        Client1["gRPC client"] -->|"one HTTP/2 connection"| Pod1["pod 1"]
        Client1 -.->|"idle"| Pod2["pod 2"]
    end
    subgraph Solution["Per-pod spreading (headless DNS or mesh — reference, not deployed)"]
        Client2["gRPC client"] --> Pod3["pod 1"]
        Client2 --> Pod4["pod 2"]
    end
```

The current deployment is:

1. Each service exposes gRPC as a second port on its single multi-port
   Service `<service>` (rendered by the `duynh` chart's `service.extraPorts`;
   the separate headless `<service>-grpc` twin was removed in `mop` 0.14).
2. Clients dial `dns:///<service>.<namespace>.svc.cluster.local:9090`.
3. `pkg/grpcx` configures client-side `round_robin`.
4. Because a ClusterIP Service resolves to one virtual IP, `round_robin`
   currently sees a single address; per-pod spreading would need headless DNS
   or a mesh, which is acceptable at current replica counts.

| Option | Decision | Reason |
|--------|----------|--------|
| Single multi-port Service plus `dns:///` target | Current | One Service per workload; sufficient at current replica counts |
| Service mesh | Deferred | No mesh is deployed; adding one only for gRPC balancing is disproportionate |
| Dedicated internal proxy | Rejected | Adds a hop and a component without a current need |

### Deadlines, retries, and health

| Mechanism | Current behavior | Reader takeaway |
|-----------|------------------|-----------------|
| Default deadline | Supplied by `pkg/grpcx` when a caller has none | Every RPC must eventually stop |
| Retry | Limited to safe transient gRPC statuses | Business failures are not retried blindly |
| Retry budget | Bounded attempts and backoff | A failing callee must not cause an unbounded retry storm |
| Keepalive | Shared client/server settings | Detect dead connections without excessive pings |
| Health | Standard gRPC health service | Kubernetes and operators can check readiness |
| Reflection | Enabled by default; `GRPC_REFLECTION=false` disables it | `grpcurl` can inspect allowed servers |

Application-level idempotency is still required. A transport retry cannot prove
whether the previous attempt committed before its response was lost.

## Observability

All HTTP, gRPC, and worker entry points follow the shared application
instrumentation contract in [observability.md](./observability.md).

| Entry point | Shared behavior |
|-------------|-----------------|
| HTTP | `otelgin` server span and RED metrics; structured access logging |
| gRPC | `pkg/grpcx` client/server tracing, RED metrics, context propagation, and access logging |
| Worker / activity | Shared process resource plus supported worker/activity instrumentation |
| Process | Structured stdout/OTLP logs and optional continuous profiling |

Transport adapters propagate `context.Context` into `logic/v1`. They do not
construct telemetry providers/exporters, duplicate RED instruments, or create
a second generic request span.

Signal-specific authoring rules:
[logs](./logs.md) · [metrics](./metrics.md) ·
[tracing](./tracing.md) · [profiling](./profiling.md).

Health, readiness, and reflection probes are excluded from spans and RED
metrics on both transports, and from both gRPC and HTTP access logs — the HTTP
filter shipped fleet-wide in the x.2/x.3 wave, which took one service's probe
access logs from 513664 lines to 0. A *failing* probe is still logged.
Signal-by-signal matrix:
[observability.md § Health filtering](./observability.md#health-readiness-and-reflection-filtering).

## Security

| Control | Current state | Purpose |
|---------|---------------|---------|
| Edge JWT (`SecurityPolicy.jwt`) | Active on private and protected HTTP routes in both environments; verified on Kind in the 2026-08-25 gate | Coarse rejection before service work |
| Service JWT verification | Active | Authoritative identity and claims check |
| NetworkPolicy on `:9090` | Active for deployed service edges | Restrict which namespaces may call each gRPC server |
| TLS for external traffic | Terminated at the cluster `Gateway` https listener; plain HTTP in local-stack | Protect north-south traffic |
| gRPC mTLS | Planned, not deployed | Authenticate and encrypt east-west connections |

Current gRPC clients use insecure transport credentials inside the cluster, so
NetworkPolicy is a required control, not an optional hardening item. Do not
describe mTLS as current until certificates and `grpcx` TLS configuration are
deployed.

## Aggregation Rules

An aggregation endpoint enriches one service's owned record with data from
other services, such as product details plus reviews or order details plus
shipping and payment.

| Rule | Why |
|------|-----|
| Look up and authorize the owned record first | Prevent cross-user data leaks |
| Use bounded downstream deadlines | One dependency must not hang the request |
| Mark optional enrichments soft-fail | The owned record can still be useful |
| Keep writes in the owning service | Aggregation is not shared database access |
| Trace every downstream call | Operators need to identify the slow or failing dependency |

The per-service document states which enrichments are optional. A soft failure
must omit or clearly empty the enrichment; it must not fabricate data.

## Versioning and Compatibility

| Change | v1-safe? | Action |
|--------|----------|--------|
| Add an optional response field | Usually | Add and document it |
| Add a new endpoint or RPC | Usually | Add tests and update the owning service doc |
| Add a new stable error code | Usually | Document client behavior |
| Rename or remove a field | No | Introduce a new contract version or migration |
| Change field meaning or units | No | Introduce a new contract version |
| Remove a route alias | Only after usage is zero | Observe, announce, then remove |

Deprecated HTTP aliases remain mounted during their migration window. New code
must use the canonical collection-noun route.

## Changing an API

Use this sequence for a new or modified contract:

| Step | Check |
|------|-------|
| 1. Identify owner | Which service owns the data and business rule? |
| 2. Choose audience | Browser/public, signed-in/private, privileged/protected, or cluster/internal? |
| 3. Choose transport | HTTP for browser/provider; normally gRPC for east-west |
| 4. Define contract | Inputs, outputs, units, errors, idempotency, and timeout |
| 5. Implement at transport layer | Handler validates and delegates to logic |
| 6. Protect it | Auth middleware and NetworkPolicy where applicable |
| 7. Instrument it | Comply with [observability.md](./observability.md); add only domain-specific instruments required by the owning service contract |
| 8. Test it | Success, validation, authorization, ownership, retry, and failure paths |
| 9. Document once | Shared rule here; service-specific contract in its service file |
| 10. Validate consumers | Frontend, caller service, the edge, local-stack, and GitOps references |

A substantial or contested change should start as an RFC. A decision already
made should be recorded as an ADR.

## Migration Lessons

The gRPC migration is complete for migrated hops, but its lessons remain useful.

| Lesson | What happened | Reusable rule |
|--------|---------------|---------------|
| Pilot one path first | Order to shipping proved codegen, tracing, and deployment | Validate the toolchain before broad migration |
| Avoid permanent dual paths | Temporary HTTP/gRPC migration paths increase testing surface | Remove fallback after cutover and rollback by reverting |
| Account for HTTP/2 | A naive ClusterIP can pin traffic to one pod | Design load balancing before scaling replicas |
| Preserve debuggability | Binary payloads are harder to inspect | Enable reflection and document `grpcurl` |
| Keep edge and internal concerns separate | Browsers still need HTTP/JSON | Do not replace edge APIs merely because gRPC exists |
| Revisit old assumptions | Auth gRPC became unnecessary after local JWKS verification | Remove a dependency when architecture makes it obsolete |

## Operations

| Task | Command or signal |
|------|-------------------|
| Inspect HTTP | `curl` through the edge or an allowed in-cluster address |
| Inspect gRPC services | `grpcurl <target> list` using server reflection |
| Check service health | HTTP `/health`, `/ready`, or gRPC health |
| Trace a request | Search by `trace_id` — VictoriaTraces, or ClickHouse `otel_traces` past 7 days |
| Find downstream failures | Check RPC RED metrics and access entries in VictoriaLogs (7d) or ClickHouse `otel_logs` (90d) |
| Validate manifests | `make validate` |
| Validate a service repo | `GOTOOLCHAIN=auto go build ./... && go test ./...` |

## References

- [API documentation index](./README.md)
- [Microservice map](./microservices.md)
- [Temporal order fulfillment](./temporal.md)
- [Envoy Gateway](../platform/envoy-gateway.md)
- [Application observability](./observability.md) · [Application metrics](./metrics.md) · [Application logging](./logs.md) · [Application tracing](./tracing.md) · [Application profiling](./profiling.md)
- [Metrics (platform ops)](../observability/metrics/metrics-apps.md)
- [ADR-017: collection-noun API migration](../proposals/adr/ADR-017-api-path-collection-noun/)
- [RFC-0009: authentication hardening](../proposals/rfc/RFC-0009/)
- [RFC-0014: observability standardization](../proposals/rfc/RFC-0014/)
