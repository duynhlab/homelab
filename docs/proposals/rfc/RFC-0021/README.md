---
type: rfc
summary: "The proposal moves stock ownership out of Product and revises order processing and payment handling."
status: implemented
scope: platform-wide
research: "[./research.md](./research.md) — gate passed 2026-07-23"
created: "2026-07-23"
last_updated: "2026-08-25"
---

# RFC-0021: Platform overhaul: inventory extraction, order aggregate, payment hardening

> **Supersedes [RFC-0003](../RFC-0003/README.md)** (*Inventory ownership and stock
> semantics*), which ratified product-service as the inventory owner. RFC-0003's own
> Drawbacks section named this RFC's direction as the escalation path ("Alternative
> (b)": a dedicated inventory-service). RFC-0003 is retained as a pointer; its stock
> semantics (`available → reserved → sold/released`) carry forward into the inventory
> reservation FSM below.

## Prerequisites

- [x] [./research.md](./research.md) merged; [research review gate](./research.md#research-review-gate) ticked
- [x] Context7 audit complete (see research audit record)
- [x] Owner approved **ready for RFC** (2026-07-23)

## Summary

One umbrella program, three tracks, eight phases. Extract a dedicated
**`inventory-service`** as the sole authority for stock (warehouse, balance,
reservation, movement ledger) out of product-service via expand → migrate → contract;
**strengthen the Order domain** into a real aggregate (domain transition methods,
optimistic concurrency, status history, durable workflow-start outbox); **harden
Payment** for production ambiguity (provider-unknown state, payment attempts,
saga-path refund request IDs, windowed reconciliation with alerts, background-role
split). Temporal stays the orchestrator; no broker is introduced; every contract
change is additive first and removed only at usage zero.

## Motivation

Product-service owns two bounded contexts with opposite profiles: read-heavy catalog
and write/concurrency-heavy stock (`ReserveStock` decrements `stock_quantity` in
place). Order status is a two-transition enum with unconditional updates — no version
CAS, no history, no durable start record. Payment is strong (FSM + CAS, append-only
double-entry ledger, transactional outbox, webhook HMAC + dedupe) but cannot express
"provider outcome unknown", scans its full history every reconciliation pass, and has
no discrepancy alert. The 2026-07-23 code audit in [./research.md](./research.md)
verified all of this against fresh `main`.

### Goals

- Inventory is the only service that changes stock balances and reservations; Product
  is catalog/price-only. No oversell, no double-reserve, no double-commit — proven by
  DB constraints and concurrency tests.
- The order saga survives the migration: in-flight workflows complete on the old path
  (workflow versioning), new workflows use Inventory with `Commit` as a **mandatory
  forward** step after the `ConfirmOrder` pivot (long retries + alert + reconciler —
  never best-effort).
- Order transitions happen only through domain commands with optimistic concurrency
  and an auditable status history; a workflow-start outbox removes zombie-pending
  orders.
- Payment distinguishes definite failure from unknown outcome; refunds are
  request-level idempotent on every path; reconciliation is windowed and alerting.
- Every phase has an exit gate, baseline metrics, and a rollback path.

### Non-Goals

- **No SKU/variant model** — none exists today (`products.id` SERIAL int); the initial
  identity is `sku_id = product_id`. Variants are future work the `inventory.v1`
  contract must not block.
- **No multi-warehouse split fulfillment** — one default warehouse; one order is
  fulfilled by one warehouse (Shipping's `UNIQUE(order_id)` invariant stands).
- **No broker/Kafka** — outbox events keep their log publisher until a real consumer
  exists.
- **No reservation auto-expiry in v1** — `expires_at` is observability-only; a
  reconciler reports stale reservations; auto-expire waits for lease renewal (v2).
- **No `available_to_promise` from `incoming`** — no backorder/preorder contract.
- **No new Order statuses copying downstream state** — `PAID`/`RESERVED`/`SHIPPING`
  stay owned by Payment/Inventory/Shipping; UI progress uses a read projection.

## Proposal

### Data ownership after the overhaul

| Service | Owns | Must not own |
|---------|------|--------------|
| Product | Catalog, price, publish lifecycle, media, review aggregation | On-hand, reservations, warehouse allocation |
| Inventory *(new)* | Warehouse, balance, reservation, allocation, movement ledger, safety stock | Descriptions, selling price, order status |
| Checkout | Session, snapshot, totals, promo, confirm idempotency | Order rows, payment state, reservations |
| Order | Order aggregate, item/money snapshot, commercial lifecycle, workflow handoff | Payment ledger, stock balance, shipment state |
| Payment | Intent/attempt, provider reference, refunds, ledger, reconciliation | Order state, inventory state |
| Shipping | Quote authority, shipment lifecycle | Order commercial state, stock balance |
| Notification | Delivery/inbox records (delivery-key idempotent) | Order success/failure authority |

### Key decisions

| Question | Decision |
|----------|----------|
| Inventory identity | Opaque immutable `sku_id`; initially `sku_id = product_id` |
| Balance model | `on_hand`/`reserved`/`safety_stock` columns; `available_to_promise = max(0, on_hand − reserved − safety_stock)` derived, never stored as truth; movements ledger with separate `on_hand_delta`/`reserved_delta` |
| "Sold" | Not a balance bucket — commit does `on_hand −= q; reserved −= q` + a `SALE_COMMITTED` movement |
| Reservation FSM | `RESERVED → COMMITTED \| RELEASED \| EXPIRED`; replay-idempotent per transition; `reservation_id = order_id` with canonical request hash; same key + different payload → `IDEMPOTENCY_CONFLICT` |
| Reserve semantics | All-or-none transaction; deterministic single-warehouse allocation; stable lock order `(warehouse_id, sku_id)` |
| Backfill mapping | At the drained cutover: `on_hand = stock_quantity`, `reserved = 0`, `safety_stock = 0`. Product's `stock_reservations` is not read back — it has no commit/sold state, so `SUM(reserved)` conflates live holds with completed sales; the drain (not hold reconstruction) is what makes the snapshot correct |
| Checkout reads | Split one `GetProducts` call into `Product.BatchGetCurrentPrices` + `Inventory.CheckAvailability`; availability at checkout is a UX/revalidation gate — `Reserve` in the saga stays the correctness gate; Inventory timeout at confirm fails closed (`503`/retryable), never maps to out-of-stock |
| Saga pivot | `ConfirmOrder` (post-capture) stays the pivot; `CommitInventory` is post-pivot **mandatory forward** |
| Workflow migration | Versioned branch so open histories replay the Product path; mechanism resolved in phase 3: **Worker Deployment Versioning** ([ADR-030](../../adr/ADR-030-temporal-workflow-versioning/), live 2026-07-30 — workflows run `Pinned`, one worker manifest per build, activation via CronJob template) |
| Order status model | Add `CANCELLING`, `CANCELLED`, `MANUAL_REVIEW`, `COMPLETED` around the existing `PENDING/CONFIRMED/FAILED`; transitions only via domain methods + version CAS + `order_status_history`; processing stage is a projection, not `orders.status` |
| Workflow start | `fulfillment_start_requests` outbox + dispatcher as the authoritative safety net (opportunistic inline start kept for latency) |
| Payment write path | Order saga is the only Order-payment writer; browser `POST /payment/v1/private/payments` deprecates after usage-zero unless a standalone use case is claimed |
| Payment ambiguity | `PROCESSING` intent state + attempt `outcome_class` (`SUCCESS/BUSINESS_DECLINE/RETRYABLE_FAILURE/UNKNOWN`); `UNKNOWN` never auto-triggers the semantic opposite operation |
| Migration mode | Backfill + shadow reads + controlled cutover window; **no long-lived dual-write**; after write cutover, fix forward rather than roll back data authority |
| Feature flags | Enum values (`CHECKOUT_AVAILABILITY_SOURCE=product\|shadow\|inventory`, `ORDER_STOCK_PARTICIPANT=product\|inventory`, …), startup-validated fail-fast via a new shared pkg helper; every flag has an owner and a removal issue |
| Contracts | Additive `inventory.v1` package; Product stock RPCs/fields deprecated (`deprecated = true`, usage telemetry) and removed only at usage zero; Buf breaking check enforces |

### Alternatives

Rejected (full analysis in [./research.md § Alternatives](./research.md#alternatives)):
**(a)** keep RFC-0003's status quo — never exercises the extraction/versioning/
mandatory-forward patterns this platform exists to practice; **(c)** hybrid read-model —
adds a staleness boundary without solving write ownership; **split RFCs per track** —
owner chose one umbrella registry entry (2026-07-23), mitigated by per-phase gates.

## Architecture & Diagrams

**Target state — platform topology after the overhaul** (Inventory and its edges are
**planned**; everything else was deployed at the time of writing). The `Kong`
node is historical: [RFC-0024](../RFC-0024/README.md) replaced the edge with
Envoy Gateway ([ADR-044](../../adr/ADR-044-envoy-gateway-platform-edge/)) on
2026-08-11. Everything behind the edge is unchanged:

```mermaid
flowchart TB
    SPA["React SPA"] --> K["Kong"]

    subgraph Catalog["Catalog domain"]
      P["Product<br/>catalog + price"]
      R["Review"]
    end
    subgraph Commerce["Commerce domain"]
      C["Cart"]
      CK["Checkout"]
      O["Order"]
      W["Order Worker"]
    end
    subgraph Fulfillment["Fulfillment domain"]
      I["Inventory (planned)"]
      S["Shipping"]
    end
    subgraph Money["Money domain"]
      PAY["Payment"]
      PRV["Provider (mockpay)"]
    end
    N["Notification"]
    T["Temporal"]

    K --> P & C & CK & O & S & PAY & N
    P -->|"reviews soft-fail"| R
    P -.->|"availability enrichment soft-fail (planned)"| I
    CK -->|"GetCart"| C
    CK -->|"BatchGetCurrentPrices (planned)"| P
    CK -.->|"CheckAvailability (planned)"| I
    CK -->|"GetQuote"| S
    CK -->|"CreateOrder"| O
    O --> T --> W
    W -->|"Authorize/Capture/Void/Refund"| PAY
    W -.->|"Reserve/Release/Commit (planned)"| I
    W -->|"Create/Cancel shipment"| S
    W -->|"domain commands (in-process)"| O
    W -->|"delivery key (planned)"| N
    W -.->|"ClearCart best-effort"| C
    PAY --> PRV

    classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
    classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
    classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
    class K edge;
    class P,R,C,CK,O,S,PAY,N service;
    class W worker;
    class T platform;
    class SPA,PRV external;
    class I planned;
```

Legend: blue = edge, cyan = service, amber = worker, purple = platform, grey =
external, dashed = **planned**. Dotted edges are planned or best-effort (labelled).

**Target fulfillment flow** (compensation chain and step classes):

```mermaid
flowchart TD
    A["Authorize Payment"] --> B["Reserve Inventory (planned)"]
    B --> C["Create Shipment"]
    C --> D["Capture Payment"]
    D --> E{{"Confirm Order — PIVOT"}}
    E --> F["Commit Inventory (planned)<br/>mandatory forward"]
    F --> G["Notify + Receipt + ClearCart<br/>best effort"]
    G --> H["Complete"]

    A -. "decline/exhausted" .-> FA["Fail Order"]
    B -. "failure" .-> VB["Void Payment"]
    C -. "failure" .-> RC["Release Inventory (planned)"]
    D -. "definite failure" .-> CD["Cancel Shipment"]
    D -. "outcome unknown" .-> MR["Reconcile / MANUAL_REVIEW<br/>(planned) — no blind void"]
    E -. "failure" .-> RE["Refund Payment"]
    VB --> FA
    RC --> VB
    CD --> RC
    RE --> CD

    classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
    classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
    classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
    class A,C,D,E,G,H,VB,CD,RE,FA service;
    class B,F,RC,MR planned;
```

## Design Details

Summarized here; the mechanism deep-dive lives in [./research.md](./research.md).

- **Inventory service shape**: standard platform layout (`grpc/v1 → logic/v1 →
  core/domain → repository → Postgres`), reusing `pkg` helpers (`grpcx`, `dbx`, `obsx`,
  `idempotency`, `temporalx`). Admin operations are explicit commands
  (`ReceiveStock`, `AdjustOnHand`, `TransferStock`, `SetSafetyStock`, …) keyed by
  `command_id` — no generic "sync" that bypasses the movement ledger.
- **SQL backstops**: `CHECK` constraints (`on_hand ≥ 0`, `reserved ≥ 0`,
  `reserved ≤ on_hand`, `quantity > 0`), `UNIQUE(external_reference)`,
  `UNIQUE(command_id)`. Correctness never relies on in-memory locks.
- **Error taxonomy**: stable machine reasons over gRPC (`INSUFFICIENT_STOCK`,
  `IDEMPOTENCY_CONFLICT`, `INVALID_TRANSITION`, `CONCURRENCY_CONFLICT`, …) — requires
  the new shared gRPC error-reason convention in `pkg` (today stable codes exist only
  HTTP-side in `httpx`). Business rejections map to non-retryable Temporal errors.
- **Enable/disable**: every migration step is flag-gated with enum modes
  (`product|shadow|inventory`); invalid values fail startup; active mode is logged and
  exported as a bounded `mode` metric label. Read cutover rolls back by flag in
  minutes; write cutover follows the runbook (below).
- **Order aggregate**: additive schema (`version`, timestamps, failure/cancellation
  metadata, `order_status_history` with `UNIQUE(order_id, command_id)`); repository
  CAS `WHERE id = $1 AND status = $expected AND version = $expected`; deterministic
  command IDs from the workflow (`confirm:order-42`). The worker keeps its in-process
  repository access but goes through the same domain guards as the HTTP handler — no
  new pkg command RPCs (audit-confirmed unnecessary).
- **Payment additions are additive**: `payment_attempts` (partial unique index — at
  most one `CAPTURED` attempt per intent), `PROCESSING` state, operation-specific
  provider idempotency keys (adds the missing Capture/Void keys), saga-path
  `refund_request_id` (HTTP path already has it), windowed reconciliation
  (`from_time`/`through_time`/cursor + high-watermark) with `discrepancies>0` alerts.
  The stale single-replica premise in the payment manifest is corrected: the outbox
  relay is already `SKIP LOCKED`-safe; the reconciler gets a lease/leader instead.
- **Drawbacks accepted**: a new service/DB/NetworkPolicy/Kyverno surface and a new
  east-west hop on the money path; a short fulfillment pause during the write-cutover
  window; workflow versioning complexity carried until old histories drain; a
  temporary shadow-read cost at checkout.

## Security considerations

- Inventory gRPC is NetworkPolicy-fenced to the `checkout` and `order` namespaces
  (pod-scoped, copying the `allow-product-grpc` template); admin/ops surface is
  internal-only, never routed through Kong.
- New DB = a triplet (ExternalSecret + DatabaseRole + Database) on the existing
  `product-db` CNPG cluster; per-service credentials via ESO→OpenBAO; runtime role has
  no DDL; pg_hba allow line ordered before the trailing reject (first-match-wins).
- Kyverno admission unchanged and binding: pinned GHCR image, resources, probes, PSS
  restricted.
- No secrets/PAN in logs, span attributes, or workflow history; provider secrets stay
  in the secret manager; webhook HMAC + replay window unchanged.
- East-west mTLS remains [RFC-0020](../RFC-0020/)'s scope — NetworkPolicy is the
  guard here until it lands.

## Observability & SLO impact

- **New bounded metrics**: `inventory_reservation_total{operation,outcome}`,
  `inventory_check_total{outcome}`, `inventory_db_conflict_total{operation}`,
  `inventory_shadow_compare_total{result}`, `inventory_commit_lag_seconds`,
  `order_workflow_compensation_total{step,outcome}`, `fulfillment_start_outbox_pending`,
  `payment_reconciliation_discrepancies_total{class}`,
  `payment_provider_unknown_total{operation}`. No SKU/order/user IDs as labels.
- **New alerts (catalog + runbooks required)**: order CONFIRMED but reservation still
  RESERVED > 5 min; negative-ATP/constraint anomaly; compensation retry over SLA;
  start-outbox oldest age; reconciliation not running / discrepancies > 0; shadow
  mismatch (warning).
- **Starting SLO targets** (tuned after baseline): checkout confirm handoff 99.9%;
  Reserve p95 < 250 ms; confirmed→committed 99.9% < 5 min; oversell = 0; duplicate
  capture = 0.
- Phase 0 records a 7-day baseline (confirm success, reserve outcomes, workflow
  durations, compensation counts) so every later phase is judged against data.

## Rollout & rollback

| Phase | Delivers | Exit gate |
|-------|----------|-----------|
| 0 | Contracts (`inventory.v1` additive), enum-flag helper, gRPC error-reason convention, baseline metrics/tests | Buf breaking green; baseline recorded; rollback story per cutover written |
| 1 | inventory-service foundation (schema, Reserve/Release/Commit, availability reads, GitOps + local-stack) | No oversell/double-commit in concurrency tests; deployed but no live write traffic |
| 2 | Read path **prep**: backfill (`on_hand = stock_quantity`, `reserved = 0` at drained cutover), **structural** shadow reads, inventory-mode client wired behind the flag (stays `product`/`shadow` — **no read-authority change**) | Shadow structurally clean (every SKU known + sane ATP); read mechanics + rollback-by-flag proven |
| 3 | Write path **+ read flip**: versioned workflow, Inventory activities, `CommitInventory` mandatory forward, start outbox; **then** flip checkout reads to Inventory (canary→100%) once Inventory is live-written | Old histories replay green; new orders 100% Inventory **writes**; reads flipped with no oversell; commit-lag alert + reconciler live |
| 4 | Remove stock from Product (deprecate → usage-zero → drop schema/cache/RPCs) | Zero live callers of Product stock surface; docs/api updated |
| 5 | Order aggregate (domain methods, CAS, history, cancellation, legacy-create removal) | No generic status writes; legacy route usage zero then removed |
| 6 | Payment hardening (attempts, PROCESSING, refund IDs, windowed recon, role split) | No ambiguous timeout marked definite; recon alerting live |
| 7 | SLOs, runbooks, chaos drills, flag/debt cleanup | GameDay scenarios converge; all migration flags removed — first drill run recorded in [./gameday.md](./gameday.md) (all five converged; two operability claims falsified) |

**Write cutover** (phase 3) uses a controlled window: pause fulfillment starts → drain
in-flight stock activities → final delta backfill → verify ATP invariant → flip
`ORDER_STOCK_PARTICIPANT=inventory` → resume → smoke orders (success, insufficient,
decline, capture-fail, commit-retry) → observe ≥ 30–60 min.

**Read flip follows the write cutover, not phase 2.** Inventory receives no live
writes until phase 3, so through phase 2 its balances are the frozen backfill
snapshot — flipping checkout to *read* availability from Inventory in phase 2
would serve stale numbers (checkout availability is advisory per ADR-020, but a
frozen advisory gate is still wrong UX, and there is no Inventory `Reserve`
backstop before phase 3). Phase 2 therefore only runs **structural** shadow reads
(does Inventory know every SKU and answer sanely) and wires the inventory-mode
client behind the flag. Once the write cutover lands and Inventory reflects
real-time stock, flip reads `CHECKOUT_AVAILABILITY_SOURCE`: `shadow → canary →
inventory`, each nudge reversible by a one-line flag revert.

**Rollback stance**: read path rolls back by flag in minutes. After the write cutover,
rolling back data authority is unsafe once Inventory has taken live writes — stop new
workflows, keep compatible workers draining Inventory-version histories, and **fix
forward**; only roll back to the Product path if Product data was kept authoritative
per the cutover design. Old Product activities stay registered until open-workflow
count and retention hit zero.

## Testing / verification

- **Inventory**: transition/property tests for the FSM and ATP; repository concurrency
  races (last-unit contention, multi-line rollback, duplicate reserve, release-after-
  commit blocked); hot-SKU load with p95/p99 targets.
- **Workflow**: replay tests for old histories before every worker deploy; unit tests
  per failure point and compensation order; kill-the-worker chaos between activity
  commit and response; duplicate-start returns already-exists.
- **Cutover**: backfill dry-run report with `current_available == target_atp`
  assertion per SKU; shadow-compare metrics; smoke-order suite in the cutover runbook.
- **Payment**: lost-response idempotency (authorize/capture), duplicate/out-of-order
  webhooks, concurrent partial refunds capped at captured amount, append-only trigger
  tests, reconciliation window/cursor resume.
- **Platform**: `make validate` per PR; local-stack e2e audit (Phases A/B/C) for any
  gateway/compose-touching change; acceptance matrix (happy path through
  cancellation) executed before each phase exit.

## Implementation History

- 2026-07-23 — research gate passed (code audit + Context7); owner approved umbrella
  scope and RFC-0003 supersession; README published (provisional).
- 2026-07-24 → 2026-07-27 — **Phases 0–2 shipped**: contracts + flagx + error-reason
  convention; inventory-service deployed (schema, Reserve/Release/Commit,
  availability reads, GitOps + local-stack); backfill tooling + structural shadow
  reads + inventory-mode client behind the flag.
- 2026-07-28 → 2026-07-30 — **Phase 3 shipped end to end**: ADR-030 re-platform +
  Worker Deployment Versioning live (activation drill on the cluster); start
  outbox + inventory reconciler; participant resolved from the order's record
  (order-service v1.8.0); **W7 write cutover** (product stock frozen from first
  inventory write) and **W8 read cutover** (shadow → 20% keyed canary → 100%),
  thirteen write-migration alerts silent throughout.
- 2026-07-31 — Phase 4 opened: deprecation telemetry on Product's stock surface
  lands first; destructive steps stay gated on two weeks of zero usage (see
  [cutover-rollback.md § Contract removal](./cutover-rollback.md#contract-removal-phase-4--not-reversible-gated-so-it-never-needs-to-be)).
- 2026-08-04 → 2026-08-05 — **Phase 4 shipped: the contraction**. Stock is gone from
  product-service in code, in the contract, and in the schema — the one phase whose
  steps cannot be undone, so each one shipped only behind evidence that nothing
  depended on it.

  In removal order: the saga's product branch (order 1.13.0, refusing a
  product-participant history rather than silently re-routing it); the frozen fields
  in product's read contract (1.8.0) **after** the SPA moved to the `availability`
  block (frontend #81), never before; `ReserveStock`/`ReleaseStock`/`GetProducts` out
  of the contract itself (pkg v0.33.0/v0.34.0, product 1.7.0/1.8.0); checkout's
  product-availability fallback and its canary flags, leaving inventory as the single
  authority that fails **closed** with a retryable 503 (0.5.0/0.5.1); inventory's own
  phase-2 `backfill` subcommand and its `PRODUCT_DB_*` credential surface (0.3.0);
  and finally the schema — migration `000006` revoking the cross-service grant and
  dropping `stock_reservations` and `products.stock_quantity` (1.10.0), with the
  `pg_hba` line and the suspended backfill CronJob removed in the same wave
  (homelab #663–#665).

  Gate 1 (two weeks of zero deprecation telemetry) was **waived** by the owner in
  favour of code evidence, and the waiver says what can no longer be checked. Gate 3
  (backup + restore test) was **satisfied with evidence** rather than waived — the
  full backup → up → down → restore → up cycle, recorded in
  [cutover-rollback.md](./cutover-rollback.md).

  Four production-shaped bugs came from execution, not review. A refusal placed
  before the already-exists check made checkout retry forever and mint a second
  order — double authorize and capture. Three reconcilers ran at once because
  side-by-side worker builds multiply singleton roles; found by running the rollout,
  not by reading the manifests. A draining build's dispatcher started what Current
  refuses, closing the row `DISPATCHED` while the new build panicked unwatched. And
  an unsellable line filtered out of the merged catalog view produced a
  "retry with the same key" 503 for a deterministic condition, wedging the session at
  `confirming`. A fifth was self-inflicted and instructive: 22 negative assertions in
  the saga suite were **vacuous** (`env.AssertNotCalled` is a no-op in temporal SDK
  v1.45.0), including one added in the same PR — converting them to registered
  refusals immediately exposed a contradictory pair. Two more came from an
  adversarial security review of the final migration: `REVOKE CONNECT` is not a
  boundary at all (Postgres grants it to PUBLIC by default, measured), and deleting a
  subcommand's `case` let the retired verb fall through to serving the app.

  The lesson recorded here: **a removal is only as safe as the evidence that nothing
  reads it, and a signal that stops existing goes blind rather than quiet.** Every
  metric, rule, and dashboard panel retired in this phase was either replaced by a
  live signal or explicitly labelled *no data is expected*.

- 2026-07-31 → 2026-08-01 — **Phase 5 shipped: the order aggregate**
  ([ADR-033](../../adr/ADR-033-order-status-cancellation/)). Seven-state FSM +
  CAS command path + append-only status history (order-service v1.9.0–v1.9.3);
  saga rewrite onto domain commands, processing projection, customer cancel
  API + `CancellationWorkflow`, `/details` expansion, gen-2 replay corpus
  (v1.10.0, worker build `order-worker-1-10-0` staged in homelab #640);
  generic `UpdateStatus` deleted (v1.10.1), vocabulary CHECK + seed normalize
  (v1.10.2), legacy REST create removed with evidence gate (v1.11.0);
  phase-5 alerts + 4 runbooks (homelab #639); cancel UI (frontend #79).
  Live e2e: happy/declined/shipment-failed/compensation-exhausted funnels,
  cancel-to-refund on both stock branches, operator resolve drill.
- 2026-08-02 → 2026-08-04 — **Phase 6 shipped: payment can be unsure, and stop
  being unsure** ([ADR-034](../../adr/ADR-034-provider-outcome-ambiguity/),
  [ADR-035](../../adr/ADR-035-windowed-reconciliation/),
  [ADR-036](../../adr/ADR-036-single-writer-lease/),
  [ADR-037](../../adr/ADR-037-per-request-refund-identity/)). The exit gate —
  *no ambiguous timeout marked definite; recon alerting live* — is met.

  An UNKNOWN provider outcome no longer triggers the semantic opposite operation:
  the intent parks in `processing`, the round-trip lands in `payment_attempts`
  with the key it used, and resolution re-asks the same question under that same
  key — on the request path, so a caller retrying is what un-parks it, and on a
  bounded one-minute sweep for the doubt nobody retries (payment #47–#50). Refund
  identity moved to the caller, so an order can owe both a compensation and a
  cancellation remainder instead of the second being rejected outright
  (pkg v0.32.0, payment #51, order #169). Reconciliation is bounded to a window
  asked of **both** sides, with a completion-gated high-watermark, and runs under a
  cross-process advisory lease (payment #52–#53). Payment gained its first alert
  rules at all — six, plus six runbooks, catalog §9b and eight metrics rows
  (homelab #646). order-service fails closed on a `processing` payment (#168).

  Three adversarial review rounds and a cross-model pass found eight critical
  defects in the first cut, every one reproduced by execution before it was fixed:
  a fresh caller key re-charging a parked card, a `processing` refund that could
  never be settled, a released refund reserve admitting a second payout, four
  parks with no escape, a park failure reported as a rejection the saga
  compensates on, resolution that doubled its provider calls every retry, a
  resolver race answered as a permanent rejection, and a park with no evidence
  that only manual SQL could clear. Two more surfaced from writing the tests
  themselves: pgxpool panics on a double connection release, and a connection
  whose unlock failed would hand the "held" lease to the next pass on the same
  session. The lesson recorded in the ADRs is that the escape must ship with the
  trap — a slice that adds half the mechanism is more dangerous than the bug it
  replaces.

- 2026-08-05 → 2026-08-06 — **P7 landed, RFC implemented.** The exit gate —
  *GameDay scenarios converge; all migration flags removed* — is met on both halves,
  and neither half was a formality.

  **Flags.** `ORDER_STOCK_PARTICIPANT`, `CHECKOUT_AVAILABILITY_SOURCE` and
  `PRODUCT_AVAILABILITY_SOURCE` are gone from every config; only comments remain. All
  three had defaulted to `product` — the authority being removed — so each removal was
  also the removal of a trap: dropping a manifest input while the old binary served
  would have handed authority back to the frozen column. The rule that came out of it
  is recorded in the pins themselves: **the image pin and the input removal ride in one
  commit**, because env and image share a Deployment template.

  **GameDay** ([./gameday.md](./gameday.md)) — five faults on the live cluster, judged
  on data convergence rather than service recovery. Three claims held (fail-closed
  availability including the previously untested recovery half; kill-the-worker
  durability with every side effect exactly once; a lost provider response re-asked and
  closed **under the same key**). Two were **falsified**, which is the reason the drill
  was worth running: the standing `PaymentReconciliationDiscrepancy` was a *false
  positive* — mockpay had been pinned at `1.0.0` since #438 while payment reached
  `1.5.0`, and `1.0.0` discards the `from`/`to` bounds, so windowed reconciliation
  (ADR-035) compared a bounded internal set against the **whole** provider ledger; and
  the documented `-rw` failover sub-step of `< 5 s` measured **10.9 s** (the overall
  RTO held: 11.4 s against a documented `< 30 s`, RPO 0 across 24 orders).

  Four things were wrong in ways only execution finds. `kubectl cnpg switchover`, the
  DR command written into **four** files, **does not exist** — the plugin has `promote`.
  The discrepancy runbook's first diagnosis query had never been run (wrong column
  names). A planned switchover always trips a critical WAL-archive alert for 30
  minutes. And the version skew had quietly made phase 6's documented provider-timeout
  fault **uninjectable in the cluster** — its matrix had only ever been verified on
  local-stack, while the phase-7 gate is a cluster gate.

  **SLOs** (homelab #675). The 33 chart-rendered SLOs existed but had never been
  exercised, and exercising them found three defects. Inventory's three SLOs were
  **dead, not mis-scoped**: it is gRPC-only, emits no HTTP RED series at all, so each
  was a 0/0 ratio with no SLI, no budget and no alert that could ever fire — while
  `kubectl get psl` reported `3/3 READY`. It now has a hand-written gRPC
  `PrometheusServiceLevel` on this RFC's own targets (`Reserve` p95 < 250 ms). One
  incident also paged twice: a deliberate fail-closed 503 burns the availability budget
  (correctly — a failed request is a failed request) *and* tripped the generic burn-rate
  page next to the precise alert that names the SKU and the fix. The generic page is now
  inhibited by the precise one, scoped to that service and those two SLOs, with the
  ticket alert kept so the budget record survives.

  Spawned ADRs, all **Accepted / Adoption Complete**:
  [ADR-027](../../adr/ADR-027-inventory-sole-stock-authority/) ·
  [ADR-028](../../adr/ADR-028-inventory-reservation-model/) ·
  [ADR-029](../../adr/ADR-029-enum-feature-flag-helper/) ·
  [ADR-030](../../adr/ADR-030-temporal-workflow-versioning/) ·
  [ADR-031](../../adr/ADR-031-fulfillment-start-outbox/) ·
  [ADR-033](../../adr/ADR-033-order-status-cancellation/) ·
  [ADR-034](../../adr/ADR-034-provider-outcome-ambiguity/) ·
  [ADR-035](../../adr/ADR-035-windowed-reconciliation/) ·
  [ADR-036](../../adr/ADR-036-single-writer-lease/) ·
  [ADR-037](../../adr/ADR-037-per-request-refund-identity/).

  **Deferred / tracked** — closing this RFC does not close these, and they are listed
  rather than left implied:
  - ~~Checkout answers a bare `500` with no `Retry-After` when its own database fails
    over~~ — **resolved 2026-08-07**: checkout 0.6.1 classifies datastore failures at
    the repository boundary and answers `503` + `Retry-After: 2` on every session
    endpoint, including mid-confirm (checkout-service PR #47; same-key retry after
    recovery proven to create exactly one order).
  - **`inventory.v1/CheckAvailability` still cannot express "no data for this SKU"** at
    the *reservation* layer; only the availability read gained `unknown_sku_ids`.
  - ~~G1's readings are pre-fix~~ — **resolved 2026-08-07: G1 re-run, inhibition
    verified.** With `CheckoutAvailabilityErrors` firing (10:11:39Z, 11 m 26 s
    after sustained fail-closed traffic began — matching the original 11 m 22 s),
    Alertmanager showed checkout's Sloth **page** alerts for availability and
    error-rate `state=suppressed, inhibitedBy=1`, their **ticket** twins still
    `active` (the budget record survives), and another service's page
    (`AuthHighLatency`) untouched — the `equal: ['service']` scoping holds.
    Budget still burning (`slo:sli_error:ratio_rate5m{...availability} = 1`).
    Exactly one page for one incident. **New finding from the re-run:** a BURST
    of fail-closed traffic can never fire this alert, because the rate window
    `[10m]` and the debounce `for: 10m` are the same length — a short burst
    leaves the window exactly as the debounce matures (measured: a ~30 s burst
    left the alert inactive for 14 minutes with the ratio back to 0). The
    gameday's caveat was about volume; this is about duration, and it is the
    sharper trap for anyone reproducing the incident with a quick loop.
  - ~~G2b was not reachable as designed~~ — **resolved 2026-08-07.** order 1.13.2
    added `ORDER_FAULT_COMMIT_PAUSE` (GameDay-only, default off, fail-fast parsed,
    ctx-aware, success-path only), which holds `CommitInventory` between the
    durable server-side commit and the activity result. With a 25 s pause the
    worker was force-deleted inside that window; on replay `inventory_movements`
    recorded **SALE_COMMITTED exactly twice for two orders** (one per order, no
    double commit), `order_status_history` held a single `pending → confirmed`
    row, and the order reached terminal `completed`. Mandatory-forward commit is
    genuinely replay-idempotent under the interleaving it claims to survive.
  - **Chaos tooling** (Litmus / Chaos Mesh) stays the backlog candidate it already was,
    and the **database** drill calendar stays [RFC-0007](../RFC-0007/)'s. This RFC owns
    the application-level scenarios it ran, nothing more.
  - ~~The reconciler never verifies that the provider honoured the window~~ —
    **resolved 2026-08-07 (payment 1.5.2).** Each provider transaction is checked
    against the requested half-open `[from, through)` window; violating rows are
    excluded from classification (so they cannot manufacture phantom
    `missing_internal`), counted in
    `payment_reconciliation_window_violations_total`, and the watermark is held so
    the window is re-covered. `PaymentReconciliationWindowViolation` (warning)
    makes the refusal visible, with a runbook.

## Related

- [./research.md](./research.md) — plain-language research, code audit, Context7 trail
- [./cutover-rollback.md](./cutover-rollback.md) — per-cutover rollback story (RUNBOOK-007 seed)
- [./gameday.md](./gameday.md) — phase-7 GameDay drill record (first run 2026-08-06: five faults, data-convergence evidence, falsified claims)
- Phase-0 baseline was verified against local-stack via the [Phase A/B/C release audit](../../../../local-stack/docs/e2e-audit.md) — the canonical, tracked e2e gate.
- [RFC-0003](../RFC-0003/README.md) — superseded by this RFC
- [RFC-0001](../RFC-0001/) — saga foundations · [RFC-0010](../RFC-0010/) + ADR-007..012 — payment base
- [RFC-0015](../RFC-0015/) + ADR-018/019/020 — checkout/order handoff invariants
- [RFC-0020](../RFC-0020/) — east-west TLS. Named here as a phase-7 dependency while
  phase 7 was scoped as "production hardening"; it is **not** one. Nothing in this
  RFC's thesis waits on mTLS, the `:9090` surfaces are NetworkPolicy-fenced today, and
  gating this RFC on another `provisional` one would keep it open indefinitely. Tracked
  there, not here.
- As-built contracts this RFC rewrote: [inventory.md](../../../api/inventory.md) ·
  [product.md](../../../api/product.md) · [order.md](../../../api/order.md) ·
  [checkout.md](../../../api/checkout.md) · [payments.md](../../../api/payments.md) ·
  [temporal.md](../../../api/temporal.md)
- ADRs spawned: ADR-027…033 (inventory authority, reservation model, flag helper,
  workflow versioning, start outbox, order status model) and ADR-034…037
  (provider-outcome ambiguity, windowed reconciliation, single-writer lease,
  refund identity)
