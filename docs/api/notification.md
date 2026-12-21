# Notification Service API

Notification turns machine events into a user-visible inbox: it records each
outbound email and SMS as an owned, readable notification row (a retry with the
same delivery key returns the row already stored) — and it does so best-effort,
so a failed notice never rolls back the order that triggered it.

| Capability | Current shape | Availability | Evidence |
|------------|---------------|--------------|----------|
| **Deployment** | local-stack + cluster | Implemented | [`compose.yaml`](../../local-stack/compose.yaml) · [`notification.yaml`](../../kubernetes/apps/services/notification.yaml) |
| **Runtime modes** | `api` + `migrate` + `seed` (dev-only) | Implemented | [Operations](#operations) |
| **HTTP server** | private + internal send twins · `:8080` | Implemented | [HTTP API](#http-api) |
| **Edge exposure** | `/notification/v1/private/` only; internal send routes stay off-edge | Implemented | [HTTP API](#http-api) · [`api.yaml`](../../kubernetes/infra/configs/envoy-gateway/routes/api.yaml) |
| **gRPC server** | `NotificationService/SendEmail`, `SendSMS` · `:9090` | Implemented | [gRPC API](#grpc-api) |
| **gRPC clients** | None | None | — |
| **Worker** | None | None | — |
| **Temporal** | gRPC participant: after the pivot, and after a refund | Implemented | [Temporal participation](#temporal-participation) |
| **Events** | None | None | — |

Known gaps: [provider, dedupe, and no-caller surfaces](#known-gaps).

| Attribute | Value |
|-----------|-------|
| **Owns** | Notification inbox records, message content, and read state |
| **Does not own** | Order state, customer identity, or an external email/SMS provider |
| **Database** | `notification` on `platform-db` via `platform-db-pooler-rw.platform:5432` |
| **Cache** | None |
| **Sensitive data** | User subject, recipient address or phone, subject, and message body |
| **Design records** | None |

## Temporal participation

| Field | Value |
|-------|-------|
| **Role** | Participant (gRPC) |
| **Workflow** | `OrderFulfillmentWorkflow` and `CancellationWorkflow` (both owned by order, run by order-worker) |
| **This service's steps** | `SendNotification`, `SendReceipt` (fulfillment, after the `ConfirmOrder` pivot); `SendRefundNotification` (fulfillment, after the refund that compensates a failed confirm; cancellation, after its refund). All call `SendEmail`; best-effort, **no compensation** |
| **Idempotency** | `delivery_key` on `SendEmailRequest`: the saga sends `order:<id>:type:<t>:version:1`, and a retried activity replays the original inbox row ([Delivery semantics](#delivery-semantics--at-least-once-best-effort-never-blocking)) |
| **Deep dive** | [workflows.md](./workflows.md#registry) · [temporal.md](./temporal.md) |

## Why it exists

Order fulfillment needs to tell the customer what happened — "order
confirmed", "here is your receipt" — but that notice must never gate the money
path. If sending an email could fail a confirmed order, the least important
step in the saga would hold veto power over the most important one.

Notification solves this by being a **participant that never vetoes**: order's
workflows call it after the order is confirmed and payment is captured, or
after a refund has succeeded, with bounded retries and no compensation. The service itself stays
deliberately small — validate the recipient, persist the notification, expose
it as a private inbox the SPA can read and mark. There is no real email/SMS
provider wired today: `status` is synthesized as `"sent"` at the persistence
seam where a provider call would live, so the inbox, the metrics, and the saga
wiring are all real even though delivery is not.

## Architecture

One question: who writes into the inbox, and who reads it?

```mermaid
flowchart LR
    SPA["Browser SPA"] --> Edge["Envoy Gateway<br/>(edge JWT)"]
    Edge -->|"/notification/v1/private/notifications…"| NOTIF["notification-service<br/>:8080 HTTP · :9090 gRPC"]
    Worker["order-worker<br/>(SendNotification / SendReceipt /<br/>SendRefundNotification)"] -->|"gRPC SendEmail :9090"| NOTIF
    NOTIF --> Logic["logic layer<br/>(shared by HTTP + gRPC)"]
    Logic --> DB[("notification DB<br/>on platform-db")]
    Logic -.->|"status synthesized 'sent' — no real provider wired"| DB

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
    class SPA,Edge edge;
    class NOTIF,Logic service;
    class Worker worker;
    class DB data;
```

Both transports are thin adapters over the same logic layer, so gRPC and HTTP
return identical notification objects. `SendSMS` and the internal HTTP send
twins are wired but have **no live caller** (kept documented — see
[Known gaps](#known-gaps)).

## Data model

One table, owner-scoped by `user_id`:

| Column | Type | Notes |
|--------|------|-------|
| `id` | `SERIAL PRIMARY KEY` | Returned as a string on the wire |
| `user_id` | `VARCHAR(255) NOT NULL` | The Keycloak `sub` (string UUID, [ADR-042](../proposals/adr/ADR-042-oidc-sub-as-user-id/)) — identity lives in the IdP, **no FK** |
| `title` | `VARCHAR(255) NOT NULL` | Email subject / `"SMS"` |
| `message` | `TEXT` | Email body / SMS text |
| `type` | `VARCHAR(50)` | `email` or `sms` from the send path; seed also uses domain types (`order_placed`, …) |
| `read` | `BOOLEAN DEFAULT FALSE` | The only mutable field |
| `delivery_key` | `VARCHAR(255)`, nullable | Send idempotency key; partial unique index `uq_notifications_delivery_key` where not null (migration `000002_delivery_key`) |
| `created_at` | `TIMESTAMP DEFAULT CURRENT_TIMESTAMP` | RFC3339 on the wire |

Two quirks worth knowing:

- **No `status` column.** The API's `status` field is synthesized as `"sent"`
  by the repository on every read and write — the schema has no delivery
  state because no delivery provider exists yet.
- **Title/message fallback.** If one of title/message is empty, the other is
  substituted on both write and read, so neither field is ever blank in a
  response.

Seed data (local/dev only, `seed` subcommand — never `migrate`) loads 8 demo
notifications across 3 users with mixed read state.

## HTTP API

All private routes derive the owner from the JWT (edge `SecurityPolicy.jwt`
filter + authoritative in-service verification — see
[api.md § Authentication](./api.md#authentication)).

| Method | Path | Audience | Purpose |
|--------|------|----------|---------|
| `GET` | `/notification/v1/private/notifications` | Private | Paginated inbox ([shared envelope](./api.md#list-pagination)) |
| `GET` | `/notification/v1/private/notifications/count` | Private | Unread count |
| `PATCH` | `/notification/v1/private/notifications/read-all` | Private | Mark every owned notification read |
| `GET` | `/notification/v1/private/notifications/:id` | Private | Get one owned notification |
| `PATCH` | `/notification/v1/private/notifications/:id` | Private | Mark one owned notification read |
| `POST` | `/notification/v1/internal/notifications/email` | Internal | HTTP twin of `SendEmail` — **No caller** |
| `POST` | `/notification/v1/internal/notifications/sms` | Internal | HTTP twin of `SendSMS` — **No caller** |

`/internal/` routes are never exposed at either edge (local-stack and the
cluster edge both route only `/notification/v1/private/`); the namespace
NetworkPolicy is the fence.

### Notification shape

```json
{
  "id": "91",
  "type": "email",
  "title": "Order confirmed",
  "message": "Order 42 was confirmed.",
  "status": "sent",
  "read": false,
  "created_at": "2026-07-13T09:00:00Z"
}
```

| Operation | Response |
|-----------|----------|
| List | [Shared pagination envelope](./api.md#list-pagination) with notification items |
| Count | `{ "count": n }` |
| Mark all | `{ "updated": n }` |
| Get or mark one | The (updated) notification object |
| Internal send twins | `200` with the persisted notification |

### Error matrix

Errors use the [shared envelope](./api.md#error-envelope).

| Status | Code | When |
|--------|------|------|
| `400` | `VALIDATION_ERROR` | Malformed body on the send twins; invalid recipient |
| `401` | `UNAUTHORIZED` | No authenticated user in context |
| `404` | `NOT_FOUND` | Unknown **or someone else's** notification id (anti-IDOR — indistinguishable) |
| `500` | `INTERNAL_ERROR` | Storage failure; delivery failure on the send twins |

Every private lookup includes both the notification id and the JWT-derived
user id in the query, so foreign ids behave exactly like missing ids.

## gRPC API

`NotificationService` on `:9090` — proto in `pkg/proto/notification/v1/`
(see [api.md § gRPC Runtime Model](./api.md#grpc-runtime-model)).

| RPC | Request → Response | Saga | Notes |
|-----|--------------------|------|-------|
| `SendEmail` | `{user_id, to, subject, body, delivery_key?}` → `{notification}` | step (best-effort — **no compensation**) | Live caller: order-worker (`SendNotification`, `SendReceipt`, `SendRefundNotification` activities). A repeated `delivery_key` returns the original row. `user_id` is `string` since RFC-0024 P3 (was `int32`) |
| `SendSMS` | `{user_id, to, message}` → `{notification}` | — | **No caller** — wired end-to-end, kept documented. `user_id` is `string` since RFC-0024 P3 |

Validation lives in the **logic layer** so both transports share it: email
recipients must parse as an address (`InvalidArgument` otherwise), SMS
recipients must be non-blank. The HTTP twins additionally enforce
binding rules (`user_id`, `subject`, `body` required); the gRPC path does
**not** — subject/body arrive as-is and the repository's title/message
fallback fills any blank. Storage failures map to `Internal`.

## Business rules & techniques

### Delivery semantics — at-least-once, best-effort, never blocking

Order's workflows call `SendEmail` at three points: the confirmation and the
receipt after the pivot (`ConfirmOrder`), and the refund notice after a
successful refund — the compensation of a failed confirm, or a cancellation.
Each has bounded retries and no compensation. Three consequences define the contract:

| Scenario | Order effect |
|----------|--------------|
| Confirmation email fails | Order remains confirmed; failure is logged and observable |
| Receipt email fails | Activity is best-effort post-pivot; bounded retries, then logged |
| Refund notice fails | Compensation result remains valid; the notice can be retried separately |

- **At-least-once, deduplicated by delivery key.** `SendEmailRequest` carries
  an optional `delivery_key`. The order saga sets a deterministic one,
  `order:<id>:type:<t>:version:1`, on all three of its sends. The insert uses
  a partial unique index on `delivery_key` (`ON CONFLICT DO NOTHING`), and a
  conflicting send returns the original row, so a Temporal retry after a lost
  response does not add a second inbox entry. That replay lookup reads the
  stored row by `delivery_key` alone; it serves the trusted gRPC send path, not
  the customer inbox. A send without a key keeps the older behaviour: a retry
  can insert a duplicate.
- **Best-effort ordering.** The workflow runs `SendNotification` then
  `SendReceipt` sequentially, but the inbox orders by `created_at` — retries
  can reorder entries relative to wall-clock expectations. No consumer relies
  on inbox order for correctness.
- **The provider seam.** `recordSendDuration` times validated input through
  persistence — exactly where a real provider call would slot in — so slow or
  failing sends already surface as latency today.

### Owner scoping (anti-IDOR)

Every customer-facing read and mutation of the inbox filters by `user_id`
(list, counts, mark all read); the single-notification paths (get, mark one
read) filter by `id` and `user_id` together. No inbox path fetches a
notification without the owner. The one owner-free lookup is the delivery-key replay on the trusted
send path ([Delivery semantics](#delivery-semantics--at-least-once-best-effort-never-blocking)). Enumeration
returns `404` uniformly.

### Bounded business metrics

`notification_read_total{mode=single|all}` distinguishes one-by-one reads
from bulk mark-all (a mark-all of 5 adds 5 under `mode=all`; idempotent
no-ops are not counted). `notification_send_duration_seconds{channel}` uses
the platform's SLO-tuned bucket boundaries as instrument advisories — the
obsx duration View only matches semconv HTTP/RPC instruments by name, and the
SDK's default buckets (sized for milliseconds) would collapse every sub-10s
send into the first bucket. Labels are bounded enumerable values (RFC-0017):
no ids, no recipient text.

## Callers & dependencies

| Direction | Peer | Transport | Purpose |
|-----------|------|-----------|---------|
| Inbound | Browser SPA via the edge | HTTP `/notification/v1/private/` | Inbox read + mark-read |
| Inbound | order-worker | gRPC `SendEmail` `:9090` | Fulfillment confirmation and receipt; refund notice from fulfillment compensation and from cancellation |
| Outbound | `notification` DB on platform-db | SQL via pooler | Only dependency — no east-west client calls |

Cluster gRPC address: `dns:///notification.notification.svc.cluster.local:9090`
(local-stack: `dns:///notification:9090`).

## Known gaps

- **`SendSMS` has no caller** — RPC and HTTP twin are implemented and tested
  but nothing dials them. Kept documented per platform policy (No caller).
- **Internal HTTP send twins have no caller** — machine producers use gRPC;
  the twins remain as transport parity, fenced off the edge.
- **No real email/SMS provider** — `status` is hardcoded `"sent"`; delivery
  is persistence. The latency histogram already wraps the seam.
- **`SendSMS` has no delivery key** — only `SendEmailRequest` carries
  `delivery_key`; an SMS send has no caller today, so nothing retries it.

## Operations

- **Ports & probes:** HTTP `:8080` (`/health`, `/ready`; readiness drains for
  `READINESS_DRAIN_DELAY`, default 5s); gRPC `:9090` — a second port on the
  same `notification` Service (the `duynh` chart renders one multi-port Service;
  the old headless `notification-grpc` twin was removed). The gRPC port is
  unauthenticated by design and fenced by the namespace NetworkPolicy;
  east-west mTLS is **Planned** (see
  [Service contracts](./README.md#service-contracts)).
- **Key env:** `PORT` (8080), `GRPC_PORT` (9090), `DB_*` (`DB_PASSWORD_FILE`:
  mounted runtime Secret, read per new connection; on the cluster it replaces
  `DB_PASSWORD`, rotated by OpenBAO — the first service on this pattern,
  ADR-025 pattern A), `OIDC_ISSUER`, `OIDC_AUDIENCE`, `OIDC_JWKS_URL`
  (pkg v0.37.0 — empty derives `<issuer>/protocol/openid-connect/certs`),
  `OTEL_COLLECTOR_ENDPOINT`, `PYROSCOPE_ENDPOINT`.
- **Observability:** obsx OTLP (RFC-0014) — traces, RED metrics, teed logs,
  plus the business metrics above. On-call signal: a rising
  `notification_send_duration_seconds` p99 with a healthy DB means the send
  path (future provider) is degrading, not the inbox.
- **Local-stack:** `notification` + `notification-migrate` + `notification-seed`
  (compose); edge `HTTPRoute api-notification` at `/notification/v1/private/`
  with the `jwt-edge` `SecurityPolicy`.
- **Smoke test via the local gateway:**

  ```bash
  # RFC-0024 P3: tokens are minted by the Keycloak realm (PKCE via the SPA —
  # log in at http://localhost:3001 as alice / password123 and copy the access
  # token from the browser session); auth-service tokens are no longer accepted.
  TOKEN=... # Keycloak realm access token (aud duynhlab-platform)
  curl -s http://localhost:8080/notification/v1/private/notifications/count \
    -H "Authorization: Bearer $TOKEN"
  ```

## Code map

Paths in [`duynhlab/notification-service`](https://github.com/duynhlab/notification-service). Transport peers call `logic/v1`; logic calls `core` only ([api.md § Inside Each Service](./api.md#inside-each-service)).

| Layer | Path | Notes |
|-------|------|-------|
| **Transport** | `internal/web/v1/handler.go` | HTTP handlers |
| | `internal/grpc/v1/server.go` | gRPC server |
| **logic** | `internal/logic/v1/service.go` | Business logic (shared by both transports) |
| | `internal/logic/v1/metrics.go` | Business metrics |
| **core** | `internal/core/domain/notification.go` | Domain model |
| | `internal/core/repository/notification.go` | Repository |
| **Platform** | `cmd/main.go` | Entrypoint + route registration |
| | `config/config.go` | Config (env contract) |
| | `db/migrations/sql/`, `db/seed/sql/` | Schema / seed |
| | `pkg/proto/notification/v1/notification.proto` | Proto |

## References

- [api.md](./api.md) — shared auth, error envelope, pagination, gRPC runtime model
- [workflows.md](./workflows.md) — workflow registry
- [temporal.md](./temporal.md) — saga theory + as-built steps
- [order.md](./order.md) — the orchestrator's contract
- [Service contracts](./README.md#service-contracts)
- [microservices.md](./microservices.md) — feature matrix
