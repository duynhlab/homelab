# RFC-0035 — Research: an application event bus on Apache Kafka

| | |
|---|---|
| **RFC** | RFC-0035 |
| **Status** | researching |
| **Scope** | platform-wide |
| **Created** | 2026-12-17 |
| **Last updated** | 2026-12-21 |

> **Research only.** Nothing described here is deployed: there is no broker, no
> operator, no topic and no Kafka client in any service. This file explains how
> an event bus works, what it would cost on this platform, and which choices the
> RFC has to make. It does **not** decide them, and it changes no manifest.
>
> **Primary use-case direction: Kafka (owner preference, 2026-12-17).** RabbitMQ
> (quorum queues and streams) is **not rejected**: the owner sees the two brokers
> as able to run side by side, but memory on Kind is limited, so one is installed
> first and that one is Kafka. RabbitMQ is compared inside this same file wherever
> the mechanism differs, including what would justify adding it later. Every
> option below has a cost, and the cost is stated next to it.
>
> **Owner answers, 2026-12-17 and 2026-12-18:** recorded under [Open questions](#open-questions).
> local-stack runs Kafka first; Kind follows later through an operator.
>
> **Revised 2026-12-21 after an independent review** (owner-approved): the first
> problem is now the customer notices of an order (confirmation and receipt
> on `order.confirmed` rather than `payment.captured`, and, after a third
> review, the refund notice too); the saga's
> notification steps already carry an idempotency key; and the failure, retry,
> rollback and gate design was tightened. The changes are listed under
> [Revised after review](#revised-after-review--2026-12-21).

---

## Table of contents

1. [Problem statement](#problem-statement)
2. [Reading path](#reading-path)
3. [What an application event bus on Kafka is](#what-an-application-event-bus-on-kafka-is)
4. [Core components](#core-components)
5. [Core mechanism](#core-mechanism)
6. [Glossary](#glossary)
7. [Worked examples](#worked-examples)
8. [vs platform as-built](#vs-platform-as-built)
9. [Integration paths](#integration-paths)
10. [Candidate design from the owner's answers](#candidate-design-from-the-owners-answers)
11. [Alternatives](#alternatives)
12. [Open questions](#open-questions)
13. [FAQ](#faq)
14. [References](#references)
15. [Context7 audit log](#context7-audit-log)
16. [Research review gate](#research-review-gate)

---

## Problem statement

### Real-world trigger

| | |
|---|---|
| **Situation** | A design review asks: "payment has captured the money — who else needs to know, and how do they find out?" Today the only answer is "add another activity to the order saga". Payment already writes `payment.captured`, `payment.refunded` and `payment.capture_reversed` into a transactional outbox in the same transaction as the ledger posting, but the relay's sink is a log line ([`docs/api/payments.md`](../../../api/payments.md), `payment-service/cmd/main.go`). The events are produced correctly and then go nowhere. Three design records deferred the broker on purpose, each waiting for "a real consumer" ([RFC-0015 Non-Goals](../RFC-0015/README.md), [RFC-0021](../RFC-0021/README.md), [ADR-066 revisit triggers](../../adr/ADR-066-adopt-peerdb-for-commerce-cdc/README.md)). |
| **Who feels it** | Service authors (every new reaction to a business fact means editing and re-versioning the order workflow), platform and on-call (no place to replay "what happened to order N" outside Temporal history and ClickHouse), and the owner as operator-in-training: running a replicated log, its failure modes and its upgrade path is a production skill the platform does not exercise yet. |
| **Why now** | The outbox half exists and is unused; the order workflows' notification steps pay orchestration cost for best-effort work (their duplicate sends were already closed by a delivery key in 2026-07, see [vs platform as-built](#vs-platform-as-built)); the platform now has the pieces a broker needs around it (KEDA, internal CA, object storage, CDC alerts). The owner asked for the research with Kafka as the primary direction. |
| **If we do nothing** | The saga keeps growing by one activity per interested party, and each removal costs a new worker build plus a drain ([ADR-030](../../adr/ADR-030-temporal-workflow-versioning/README.md), [ADR-054](../../adr/ADR-054-temporal-worker-controller/README.md)). The payment outbox stays an unproven half-pattern: its relay holds a database transaction across the publish, which is harmless for a log sink and wrong for a network sink, and nobody finds out until a broker is attached. The platform never rehearses consumer lag, poison messages, rebalances or broker loss. |

> **In plain terms:** services already write down "this happened" reliably, but
> nobody can subscribe to it. We want to learn what it takes to let other services
> react to those facts without bolting every reaction onto the checkout workflow —
> and to be honest about what a broker costs to run.

**Concrete triggers already in the tree:**

- **Design review:** RFC-0015 names the confirm pivot as "a natural outbox/publish
  point later" and defers the bus to a future RFC. This is that RFC's research.
- **Latent defect:** `payment-service/internal/logic/v1/outbox_relay.go` documents
  its own caveat — the claim transaction (row locks plus a pool connection) stays
  open across delivery for up to `claimBudget = 30s`. The comment says to
  reconsider before swapping the sink.
- **Toil:** removing or reordering a saga activity is a Pinned-version rollout, not
  a config change. Post-pivot steps that are "best-effort, no compensation" pay
  orchestration cost for no orchestration benefit.
- **Operability gap:** no payment-outbox age metric or alert exists (the order
  outboxes have both, in
  [`rfc0021-write-migration.yaml`](../../../../kubernetes/infra/configs/observability/metrics/prometheusrules/microservices/rfc0021-write-migration.yaml)
  and [`rfc0021-phase5.yaml`](../../../../kubernetes/infra/configs/observability/metrics/prometheusrules/microservices/rfc0021-phase5.yaml)).
  Checked by grep on 2026-12-17.

### What homelab practice proves

- Whether a three-node KRaft Kafka cluster run by an operator **fits on Kind next
  to everything else**. Memory is the stated constraint and the open number: it
  must be measured, not estimated ([what to measure](#memory-what-to-measure)).
  [`docs/platform/setup.md`](../../../platform/setup.md) records about 20 GB
  available to Kind once the host's ZFS ARC is capped (measured 2026-10-18).
- Whether the **outbox → broker → idempotent consumer** chain holds under the
  failures that matter: broker kill mid-publish, consumer crash between side
  effect and offset commit, poison message, rebalance during processing, relay
  crash between publish and mark.
- Whether topics, users and ACLs can be **declared in Git and owned by the
  platform**, the way database roles are ([ADR-088](../../adr/ADR-088-platform-owns-database-authorization/README.md)),
  so a service repository only produces and consumes.
- Whether taking `SendNotification` / `SendReceipt` out of the saga is a net
  simplification once their existing delivery-key idempotency is carried over,
  or just moves their failures somewhere harder to see.
- Whether the first producer and consumer can be written so that a **second
  broker could be added later without rewriting them**
  ([designing for coexistence](#designing-for-coexistence-now)).
- What a bus adds to the E2E release audit, and whether the gate stays runnable on
  one machine.

---

## Reading path

Suggested order through this file:

1. [What an application event bus on Kafka is](#what-an-application-event-bus-on-kafka-is) → [Core mechanism](#core-mechanism)
2. [vs platform as-built](#vs-platform-as-built) → [Integration paths](#integration-paths) → [Alternatives](#alternatives)
3. [Open questions](#open-questions) → [FAQ](#faq) → [Research review gate](#research-review-gate)

If you only have ten minutes: read
[Candidate design from the owner's answers](#candidate-design-from-the-owners-answers)
(the first problem, the order-service refactor it needs and the key
lifecycle), the [removal gate G1–G9](#raised-by-the-answers--settled-2026-12-18),
then [Revised after review](#revised-after-review--2026-12-21), then
[Open questions](#open-questions).

---

## What an application event bus on Kafka is

An **application event bus** is shared infrastructure where a service publishes a
**fact that already committed** in its own database ("payment 42 was captured"),
and any number of other services read that fact later, at their own pace, without
the publisher knowing who they are.

**Apache Kafka** implements the bus as a **replicated, append-only log**. A topic
is split into partitions; each partition is an ordered file that brokers append to
and replicate. Reading does not remove anything: a consumer is just a position (an
**offset**) in the log, so two consumer groups read the same records independently,
and a new group can start from the beginning and replay history for as long as the
retention policy keeps it.

That is the property none of the platform's current components has. It is also the
source of Kafka's two best-known costs: ordering exists only **inside one
partition**, and a slow or failing record blocks everything behind it in that
partition.

> **In plain terms:** Kafka is a shared, durable notebook. Writers only ever add
> lines at the bottom. Each reader keeps its own bookmark. Nobody tears pages out
> when they finish reading; old pages are thrown away on a schedule.

### What may travel on the bus

This is the first decision, because it sets the boundary with Temporal.

| Kind of message | Example | Who decides what happens next | Fits the bus? |
|---|---|---|---|
| **Fact / domain event** (past tense, already committed) | `payment.captured`, `order.confirmed` | Each consumer, independently | Yes — this is the bus's job |
| **Command with compensation or an awaited outcome** | `CapturePayment`, `ReserveInventory` | The sender, who needs the outcome | No — on this platform that is a saga activity or a gRPC call |
| **Asynchronous command** (one receiver, no compensation, no awaited answer) | "send this email" | The receiving service | Yes, on a command topic the receiver owns (owner answer 4) |
| **Notification intent** (a fact that one specific consumer turns into a side effect) | "order 42 confirmed" → email | The notification consumer | Yes, with an idempotent consumer |
| **State snapshot** (latest value per key) | "product 7 now costs 12.00" | Readers that rebuild a view | Yes, on a compacted topic |

The cost of allowing **commands** on the bus is that the business flow becomes
choreography: no single place describes what a checkout does, and compensation
order becomes emergent. [ADR-001](../../adr/ADR-001-adopt-temporal-for-order-fulfillment/README.md)
rejected exactly that for order fulfilment. The cost of **facts only** is that
anything needing a reply still needs a second mechanism, so the platform runs both.

> **In plain terms:** the bus carries announcements, and the occasional
> fire-and-forget request. "The payment went through" is an announcement. "Charge
> this card and tell me if it worked" is an order that needs an answer, and those
> stay with the workflow engine.

---

## Core components

| Component | Role |
|-----------|------|
| **Broker** | A Kafka server that stores partitions and serves produce and fetch requests. |
| **Controller (KRaft)** | A Kafka server that holds cluster metadata in a Raft quorum. Kafka 4.0 removed ZooKeeper entirely; KRaft is the only mode. |
| **Topic / partition** | A named log, split into ordered partitions. Ordering is per partition. |
| **Replica / ISR** | Each partition has a leader and followers. The in-sync replica set (ISR) is the leader plus the followers that are caught up; with RF 1 it is the leader alone. |
| **Producer** | A client that appends records. Idempotence is on by default in the Java client (Kafka 3.0+) and in franz-go; other clients must be checked one by one. |
| **Consumer group** | Clients sharing one group id; each partition is assigned to exactly one member, and the group's committed offset is stored in Kafka. |
| **Share group** | A newer group kind (KIP-932, "queues for Kafka") with per-record acknowledgement and delivery counting; several members may read one partition. |
| **Transactional outbox** | A table written in the same database transaction as the business change. A relay or a CDC connector moves its rows to the broker. |
| **Retry / dead-letter topic** | Ordinary topics that an application writes failed records to. Kafka consumer groups have no built-in equivalent. |
| **Strimzi** | A Kubernetes operator that runs Kafka from custom resources: `Kafka`, `KafkaNodePool`, `KafkaTopic`, `KafkaUser`. |
| **Schema registry** (optional) | A service that stores message schemas and rejects incompatible schema registrations. The broker does not inspect record bytes, so a producer that bypasses the registry can still write anything. |

---

## Core mechanism

### The log, partitions and consumer groups

*Mechanism — how one topic is stored and how two independent groups read it.
Reference, not deployed: the topic and group names illustrate the mechanism and
are not the candidate design, whose first topic is `order.orders.events.v1`.*

```mermaid
flowchart LR
  P["Producer<br/>key = payment_id"]

  subgraph topic ["Topic payments.events (3 partitions, RF 3)"]
    direction TB
    P0[("partition 0<br/>leader on broker 1")]
    P1[("partition 1<br/>leader on broker 2")]
    P2[("partition 2<br/>leader on broker 3")]
  end

  subgraph ga ["Consumer group: notification"]
    A1["member a1<br/>owns p0, p1"]
    A2["member a2<br/>owns p2"]
  end

  subgraph gb ["Consumer group: order-timeline"]
    B1["member b1<br/>owns p0, p1, p2"]
  end

  OFF[("__consumer_offsets<br/>one offset per group and partition")]

  P -->|"hash of key picks the partition"| P0
  P --> P1
  P --> P2
  P0 --> A1
  P1 --> A1
  P2 --> A2
  P0 --> B1
  P1 --> B1
  P2 --> B1
  A1 -.->|"commit offset"| OFF
  A2 -.->|"commit offset"| OFF
  B1 -.->|"commit offset"| OFF

  classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
  classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
  classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
  class P service;
  class A1,A2,B1 worker;
  class P0,P1,P2,OFF data;
```

Four consequences follow directly from this picture:

1. **Ordering is per partition, and therefore per key within one topic.** Kafka
   orders records within a partition. Records with the same key land in the same
   partition, as long as every producer serializes the key the same way, uses
   the same partitioner and the partition count does not change, so they are read
   in order. Different keys may share a partition, but an application must not
   depend on that coincidence; records in different partitions, and in different
   topics even with the same key, have no order between them.
2. **Parallelism is capped by the partition count.** A consumer group cannot use
   more members than partitions; the extra members sit idle. (Share groups lift
   this cap — see below.)
3. **Groups are independent.** `order-timeline` falling an hour behind does not
   slow `notification`, and neither affects the producer.
4. **The partition count is hard to change later.** Kafka's operations guide
   states that adding partitions changes the `hash(key) % partitions` mapping, so
   the same key may move to another partition, and existing data is not
   redistributed. Per-key ordering breaks across the change.

> **In plain terms:** a topic is several notebooks. Lines about the same payment
> always go in the same notebook, so they stay in order. Each team of readers
> splits the notebooks among its members and bookmarks each one separately.

### Durability: replication, not fsync

*Mechanism — what "acknowledged" means when a producer uses `acks=all`.
Reference, not deployed.*

```mermaid
sequenceDiagram
    participant R as Outbox relay (producer)
    participant L as Broker 1 (leader)
    participant F2 as Broker 2 (follower)
    participant F3 as Broker 3 (follower)

    R->>L: produce(record, acks=all, idempotent)
    L->>L: append to the page cache (no fsync)
    F2->>L: fetch
    F3->>L: fetch
    Note over L,F3: ISR = {1,2,3}, so acks=all waits for all three.<br/>min.insync.replicas=2 only says how small the ISR<br/>may shrink before writes are refused
    L-->>R: ack (offset 1041)
    Note over R: only now may the relay mark the outbox row published

    Note over L: Broker 1 dies
    Note over F2,F3: a follower in the ISR becomes leader after an election,<br/>writes pause briefly. Offset 1041 survives
    R->>F2: retry of an unacked batch
    Note over F2: producer id + sequence number → duplicate dropped
```

Kafka's own hardware guide says durability "does not require syncing data to
disk", and recommends the default flush settings "which disable application fsync
entirely": a failed node recovers from its replicas. That is a deliberate trade.
It is cheap and fast, and it means an acknowledged record may exist only in the
page cache of the in-sync replicas. A correlated loss of power across all of them
can lose it. On a single Kind host every "broker" shares one kernel and one disk,
so **replication on Kind teaches the mechanism but does not provide the
durability** — a host crash is a correlated failure by construction.

The settings that make `acks=all` mean something:

| Setting | Verified default | What changing it costs |
|---|---|---|
| Producer `acks` | `all` (Kafka 4.3 producer configs) | `1` is faster and loses acknowledged writes on leader failure |
| Producer `enable.idempotence` | `true` | Turning it off re-opens duplicates on retry |
| Topic `min.insync.replicas` | `1` (Kafka's resiliency table recommends `2`) | At `1`, once lagging followers drop out of the ISR, `acks=all` is satisfied by the leader alone. At `2` with RF 3, losing two brokers stops writes instead of risking loss |
| Replication factor | chosen per topic | RF 3 stores everything three times; RF 1 means a broker restart is an outage for that partition |
| Unclean leader election | off is the durable choice | Turning it on trades lost records for availability |

> **In plain terms:** Kafka keeps your record safe by copying it to other brokers
> quickly, not by forcing it onto a disk first. That only protects you if the
> copies cannot all fail together — and on one laptop they can.

### Exactly-once: where it applies and where it stops

Kafka has three separate mechanisms that are often blurred together:

| Mechanism | Guarantee | Boundary |
|---|---|---|
| **Idempotent producer** | A retried produce request does not create a duplicate in the log (broker dedupes by producer id and sequence number). | One producer session, one partition. A relay that crashes after the broker acked but before it marked the outbox row will publish again with a **new** producer session — that duplicate is not removed. |
| **Transactions** | A producer writes to several partitions atomically, and can commit the consumer's offsets in the same transaction. | Kafka-to-Kafka only, and only when every part is configured for it: a `transactional.id`, offsets committed through the transaction, and readers set to `isolation.level=read_committed` (the default is `read_uncommitted`). Kafka's design guide notes "it is only the producer which is transactional". |
| **Exactly-once processing** (consume → transform → produce) | Read from Kafka, write to Kafka, each input counted once. | Stops at the first external system. |

This platform's consumers write to **PostgreSQL** and call other services, so the
Kafka transaction cannot cover the side effect. Kafka's design guide gives the
general answer for that case: let the consumer store its position **in the same
place as its output**. In practice that is the pattern used everywhere here:

- **Producer side — transactional outbox.** The business row and the event row
  commit in one PostgreSQL transaction. Publishing is at-least-once.
- **Consumer side — inbox / dedupe table.** The consumer inserts the event id
  into a `processed_events` table **in the same transaction** as its own write.
  A duplicate hits the unique key and is skipped.

The result is *effectively-once* for database side effects. For a side effect
that is not transactional (sending an email through a provider), the only tools
are a provider-side idempotency key or accepting a rare duplicate.

> **In plain terms:** "exactly once" is true inside Kafka. The moment a message
> causes a database write or an email, you are back to "at least once, and the
> receiver ignores repeats". Plan for repeats; do not try to prevent them.

### Outbox to Kafka: three ways to move the rows

The payment relay today claims rows with `FOR UPDATE SKIP LOCKED`, calls
`Publish` for each, and marks them published — all inside one transaction
(`payment-service/internal/core/repository/outbox_repository.go`). Three shapes
are available once the sink is a network broker.

| Shape | How it works | Cost |
|---|---|---|
| **A. Polling relay, transaction held across publish** (as-built shape) | Lock rows, publish, mark, commit. | Holds row locks and a pool connection during network I/O. A slow or unreachable broker pins connections for up to `claimBudget` (30 s) per batch and can starve the request path. The relay's own comment flags this. |
| **B. Polling relay, claim column + short transactions** | Tx 1: stamp a batch with `claimed_by` / `claimed_until` and commit. Publish with no transaction open. Tx 2: set `published_at`. A crashed relay's claims expire and are re-taken. | A schema change, a lease to tune, and a second window (published but not marked) that produces duplicates — which consumers must already tolerate. Polling adds latency (the relay ticks every 10 s today). |
| **C. Log-based relay** (Debezium outbox event router on Kafka Connect) | A connector reads the outbox table's inserts from the WAL through a logical replication slot and routes each row to a topic. The application never talks to Kafka. | A Kafka Connect cluster, a connector image, a replication slot, and an outbox table shaped the way the router expects (`id`, `aggregatetype`, `aggregateid`, `type`, `payload` by default). Lowest latency, most moving parts — and it ties the producing side to Kafka, which shapes A and B do not. |

Two details matter for whichever shape is chosen:

- **Ordering.** The as-built relay orders by `id`, and the repository comment
  notes that `id` is insert order, not commit order: a lower id that commits later
  is picked up on a later tick. With a log sink nobody notices. With per-key
  ordering in Kafka, two events for the same payment could publish out of order.
  Shape C reads commit order from the WAL and does not have this problem. For
  shape B the candidate design gives an
  [ordering invariant](#how-the-relay-keeps-key-order): a per-aggregate sequence
  written in the business transaction, and a relay that claims only the head of
  each key.
- **The envelope is missing columns.** `payment_outbox` has `id`, `event_type`,
  `payload`, `created_at`, `published_at`. There is no aggregate-key column (the
  Kafka record key), no schema version and no trace context. Any shape needs
  those, either as columns or lifted out of the payload.

**How shape C relates to ADR-066.** ADR-066 rejected "Debezium plus
Kafka/Redpanda" as the *analytics CDC* path and recorded that "Commerce CDC is an
analytical integration path, not an application event bus". Using Debezium only as
an **outbox relay** is a different job, and it does not reopen that decision by
itself — but it lands on the same database with the same risk. `payment` lives on
`product-db`, where PeerDB already holds logical slots and
[`instance.yaml`](../../../../kubernetes/infra/configs/databases/clusters/product-db/instance.yaml)
sets `max_replication_slots: "10"` and `max_slot_wal_keep_size: "1GB"`. Debezium's
documentation is explicit that a slot retains WAL while its consumer is down and
that each connector needs its own slot and publication. `max_slot_wal_keep_size`
is not a budget the slots share: it caps how much WAL each slot may hold back
from removal at checkpoint. A slot whose restart position falls further behind
than that is no longer guaranteed its WAL; `pg_replication_slots.wal_status`
moves from `reserved` or `extended` to `unreserved` (some required WAL will be
removed at the next checkpoint; it can still recover) and to `lost` once that WAL
is gone; a lost slot cannot continue. What the slots do share
is the WAL volume, so a stalled Debezium slot and a stalled PeerDB slot each pin
WAL on the same disk, and their worst cases overlap rather than simply add.
The existing alerts in
[`cdc-alerts.yaml`](../../../../kubernetes/infra/configs/observability/metrics/prometheusrules/postgres/cdc-alerts.yaml)
select `peerflow_slot_analytics_service_.+` and would not see a Debezium slot;
it would need its own rules. For an
outbox that means **lost events unless the connector re-snapshots the table**,
which is a worse failure than a polling relay merely falling behind.

> **In plain terms:** the outbox guarantees the event is written down. Something
> still has to carry it to Kafka. A poller is simple and slightly slow; a WAL
> reader is fast and adds a database-level risk the platform already manages once
> and would then manage twice.

### Consuming: commits, poison messages, retry and dead-letter topics

*Mechanism — the path of one record from the outbox to a side effect, and what
happens when processing fails. Reference shape, not deployed.*

```mermaid
flowchart TB
  subgraph prod ["Producer service"]
    TX[("business tables + outbox<br/>one transaction")]
    RL["outbox relay"]
    TX --> RL
  end

  MAIN[("topic: payments.events")]

  subgraph cons ["Consumer service"]
    H["handler"]
    RH["retry handler<br/>waits until not-before"]
    DB[("own tables + processed_events<br/>one transaction")]
  end

  RT[("topic: payments.events.retry<br/>reference, not deployed")]
  DLT[("topic: payments.events.dlt<br/>reference, not deployed")]
  OPS["operator<br/>inspects, fixes, replays"]

  RL -->|"acks=all, key = aggregate id"| MAIN
  MAIN -->|"poll, then commit offset on success"| H
  H -->|"insert event id, then write"| DB
  H -.->|"transient failure"| RT
  RT -.->|"poll"| RH
  RH -->|"same dedupe + write"| DB
  RH -.->|"attempts exhausted"| DLT
  H -.->|"not parseable"| DLT
  DLT -.->|"alert"| OPS

  classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
  classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
  classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
  classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
  classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
  class RL,H,RH worker;
  class TX,DB,MAIN data;
  class RT,DLT planned;
  class OPS external;
```

**Offset commits.** The Java consumer defaults to `enable.auto.commit=true`
(verified, Kafka 4.3 consumer configs). That is at-least-once only if every
record returned by a poll is fully processed before the next poll or close, since
the automatic commit covers what the previous poll returned; a consumer that
hands records to other goroutines or threads breaks that and can commit past
unfinished work. The working rule for an event bus, whatever the client: **commit,
per partition, the offset after the longest unbroken run of records whose side
effects are durable.** franz-go makes this explicit (`AutoCommitMarks` with
`MarkCommitRecords`, or `CommitRecords`), and its documentation warns that a
commit can race a rebalance.

**Rebalancing.** When a member joins, leaves or stalls, partitions move. A member
that was mid-batch may try to commit offsets for a partition it no longer owns
(the commit fails), and the new owner re-reads from the last committed offset.
With the commit rule above, the result is duplicates, not loss — one more reason
the dedupe table is not optional. A consumer that commits ahead of its work turns
the same rebalance into loss. The consumer framework's loop, in franz-go terms
(Context7, 2026-12-21):

1. Poll a bounded number of records (`PollRecords`) with `BlockRebalanceOnPoll`
   set. That holds this member's rebalance callbacks until `AllowRebalance`, so
   it does not commit for a partition it has lost; it does not stop the group.
   Once a rebalance begins, a member still holding the block must rejoin within
   the rebalance timeout (60 s by default; the group uses the largest of its
   members') or it is removed, so the whole batch, not each record, has to fit
   under it ([Q3](#open-for-the-rfc--design-detail-raised-by-the-third-review)).
2. Process each record to a durable outcome (applied, parked, failed).
3. Mark the contiguous prefix (`AutoCommitMarks` with `MarkCommitRecords`),
   commit synchronously, then call `AllowRebalance`. A failed commit is retried
   while the partitions are still owned; the records are idempotent, so giving
   up only costs a redelivery.
4. In `OnPartitionsRevoked`, commit what is marked; in `OnPartitionsLost`
   (ownership already gone), commit nothing and drop in-flight work.
5. On shutdown, stop polling, finish or abandon the current records, commit,
   and close with `CloseAllowingRebalance`: a plain `Close` hangs while the
   block is held.

The gate drills both a killed member and a graceful revocation during
processing (G4). Kafka 4.0 made the
next-generation rebalance protocol (KIP-848) generally available on the broker;
the Java client's `group.protocol` still defaults to `classic` in 4.3, so a client
opts in.

**Poison messages.** A record the handler can never process blocks its partition:
the offset cannot advance past it. Consumer groups have **no per-message negative
acknowledgement, no delivery counter, no delay and no dead-letter queue**. The
established pattern is built by the application from ordinary topics:

1. On failure, the handler publishes the record to a **retry topic** with headers
   for the attempt count and the earliest retry time, then commits the original
   offset so the partition moves on.
2. A retry consumer waits until the not-before time and processes again.
3. After N attempts, or immediately for a record that cannot be parsed, the record
   goes to a **dead-letter topic** and an alert fires.

The costs are real: the retried record has **lost its place in the order**, so a
later event for the same key may be processed first; every handler needs the
attempt logic; and the dead-letter topic needs an owner, an alert and a replay
procedure, or it becomes a place where events go to be forgotten.

**Share groups (KIP-932).** Kafka's upgrade notes state that Queues for Kafka was
a preview in 4.1 and is **production-ready in 4.2**. A share group lets several
consumers read the same partition, acknowledges records individually (accept,
release, reject, renew), holds a record under a time-limited lock (30 s by
default, `share.record.lock.duration.ms`) and counts delivery attempts; 4.3 added
the group-level `share.delivery.count.limit` (default 5). Kafka's own guidance is to use them
"in cases where records are processed one at a time, rather than as part of an
ordered stream". What that buys is a real fix for head-of-line blocking and
consumers that outnumber partitions. What it does not do, as far as this research
could verify: preserve per-key order, route an exhausted record to a dead-letter
topic, or delay a retry. Whether a dead-letter facility for share groups has
shipped is an [open question](#open-questions), not a fact in this file.

> **In plain terms:** in a normal Kafka group, one bad message is a truck broken
> down in a single-lane tunnel. Retry and dead-letter topics are a tow truck you
> build yourself. Share groups add lanes, at the price of losing the queue order.

### How RabbitMQ does the same jobs

*Mechanism — the RabbitMQ model for the same flow, for comparison. Reference, not
deployed.*

```mermaid
flowchart LR
  PUB["Publisher<br/>waits for confirm"]
  EX{{"exchange<br/>routes by key / topic pattern"}}
  Q1[("quorum queue: notification<br/>Raft, 3 members")]
  Q2[("quorum queue: timeline")]
  ST[("stream: payments<br/>append-only, replayable")]
  DLX{{"dead-letter exchange"}}
  DLQ[("queue: notification.dead")]
  C1["consumer<br/>ack / nack per message"]
  C2["consumer"]
  C3["stream reader<br/>own offset"]

  PUB --> EX
  EX -->|"binding"| Q1
  EX -->|"binding"| Q2
  EX -->|"binding"| ST
  Q1 --> C1
  Q2 --> C2
  ST --> C3
  C1 -.->|"reject: redelivered, counted, optionally delayed"| Q1
  Q1 -.->|"delivery limit reached"| DLX
  DLX -.->|"routed by the dead-letter binding"| DLQ

  classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
  classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
  classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
  classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
  class PUB service;
  class C1,C2,C3 worker;
  class Q1,Q2,ST,DLQ data;
  class EX,DLX platform;
```

The structural difference: in RabbitMQ the **broker routes and tracks each
message**; in Kafka the **client tracks a position in a log**. Everything in the
table follows from that.

| Concern | Kafka (consumer groups) | RabbitMQ quorum queues | RabbitMQ streams |
|---|---|---|---|
| Model | Partitioned log; consumer holds an offset | Queue; message removed when acknowledged | Append-only log; non-destructive read from any offset |
| Fan-out to N consumers | N groups read one topic | One queue per consumer, bound to an exchange | N readers, each with its own offset |
| Routing | Producer picks topic and key | Exchanges and bindings route by key or pattern | Via an exchange, or direct with the stream protocol |
| Ordering | Per partition (per key) | Per queue, broken by redelivery and competing consumers | Per stream; partitioned "super streams" for scale |
| Acknowledgement | Offset commit (everything up to N) | Per message: ack, nack, reject | Offset tracking |
| Poison message | Blocks the partition; application builds retry and dead-letter topics | Delivery limit defaults to 20 (RabbitMQ 4.0+), then dropped or dead-lettered. From 4.3 only a counted failure (`basic.reject`, a channel crash) increments the delivery count; a requeued `basic.nack` does not, so a consumer that nacks can loop forever | Reader's problem, like Kafka |
| Dead-lettering | None built in | Dead-letter exchange. `at-most-once` is the default strategy; `at-least-once` is opt-in and needs `overflow: reject-publish` | None |
| Delayed retry | None built in | Built in from RabbitMQ 4.3: linear back-off, `delay = min(min_delay * delivery_count, max_delay)` | None |
| Priority / per-message TTL | None | Priorities 0–31 on quorum queues from 4.3; message TTL as a queue policy | None |
| Durability on confirm | Replicated to the in-sync set; no fsync by default | Confirm only after a Raft quorum has the message; the vendor's comparison page states it is written and flushed to disk first | Replication plus OS write-back, the same trade as Kafka |
| Replay history | Yes, for the retention period | No — an acknowledged message is gone | Yes |
| Keep the latest value per key | Log compaction | No | No — size and age retention only |
| Tiered storage | Supported in Kafka, but no storage backend ships with it | No | No — bounded by local disk |
| Consumers beyond partitions | Share groups (4.2+) | Yes, competing consumers | Single active consumer per stream |
| Kubernetes operator | Strimzi (`Kafka`, `KafkaTopic`, `KafkaUser`) | Cluster Operator (`RabbitmqCluster`) plus Messaging Topology Operator (queues, exchanges, bindings, users, permissions, policies as custom resources) | Same operators |

RabbitMQ's comparison page is written by RabbitMQ's maintainers and should be read
as a vendor's view. Its concessions are the useful part: it says to use Kafka "if
you need log compaction, tiered storage, or the Kafka Streams Java library".

### Saga and bus together

*Mechanism — which side owns what when both exist. Reference shape; nothing here
is decided or deployed.*

```mermaid
sequenceDiagram
    participant WF as OrderFulfillmentWorkflow<br/>(Temporal)
    participant ACT as Activity ConfirmOrder<br/>(order-worker)
    participant ODB as order DB<br/>(orders + event outbox · reference)
    participant K as Kafka<br/>(reference, not deployed)
    participant N as notification consumer<br/>(reference, not deployed)
    participant W2 as some waiting workflow

    WF->>ACT: schedule ConfirmOrder (pivot)
    ACT->>ODB: one tx: status=confirmed + outbox row order.confirmed
    ACT-->>WF: done
    Note over WF: the workflow never touches Kafka.<br/>ClearCart and CommitInventory stay as activities
    ODB-->>K: relay publishes order.confirmed (at-least-once)
    K-->>N: consume
    N->>N: dedupe on event id, write inbox row
    Note over N: a failure here does not touch the saga
    K-->>W2: a consumer calls SignalWithStartWorkflow<br/>workflow id = business key
```

Four patterns make the two systems cooperate without overlapping:

| Pattern | Shape | Why it is safe |
|---|---|---|
| **Activity writes the outbox** | An activity commits its state change and the event row in one transaction; the relay publishes. | The event exists if and only if the state changed. A retried activity must be idempotent anyway. |
| **Event starts or wakes a workflow** | A consumer calls `SignalWithStartWorkflow` with a workflow id derived from the business key. Temporal documents that a running workflow with that id is signalled, otherwise one is started and immediately signalled. | While that workflow is running, a redelivered event signals it instead of starting a second one. Once it has closed, the Workflow Id reuse policy decides, and the Go SDK's default for this call allows a duplicate start. So the consumer still dedupes on the event id, and the workflow tolerates a repeated signal. |
| **Workflow waits for a fact** | A workflow blocks on a signal; a consumer delivers it. | Turns an external fact into a durable wait with a timeout. |
| **Never broker I/O in workflow code** | Workflow code only schedules activities and waits. | Workflow code must be deterministic; producing to Kafka from it would be replayed. |

Whether `SendNotification`, `SendReceipt` and `SendRefundNotification` leave
the workflows is the concrete instance of this boundary. All three are
best-effort and uncompensated, and run after the step they report on.
All three already send a deterministic delivery key,
`order:<id>:type:<t>:version:1`, which notification-service backs with a partial
unique index, so a retried activity replays the original inbox row
(`order-service/internal/saga/activities.go`,
`notification-service/db/migrations/sql/000002_delivery_key.up.sql`).

| | Stay as saga activities (as-built) | Become an event consumer |
|---|---|---|
| Visibility | One workflow history shows the whole checkout | The notification's fate is in consumer logs, lag and the dead-letter topic |
| Coupling | Order workflow knows notification exists | Order publishes a fact; notification subscribes |
| Change cost | New worker build plus drain to add or remove a step | Deploy the consumer; the workflow is untouched |
| Duplicate sends | Prevented today by the delivery key | Prevented by the same delivery key, plus the consumer's event-id dedupe for everything else the consumer writes |
| Record impact | None | Amends [ADR-001](../../adr/ADR-001-adopt-temporal-for-order-fulfillment/README.md) and the step table in [`docs/api/temporal.md`](../../../api/temporal.md) |

`ClearCart` is not a candidate. [`docs/api/temporal.md`](../../../api/temporal.md)
explains that the customer-visible tail runs before `CommitInventory` so that a
shopper does not keep a full cart, re-check out, and get a second order that
workflow-id deduplication cannot catch. Moving `ClearCart` behind an asynchronous
consumer with its own lag re-opens that hazard.

---

## Glossary

| Term | In plain English |
|------|------------------|
| Offset | A record's line number in its partition. A consumer's progress is "the next offset I want". |
| Consumer lag | How many records a group has not read yet. The main health signal of a consumer. |
| ISR (in-sync replicas) | The leader and the copies of a partition that are fully caught up with it. |
| `acks=all` | The producer waits until every in-sync copy has the record. |
| `min.insync.replicas` | The smallest in-sync set that may still accept an `acks=all` write. |
| Idempotent producer | A producer whose retries cannot create duplicates in the log. |
| KRaft | Kafka's built-in Raft quorum for cluster metadata; replaces ZooKeeper. |
| Combined (dual-role) node | One process acting as broker and controller. Kafka's docs: fine for development, "not recommended in critical deployment environments". |
| Rebalance | The group re-dealing partitions among its members. |
| Log compaction | Retention that keeps at least the last record per key instead of deleting by age. |
| Tombstone | A record with a key and a null value; on a compacted topic it means "delete this key". |
| Transactional outbox | Writing the event into your own database in the same transaction as the change, to publish later. |
| Inbox / dedupe table | A consumer-side table of processed event ids, written in the same transaction as the side effect. |
| Dead-letter topic (DLT) | A topic for records that failed permanently. An application convention in Kafka, not a broker feature. |
| Share group | A Kafka group with per-record acknowledgement, where consumers can outnumber partitions. |
| Quorum queue | RabbitMQ's replicated queue type, built on Raft. |
| Exchange / binding | RabbitMQ's routing layer: publishers send to an exchange, bindings decide which queues get a copy. |
| Choreography | Services react to each other's events with no central coordinator. |
| Orchestration | One coordinator (here, a Temporal workflow) tells each service what to do, in order. |
| Schema registry | A service that stores message schemas and enforces compatibility rules. |

---

## Worked examples

> **Not deployed** — syntax and mechanism only; homelab may not run this yet.
> Resource shapes are illustrative and must be validated against the pinned CRDs
> before anything is written under `kubernetes/`.

### One event, end to end

| Step | What exists | Failure at this point | Outcome |
|---|---|---|---|
| 1 | Payment commits the ledger posting and an outbox row | Crash before commit | Neither exists. Correct. |
| 2 | Relay publishes with `acks=all` | Broker unreachable | Row stays unpublished; relay retries next tick. Outbox age grows — alertable. |
| 3 | Broker acked; relay has not marked the row | Relay crashes | Row is published again later. **Duplicate in the log.** |
| 4 | Consumer reads, begins a DB transaction, inserts the event id | Duplicate from step 3 | Unique-key violation → skip → commit offset. |
| 5 | Consumer commits its transaction, then the offset | Crash between the two | Record re-read; step 4 skips it. |
| 6 | Handler fails on a bad record | Every retry fails | Without a retry/dead-letter path the partition stalls and lag grows without bound. |

### An event envelope

The fields a consumer needs regardless of serialization and regardless of broker.
Names are illustrative.

```json
{
  "id": "0195f3c2-7b1e-7c44-9d2a-5a1f0c9e2b10",
  "type": "order.confirmed",
  "schema_version": 1,
  "occurred_at": "2026-12-21T09:30:00Z",
  "aggregate_type": "order",
  "aggregate_id": "9137",
  "sequence": 3,
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "order_id": "9137",
  "data": { "user_id": "…", "total_minor": 12500, "currency": "USD" }
}
```

(The owner chose Protobuf for the payload, answer 11; JSON is used here only to
be readable.)

| Field | Carried as (Kafka) | Would be carried as (RabbitMQ) | Used for |
|---|---|---|---|
| `id` | Payload and a record header | Payload and the `message-id` property | Consumer dedupe key. Must be stable across republish — the as-built `BIGINT` identity is stable but only unique within one table. |
| `aggregate_id` | The **record key** | Routing key component, or a stream partition key | Partitioning and per-key ordering |
| `type`, `schema_version` | Payload or headers | Payload, headers, or the routing key | Routing inside the consumer; compatibility checks |
| `sequence` | Payload | Payload | Per-key order and duplicate detection at the consumer |
| Trace context | Payload, copied into the `traceparent` record header by the relay | Payload and message headers | Linking the consumer span to the producer's trace. Kept in the payload so a replay days later still carries it; the header is what `kotel` reads |

### Topic design choices

| Choice | Option | Buys | Costs |
|---|---|---|---|
| Granularity | One topic per aggregate (`payments.events` carrying three event types) | Order across event types for one payment; few topics | Consumers filter by type; one schema set per topic |
| | One topic per event type (`payment.captured`) | Simple subscription; per-type retention | **No order between types** for the same payment; topic count grows |
| Key | Aggregate id (`payment_id`) | Per-payment order | Hot keys concentrate load |
| | Business correlation (`order_id`) | Per-order order inside each topic | Only works if every producer keys the same way, and still gives no order **between** topics: a payment event and an order event for one order are not ordered relative to each other |
| Partitions | Few (for example 3) | Cheap; fits Kind | Caps consumer-group parallelism; hard to raise later without breaking key order |
| Retention | Time (delete) | Replay window; bounded disk | History disappears on schedule |
| | Compaction | Latest state per key, forever | Not an audit log; intermediate events vanish |
| Replication | RF 3, `min.insync.replicas` 2 | Keeps accepting writes after one broker loss, once the partition's leader election completes | Three copies of everything; needs three brokers |
| | RF 1 | Smallest footprint | A broker restart is a write outage; the ISR is only the leader, so nothing to learn about it |

### Declared in Git (illustrative shape)

```yaml
# Reference only — not applied. Field names to be checked against the pinned Strimzi CRDs.
apiVersion: kafka.strimzi.io/v1
kind: KafkaTopic
metadata:
  name: order.orders.events.v1
  namespace: kafka
  labels:
    strimzi.io/cluster: events
spec:
  partitions: 3
  replicas: 3
  config:
    min.insync.replicas: 2
    retention.ms: 604800000
---
# On the Kafka resource: ACLs do nothing without this.
#   spec.kafka.authorization: { type: simple }
---
apiVersion: kafka.strimzi.io/v1
kind: KafkaUser
metadata:
  name: notification
  namespace: kafka
  labels:
    strimzi.io/cluster: events
spec:
  authentication:
    type: tls
  authorization:
    type: simple
    acls:
      # the shared event topic it reads
      - resource: { type: topic, name: order.orders.events.v1, patternType: literal }
        operations: [Read, Describe]
      # its command topic: it reads; callers get Write in their own KafkaUser
      - resource: { type: topic, name: notification.commands.v1, patternType: literal }
        operations: [Read, Describe]
      # its private retry, dead-letter and replay topics
      - resource: { type: topic, name: notification.private., patternType: prefix }
        operations: [Read, Write, Describe]
      - resource: { type: group, name: notification, patternType: literal }
        operations: [Read]
```

The point of the example is ownership: a service that is not granted `Write` on a
topic cannot publish to it, and that grant is a reviewed line in this repository.
ACLs only bite when the `Kafka` resource also enables `authorization: simple`.

**Candidate identity matrix** (Kind phase; names illustrative):

| Principal | Topics | Groups | Notes |
|---|---|---|---|
| `order` (relay) | Write, Describe on `order.orders.events.v1` | — | The only writer of the order event topic |
| `payment` (relay) | Write, Describe on `payment.payments.events.v1` | — | Second phase |
| `notification` | Read on `order.orders.events.v1`; Read on `notification.commands.v1`; Read, Write on `notification.private.*` | Read on `notification` | Writes only its private retry, dead-letter and replay topics; no Write on its own command topic |
| a caller of a command | Write on `notification.commands.v1` | — | Granted per caller, reviewed in Git |
| `order-timeline` | Read on both event topics | Read on `order-timeline` | Second phase |
| replay tool | none on Kafka | — | Does not touch Kafka: it writes a replay request into the consuming service's database, and the service's relay publishes it with the service's principal. Whoever may run it is therefore an application-level permission, not a Kafka ACL |
| KEDA | Describe on the topics; Describe on the groups it scales | — | Reads lag only |
| Kafka Exporter | Describe on all topics and groups | — | Deployed by Strimzi with its own identity |

A `KafkaUser` lives in the namespace the User Operator watches (`kafka` here).
With `tls` or `scram-sha-512` authentication the User Operator writes a
credential Secret there; with `tls-external` it writes none and manages only
ACLs and quotas. Getting the credential and the CA bundle into
`order`, `payment` and `notification`, and rotating them without a restart
storm, is an open Kind-phase question ([Deferred to the Kind phase](#deferred-to-the-kind-phase)).
A candidate to start from: an External Secrets `ClusterSecretStore` of the
Kubernetes provider that copies each `KafkaUser` Secret and the cluster CA
certificate into the consuming namespace, with the client reloading its TLS
material on change rather than restarting. Not verified. Deleting a `KafkaUser`
removes its ACLs, which denies its operations, but it does **not** revoke an
mTLS certificate the client already holds: that stays valid until it expires,
and Strimzi leaves the old certificate valid after a renewal. Revocation by
certificate therefore means short certificate lifetimes or rotating the clients
CA; the RFC chooses. The copying mechanism also needs a boundary of its own, so
that one application namespace cannot request another service's identity.
Compose runs one plaintext client listener, beside the controller listener
every combined-role KRaft node also needs, with no ACLs: a stated compose-only
gap.
Denial tests (a principal writing to a topic it does not own is refused) belong
to the Kind phase.

---

## vs platform as-built

*Homelab as-built — the asynchronous paths this research would change: the
fulfillment saga, the payment outbox and CDC, and where each one ends.* Other
asynchronous paths exist and stay as they are: `checkout-worker` running
`AbandonedCheckoutWorkflow` ([`docs/api/checkout.md`](../../../api/checkout.md)),
order's `CancellationWorkflow` with its own start-outbox
([`docs/api/order.md`](../../../api/order.md)), and payment webhooks and
reconciliation ([`docs/api/payments.md`](../../../api/payments.md)). Both order
workflows also send a refund notice today (fulfillment after a failed confirm,
cancellation after its refund); the candidate moves those onto the bus too.

```mermaid
flowchart LR
  SPA["Browser SPA"]

  subgraph cluster ["Kind cluster (as-built)"]
    direction LR
    subgraph apps ["App namespaces"]
      CK["checkout"]
      ORD["order API"]
      OW["order-worker<br/>saga activities"]
      PAY["payment API<br/>+ outbox relay loop"]
      NOTIF["notification"]
      OTHER["inventory / shipping / cart"]
    end
    subgraph plat ["Platform"]
      TMP["Temporal"]
      PEER["PeerDB"]
      VK[("Valkey<br/>cache only, no persistence")]
    end
    subgraph data ["Data"]
      PDB[("product-db (CNPG)<br/>order, payment, checkout DBs")]
      CH[("ClickHouse<br/>analytics")]
      LOG["stdout log line<br/>the only outbox sink"]
    end
  end

  SPA -->|"HTTPS via Envoy Gateway"| CK
  CK -->|"gRPC CreateOrder"| ORD
  ORD -->|"order row + start-outbox row, one tx"| PDB
  ORD -->|"start workflow (outbox sweeps misses)"| TMP
  TMP -->|"task queue order-fulfillment"| OW
  OW -->|"gRPC activities"| PAY
  OW -->|"gRPC SendEmail x2"| NOTIF
  OW -->|"gRPC / REST activities"| OTHER
  PAY -->|"ledger + payment_outbox row, one tx"| PDB
  PAY -->|"relay every 10 s"| LOG
  PDB -->|"logical replication slots"| PEER
  PEER --> CH

  classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
  classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
  classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
  classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
  classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
  classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
  class SPA external;
  class CK,ORD,PAY,NOTIF,OTHER service;
  class OW worker;
  class TMP,PEER platform;
  class PDB,CH,VK data;
  class LOG external;
```

Legend: blue-green = service, amber = worker, violet = platform component, green
= data store, grey = off-platform or a sink with no reader. Valkey is drawn with
no edges on purpose: it carries no events.

| Aspect | Platform today (deployed, with source) | Kafka event bus (candidate — reference, not deployed) |
|--------|----------------|------------------------|
| **Message broker** | None. No Kafka, RabbitMQ, Strimzi or Redpanda object exists under `kubernetes/` or `local-stack/` (grep, 2026-12-17). [RFC-0015 Non-Goals](../RFC-0015/README.md): "No message bus"; [RFC-0021](../RFC-0021/README.md): "No broker/Kafka — outbox events keep their log publisher until a real consumer exists". | Strimzi-managed Kafka in its own namespace |
| **Client libraries** | No Kafka or AMQP module in any `*-service/go.mod` or `pkg/*/go.mod` (grep on the sibling checkouts, 2026-12-17). | franz-go (answer 27) |
| **Multi-step business flow** | Temporal saga, orchestration chosen and choreography rejected in [ADR-001](../../adr/ADR-001-adopt-temporal-for-order-fulfillment/README.md). Ten forward steps around the `ConfirmOrder` pivot ([`docs/api/temporal.md`](../../../api/temporal.md)). | Same orchestration; the three customer notices leave both workflows, `ConfirmOrder` retries until it settles, and order status changes write events. The bus carries facts, not saga steps |
| **Payment events** | `payment_outbox(id, event_type, payload, created_at, published_at)` written with the ledger posting; relay ticks every 10 s, batch 100, sink is a log publisher behind a `Publisher` interface (`payment-service/db/migrations/sql/000005_outbox.up.sql`, `cmd/main.go`, `internal/logic/v1/outbox_relay.go`). | Replaced by the shared `pkg` outbox and relay (answer 9), second phase |
| **Doc drift (not fixed here)** | [`docs/api/payments.md`](../../../api/payments.md) names the table `outbox_events`; the migration and repository name it `payment_outbox`. | — |
| **Order outboxes** | Start-outboxes only: they guarantee a workflow start, they do not announce facts ([ADR-031](../../adr/ADR-031-fulfillment-start-outbox/README.md), [`docs/api/order.md`](../../../api/order.md)). | A new event outbox in the shared `pkg` shape, written on every status change; the start-outboxes stay |
| **Notification** | No events, no worker. The saga calls gRPC `SendEmail` twice after `ConfirmOrder`, each with `DeliveryKey` `order:<id>:type:<t>:version:1`; a partial unique index on `delivery_key` replays the original row on retry (`order-service/internal/saga/activities.go`, `notification-service/db/migrations/sql/000002_delivery_key.up.sql`, `internal/core/repository/notification.go`; in the commits pinned by `kubernetes/apps/order-worker.yaml` and `kubernetes/apps/services/notification.yaml`, checked 2026-12-21). No real provider; `status` is synthesized ([`docs/api/notification.md`](../../../api/notification.md), corrected in the same change as this revision). | The first consumer: it keeps the delivery key and adds event-id dedupe |
| **Change data capture** | PeerDB mirrors `order`, `checkout`, `payment` from `product-db` to ClickHouse ([ADR-066](../../adr/ADR-066-adopt-peerdb-for-commerce-cdc/README.md), [`cdc.yaml`](../../../../kubernetes/clusters/local/cdc.yaml)). ADR-066: "an analytical integration path, not an application event bus". | Not replaced. A log-based outbox relay would add slots on the same cluster |
| **WAL budget** | `product-db`: `wal_level: logical`, `max_replication_slots: "10"`, `max_slot_wal_keep_size: "1GB"` ([`instance.yaml`](../../../../kubernetes/infra/configs/databases/clusters/product-db/instance.yaml)). | Only relevant to a Debezium relay |
| **Cache invalidation** | Writer-owned invalidation; pub/sub rejected, revisit "only if a future writer cannot route through the owner" ([RFC-0004](../RFC-0004/README.md)). | Not a reason for a bus today |
| **Valkey** | Cache only: persistence disabled, `maxmemory-policy allkeys-lru` ([`kubernetes/infra/controllers/caching/valkey/`](../../../../kubernetes/infra/controllers/caching/valkey/)). | Not a durable queue; ruled out as a bus by configuration |
| **Autoscaling** | KEDA chart `2.21.1`, `temporal` scaler per worker version ([`helmrelease.yaml`](../../../../kubernetes/infra/controllers/keda/helmrelease.yaml), [`order-fulfillment-scaler.yaml`](../../../../kubernetes/apps/order-fulfillment-scaler.yaml), [ADR-055](../../adr/ADR-055-keda-worker-autoscaling/README.md)). | KEDA `kafka` scaler on consumer lag |
| **Internal TLS** | cert-manager `ClusterIssuer` `homelab-ca` ([`clusterissuers.yaml`](../../../../kubernetes/infra/configs/cert-manager/clusterissuers.yaml)); [RFC-0020](../RFC-0020/README.md) is `provisional`. | Listener TLS from `homelab-ca`, or Strimzi's own CAs |
| **Secrets** | OpenBAO + External Secrets Operator. | Strimzi's User Operator writes credentials into Kubernetes Secrets itself — a second secret source |
| **Admission** | `require-resources` and `require-probes` select eleven named app namespaces; `disallow-latest-tag` selects every namespace except `kube-system`, `flux-system` and `kyverno`. All three match Pods in Audit mode; `require-resources` and `disallow-latest-tag` keep Kyverno's controller autogeneration on, so they also report on the Deployments and StatefulSets an operator creates, while `require-probes` turns it off ([`cluster-policies/`](../../../../kubernetes/infra/configs/kyverno/cluster-policies/)). | Broker pods in a `kafka` namespace are outside the resource and probe selectors but inside the image-tag policy; consumer workloads in app namespaces are inside all three |
| **Network policy** | Kyverno generates deny-all-ingress into namespaces labelled `platform.duynhlab.dev/tier: app`; per-service policies are Ingress-only ([`default-deny-networkpolicy.yaml`](../../../../kubernetes/infra/configs/kyverno/cluster-policies/default-deny-networkpolicy.yaml), [`payment.yaml`](../../../../kubernetes/infra/configs/network-policies/payment.yaml)). | App egress is not restricted, so the control point is the broker's ingress policy |
| **Metrics** | VictoriaMetrics operator with `ServiceMonitor` / `PodMonitor` objects under [`observability/metrics/`](../../../../kubernetes/infra/configs/observability/metrics/). | Broker metrics, lag exporter, new rules |
| **Telemetry contract** | Messaging attributes reserved "where a real broker exists"; no message body or unrestricted headers in telemetry ([RFC-0031](../RFC-0031/README.md)). | Becomes active the day a producer exists |
| **Object storage** | RustFS ([`kubernetes/infra/controllers/storage/rustfs/`](../../../../kubernetes/infra/controllers/storage/rustfs/)). | A possible tiered-storage target, unverified |
| **Kubernetes version** | Kind node `v1.35.8` ([`scripts/kind-up.sh`](../../../../scripts/kind-up.sh)). | Inside Strimzi 1.3.x / 1.4.0's supported range (1.32 – 1.37) |
| **Host memory** | About 20 GB left for Kind with the ZFS ARC capped at 4 GB, measured 2026-10-18 ([`docs/platform/setup.md`](../../../platform/setup.md)). | Unmeasured — see [Memory](#memory-what-to-measure) |
| **Gating pattern** | A wave that must wait on operator-created StatefulSets lists them in `healthChecks` and omits `wait` ([`clickhouse.yaml`](../../../../kubernetes/clusters/local/clickhouse.yaml)). | The rule applies, the target does not: Strimzi manages broker pods through `StrimziPodSet` resources, not StatefulSets. The candidate target is the `Kafka` resource's `Ready` condition at the current `observedGeneration`, plus the `KafkaTopic` and `KafkaUser` resources, proven on Kind with a bootstrap test that keeps downstream waves gated while brokers are down |
| **Local stack / E2E** | No broker in [`compose.yaml`](../../../../local-stack/compose.yaml); the audit has no event row ([`e2e-audit.md`](../../../../local-stack/docs/e2e-audit.md)). | A compose broker and new audit rows |

### What Kafka would add that nothing here does, and what would be duplication

| Existing component | What it already does | What Kafka adds | What would be duplication |
|---|---|---|---|
| **Temporal** | Durable multi-step execution, retries, timers, compensation; can also run a one-step job | Fan-out to consumers the producer does not know; replay for a new consumer; decoupled deploy cadence | Using Kafka for a single-consumer retried job — an activity already does that with better visibility |
| **PeerDB CDC** | Row-level changes to ClickHouse for analytics | Events with business meaning (a fact, not a row diff), consumable by services | Feeding ClickHouse from Kafka as well as PeerDB |
| **Valkey** | Read cache | Nothing in common | Using Valkey pub/sub or streams as a bus (no persistence as configured) |
| **gRPC east-west** | Synchronous request/reply | Asynchronous, buffered delivery when the receiver is down | Replacing calls that need an answer |

---

## Integration paths

All of this is a **candidate** shape: **reference — not deployed**. A node becomes
**planned** only when an RFC is accepted.

### Where a broker wave would sit in the Flux chain

*Reference integration (not deployed) — which existing waves a Kafka wave would
depend on, and what would depend on it.*

```mermaid
flowchart TB
  subgraph cluster ["Kind cluster — Flux Kustomizations"]
    direction TB
    CTRL["controllers-local<br/>(namespaces)"]
    SEC["secrets-local"]
    MON["monitoring-local"]
    CM["cert-manager-local"]
    STO["storage-local"]
    DB["databases-local"]
    KEDA["keda-local"]
    TCFG["temporal-config-local"]
    APPS["apps-local"]

    KOP["kafka-operator wave<br/>Strimzi — reference, not deployed"]
    KCL["kafka wave: Kafka + KafkaNodePool<br/>healthChecks, no wait<br/>reference, not deployed"]
    KCFG["kafka-config wave: KafkaTopic + KafkaUser<br/>reference, not deployed"]
  end

  CTRL --> SEC
  CTRL --> MON
  SEC --> CM
  SEC --> STO
  MON --> KEDA
  DB --> APPS
  MON --> APPS
  TCFG --> APPS
  KEDA --> APPS

  CTRL -.->|"reference: namespace + CRDs"| KOP
  MON -.->|"reference: scrape CRDs"| KOP
  KOP -.->|"reference"| KCL
  CM -.->|"reference: only if listener certs come from homelab-ca"| KCL
  KCL -.->|"reference"| KCFG
  KCFG -.->|"reference: only once a service needs the bus to start"| APPS

  classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
  classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
  classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
  classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
  class CTRL,SEC,MON,CM,KEDA,TCFG platform;
  class STO,DB data;
  class APPS service;
  class KOP,KCL,KCFG planned;
```

Solid arrows are `dependsOn` edges that exist today (a subset, for orientation).
Dotted arrows are the candidate's edges. Two points the RFC must settle:

- **Does `apps-local` depend on the bus?** If producers treat the broker as
  optional at startup (the outbox buffers), `apps-local` need not wait, and a
  broken broker cannot block the whole application tier. If a consumer workload
  refuses to start without its topic, it must. The first is more resilient and
  hides a broken bus longer.
- **Gate on real readiness.** Strimzi creates pods after the `Kafka` resource is
  applied, through `StrimziPodSet` resources rather than StatefulSets. Per the
  repository's own gotcha, the wave lists what it waits on in `healthChecks` and
  omits `wait`; with `wait` alone it risks reporting Ready before any broker
  exists, as the ClickHouse wave did, unless Flux reads the `Kafka` resource's
  conditions. Flux can assess them: `healthChecks` accepts custom resources
  compatible with kstatus, and `healthCheckExprs` takes CEL for a resource
  whose conditions need spelling out (Flux docs, Context7, 2026-12-21). The candidate target is
  the `Kafka` resource's `Ready` condition at the current `observedGeneration`,
  and the `KafkaTopic`/`KafkaUser` resources' own `Ready`. Whether Flux reads
  those conditions without a custom health check is checked on Kind, with a
  bootstrap test that keeps downstream waves gated while the brokers are down.

### Deployment choices

| Topic | Options | What each costs |
|---|---|---|
| **Operator** | Strimzi | A second-largest operator surface after CNPG. Kafka's version is bounded by the operator's: Strimzi 1.3.1 supports Kafka 4.2.0 – 4.3.2 and Strimzi 1.4.0 supports 4.3.0 – 4.4.0, on Kubernetes 1.32 – 1.37 (Strimzi supported-versions table, read 2026-12-17). Every bump is two coupled pins. |
| **Node roles** | Dual-role nodes (`roles: [controller, broker]`) | Fewest pods. Kafka's docs: combined mode "is not recommended in critical deployment environments" because controllers cannot be rolled or scaled apart from brokers. |
| | Dedicated controller pool + broker pool | Production shape; roughly doubles the pod count for the same replication |
| **Node count** | 1 | Smallest. RF 1: the ISR is the leader alone, there is no replica to fail over to, nothing to drill. A broker restart is an outage. |
| | 3 | The smallest cluster where RF 3 / `min.insync.replicas` 2 and a controller quorum that tolerates one failure exist. Three JVMs on Kind. **Memory is unmeasured** and is the main feasibility risk. |
| **Storage** | Persistent volumes (`standard` class, as CNPG uses) | Survives pod restarts. Kind is recreated often, so nothing survives a rebuild — the same as every other store here. |
| **Listener TLS** | Strimzi's own cluster CA (default) | Works out of the box. A second CA: every client mounts a Strimzi-specific trust bundle, alongside `homelab-ca`. |
| | Listener certificate from `homelab-ca` (`brokerCertChainAndKey`) | One trust root for clients. Strimzi rolls brokers when the Secret changes. Internal broker-to-broker traffic still uses Strimzi's CA. |
| | cert-manager as the issuer for both CAs (`type: cert-manager`, in the Strimzi 1.3.1 docs) | One PKI. Maturity of this integration was not established in this audit — see [Open questions](#open-questions). |
| **Client identity** | `KafkaUser` with `tls` (mTLS) | No password. The User Operator issues and rotates a client certificate into a Secret; ACL principal is the certificate CN. |
| | `KafkaUser` with `scram-sha-512` | A generated password in a Secret; closest to how database credentials look today. Needs TLS on the listener as well. |
| | `tls-external` | Certificates issued by cert-manager from `homelab-ca`; the User Operator manages only ACLs and quotas. Most consistent with RFC-0020, most wiring. |
| **Secret delivery** | Let the User Operator write Secrets | Simple. Credentials do not pass through OpenBAO — an exception to the platform's secret path that should be written down. |
| | Mirror or source through OpenBAO/ESO | Consistent. More parts, and the User Operator still generates the material unless `tls-external` is used. |
| **Network policy** | Strimzi-generated (`networkPolicyPeers` per listener) | By default Strimzi allows every namespace to reach each listener; restricting it is an explicit allow-list in the `Kafka` resource. |
| | Hand-written (`STRIMZI_NETWORK_POLICY_GENERATION=false`) | Policies live with the platform's others; the operator's internal ports must be reproduced by hand. |
| **Metrics** | Strimzi Metrics Reporter | Lighter; in 1.3.1 it is supported for brokers and controllers only. |
| | JMX Prometheus Exporter | Mature, heavy mapping rules in a ConfigMap. |
| | Kafka Exporter (`spec.kafkaExporter`) | Adds consumer-lag metrics; one more pod. |
| **Cruise Control** | Leave out | Nothing rebalances partitions automatically. Irrelevant at three brokers; flagged so its absence is a choice. |
| **Tiered storage** | Leave out | Local disk bounds retention. Strimzi supports it only through a custom `RemoteStorageManager` plugin baked into a custom image; whether any plugin works against RustFS is unverified. |
| **Upgrades** | Follow Strimzi's supported-versions table | Operator first, then Kafka version, then the metadata version. The owner does not test in-place upgrades on Kind (clusters are always fresh), so the upgrade path would be verified by render diff, not by drill, unless this RFC makes an exception. |

**Alternatives to Strimzi-run Apache Kafka**, named for completeness:

- **Redpanda** — a Kafka-protocol-compatible broker in C++, usually lighter on
  memory. Its core is under the Business Source License (per its licence README),
  not an open-source licence, and it is a different system to operate: the skills
  learned are Kafka-client skills, not Kafka-operations skills.
- **A single-node Kafka container in `local-stack`** — the smallest compose
  shape. It exercises client code and the audit rows; it cannot exercise
  replication. The owner chose three nodes instead (answer 31).

### Memory: what to measure

Memory is the constraint that makes this "one broker first". This file contains
**no estimate**; it lists what to measure and what the official documentation
says about how the memory is shaped. The measurement belongs on the real host,
with the rest of the platform up, since that is where it has to fit.

**What upstream documents (not a sizing for Kind):**

- Strimzi sets the Kafka JVM heap automatically when a container memory limit is
  set and no heap is given: **50 % of the limit, capped at 5 GB**. With no limit
  and no heap, the minimum heap is 128M and the maximum is unbounded — which the
  docs call suitable for single-node test environments. The docs also warn that
  total JVM memory "can be a lot more than the maximum heap size".
- Kafka relies on the OS page cache for the log (see
  [Durability](#durability-replication-not-fsync)), so memory outside the heap is
  doing real work; on Kind that cache is the host's, shared with everything else,
  including the ZFS ARC.
- Strimzi's node-pool examples use 64 Gi per broker. That is a production
  illustration, not a minimum, and says nothing useful about Kind.
- Strimzi's Kafka Exporter example requests 64 Mi and limits 128 Mi; its Topic
  Operator example uses 500–512 Mi. These are documentation examples, not floors.

**To measure on compose first (phase 1, answer 31).** Every compose service
already carries a `mem_limit` (for example 1 GiB for `postgres`, 1.5 GiB for
`clickhouse` in [`compose.yaml`](../../../../local-stack/compose.yaml)), so the
three Kafka nodes get one too, and the figures are recorded in the RFC before the
phase is called done:

| Measurement | How | Stop condition |
|---|---|---|
| Baseline: the whole stack's working set, without Kafka, under the E2E audit load | `docker stats` sampled through `make e2e GATE=compose` | — (the reference) |
| Per-node working set with an explicit heap (`KAFKA_HEAP_OPTS`) and `mem_limit`, idle and under the audit load | Three settings, from small to large | A node OOM-killed or restarting at a setting rules it out |
| Peak during one-node loss and its recovery (leader election, follower catch-up) | Stop one node mid-load, start it again | A limit that only survives steady state is not a limit |
| Disk growth per topic at RF 3 | Byte size of the log directories after a fixed-length run (for example 30 minutes of the k6 load) and after one node's loss and recovery, plus `retention.bytes` set per partition | Each topic gets a byte cap, and the owner records two limits before the run: minimum free disk on the host, and the largest combined size of the three nodes' log directories. Crossing either stops the phase |
| Host headroom left with the full stack plus Kafka | Free memory and swap during the run | The owner records a ceiling before the first run; crossing it stops the phase |

**To measure on Kind (Kafka):**

| Measurement | Layouts to compare | Why |
|---|---|---|
| Steady-state working set per Kafka pod, idle and under the k6 checkout load | 1 dual-role node · 3 dual-role nodes · 3 controllers + 3 brokers | Decides which layout is affordable at all |
| The smallest container limit (and resulting heap) at which a node stays up through a rolling restart and a leader election | Same three | A limit that only survives steady state is not a limit |
| Cluster Operator pod working set | — | Fixed overhead paid even for one broker |
| Entity Operator (Topic + User Operator) working set | — | Fixed overhead for declaring topics and users in Git |
| Kafka Exporter working set | — | Price of the lag metric |
| Host page-cache pressure and swap during bring-up, with ZFS ARC capped | With and without the Kafka wave | The failure seen before on this host was swap during bring-up, not pod OOM |
| Bring-up time added to `make up` | — | A stopping criterion in its own right |
| Per-consumer and per-relay client overhead in a service pod | — | Small, but multiplied by every service that joins |

**To measure if RabbitMQ is ever added:** the same list, for a 1-node and a
3-node `RabbitmqCluster`. Two documented facts set the shape: the Cluster
Operator's default memory limit is **2 Gi per node** (CPU 2000m), and the quorum
queue docs say the shared write-ahead log's memory footprint can reach
**512 MiB** under default settings and recommend allocating a node "at least 3
times the memory of the effective WAL file size limit". Add the Cluster Operator
and the Messaging Topology Operator pods. The decisive number is not either
broker alone but **both together with the platform**, since that is the state
"Kafka first, RabbitMQ later" would eventually reach.

### Designing for coexistence now

Five choices are cheap while there is one producer and no consumer, and
expensive once several services depend on them. None requires RabbitMQ to exist.

| Choice | Broker-neutral form | What it costs now | What it saves later |
|---|---|---|---|
| **Event envelope** | Identity, type, schema version, time, aggregate key and trace context are fields of the event (see [the envelope](#an-event-envelope)), mapped onto broker metadata by the adapter. Nothing a consumer needs lives only in a Kafka header, partition number or offset. | A little duplication (id in payload and header). | The same event can be published to an exchange or read from a queue without changing the consumer's code or its dedupe key. |
| **`Publisher` / consumer seam** | Services depend on an interface — `Publish(ctx, event)` exists already in payment — and a handler signature `Handle(ctx, event) error` whose return value means "done", "retry" or "give up". The Kafka client appears only in the adapter. | Discipline: handlers may not reach for offsets, partitions or commit calls. Some Kafka features (transactions, exactly-once chains) stay unused behind a neutral seam. | A second adapter instead of a second implementation. It is **not** a rollback seam: switching back to the log publisher would mark unsent rows published ([Rollback](#moving-the-notifications-out-of-the-saga)). |
| **Naming** | Name the *event stream*, not the broker object: `<domain>.<aggregate>.events` style names with dots work as a Kafka topic name and as an AMQP routing key or exchange name. No `kafka-` prefixes, no partition numbers, no consumer-group names inside event names. | Agreeing on a scheme before there is much to name. | No rename across services, ACLs, dashboards and alerts when a second broker carries a subset of the same streams. |
| **Dedupe** | The consumer's event table keyed on subscription and event id, with the event's state, written in the same transaction as the side effect. It does not rely on the idempotent producer, on Kafka transactions, or on a RabbitMQ delivery tag. | One table and one insert per event in every consumer. | Correctness is identical on either broker, across a relay restart, a rebalance, a redelivery, or the same event arriving through both brokers during a migration. |
| **Retry policy as data** | "N attempts, this back-off, then dead-letter" is a consumer configuration: in place with key blocking on event topics, retry topics on command topics. | Writing the retry adapter once. | The same policy maps onto RabbitMQ's delivery limit, delayed retry and dead-letter exchange without touching handlers. |

The honest cost of neutrality: an abstraction over two brokers when only one
exists is exactly the premature abstraction the Go-client section warns about. The
line this research suggests examining is narrow — **neutral envelope, neutral
handler signature, neutral dedupe** — and stops short of a general "messaging
framework". Topic design, partitioning and lag remain Kafka concepts and should
stay visible as such.

### Go client

| Client | What was verified (Context7, 2026-12-17) | Cost |
|---|---|---|
| **franz-go** (`twmb/franz-go`) | Pure Go. Idempotent production on by default with `acks=all`. Transactions and consume-transform-produce sessions. KIP-848 server-side balancing. **Share-group consumers (KIP-932)** with accept / release / reject / renew. `kotel` plugin for OpenTelemetry tracing (propagation through record headers) and metrics. README claims coverage through Kafka 4.4+. | Single primary maintainer. Rebalance-safe committing needs deliberate options (`BlockRebalanceOnPoll`, `AutoCommitMarks`). |
| **confluent-kafka-go** | Wraps librdkafka. `CGO_ENABLED` must not be `0`; Alpine builds need `-tags musl`. KIP-848 supported. | cgo in every service image and CI build — a break from the fleet's pure-Go builds. Share-group support not verified here. |
| **IBM/sarama** | Idempotent and transactional producer, consumer groups, version constants through Kafka 4.3.1. | KIP-848 and share-group support not verified here. KEDA's `kafka` scaler is built on it. |
| **segmentio/kafka-go** | Pure Go, simple reader/writer API. Its README states it is tested with Kafka 0.10.1.0 to 2.7.1 and that newer protocol features may be missing. | The audit found no idempotent-producer or transaction API in its docs. `ReadMessage` auto-commits before processing. |

**Where a wrapper would live.** `duynhlab/pkg` already holds per-concern modules
(`dbx`, `temporalx`, `obsx`, `proto`). An `eventx`-style module would carry the
envelope, the producer defaults, the consumer loop with dedupe, and the
instrumentation. The usual argument is to build it in the first service and
extract it when the second needs it. The owner chose otherwise (answer 28): the
module lives in `pkg` from the start, designed against order and payment as its
first two users.

### Event contract and schemas

| Option | Buys | Costs |
|---|---|---|
| **JSON + contract tests** | Matches the existing `JSONB` payload; readable in the log; no new tooling | Compatibility is only as good as the tests; no generated types across repos |
| **Protobuf in `pkg/proto` with buf** | Reuses the module and tooling the gRPC contracts already use; `buf breaking` gives CI-time compatibility; one source of types | Binary payloads are opaque in command-line tools and logs; the outbox column becomes `bytea` or carries encoded JSON |
| **Avro** | The format most Kafka tooling assumes | A new toolchain for a Go fleet that has none; in practice implies a registry, and it leans the contract toward Kafka |

| Schema governance | Buys | Costs |
|---|---|---|
| **CI-time compatibility only** | No new runtime component; breaking changes fail in the producer's PR; broker-neutral | A producer that skips CI, or a hand-published message, is not stopped |
| **Schema registry** | Compatibility checked when a schema is registered; what a serializer does with a schema that is not registered depends on its registration and lookup settings (it may register it, or use the latest registered version instead); schema ids in messages; discovery | A stateful service plus its storage and memory. Apicurio Registry is Apache-2.0, stores in PostgreSQL or Kafka, and implements the Confluent registry API. Confluent Schema Registry is under the Confluent Community License. Karapace was not audited. |

With one producing team and every schema in one repository, a registry enforces
what code review already sees. ADR-066's revisit trigger names the condition under
which that changes: "more independent consumers require replay and schema
governance".

### Observability

| Signal | Source | Why it matters |
|---|---|---|
| Consumer lag per group and partition | Kafka Exporter | The primary symptom of a stuck or slow consumer |
| Under-replicated / offline partitions, ISR shrinks | Broker metrics | Durability is degraded before anything fails |
| Active controller count, metadata quorum health | Controller metrics | Cluster cannot change state without a quorum |
| **Outbox oldest-unpublished age** | A gauge in the producing service (does not exist for payment today) | The only signal that sees "relay is down" — the broker cannot know about rows it never received. Broker-neutral. |
| Dead-letter topic depth and rate | Kafka Exporter or a consumer counter | A count-once event: per the platform's own alerting lessons it needs `increase()`, not `rate()` |
| Consumer-group liveness | Group state / member count | A group with zero members has lag but no pod to alert on — a vanished target cannot be caught by `up == 0` |
| Dedupe hits | Consumer counter | Shows how often duplicates really occur; a sudden rise means a relay or rebalance problem. Broker-neutral. |

**Traces.** OpenTelemetry's messaging conventions (v1.43.0) are all at
`Development` stability, and they make **span links**, not parent/child, the
default way to connect a consumer to the producer, because a batch has many
producers. RFC-0031 reserved `messaging.system` and `messaging.destination.name`
for the day a broker exists and forbids message bodies and unrestricted headers.
The owner ruled on the key (answer 29): it is not recorded on spans. That needs
code, not only a convention: the `kotel` plugin records the key through its
`KeyFormatter` option, whose documented default renders the key as a string
(pkg.go.dev, read 2026-12-21), so the `pkg` module sets a formatter that records
nothing on both the producer and the consumer side, and gate row G6 checks the
exported spans of both for the key, the payload and headers outside the allowed
set.

For the first problem a single trace id is achievable without span links: the
outbox row stores the trace context of the `ConfirmOrder` activity, the relay
produces with it in the `traceparent` header, and the consumer, which handles one
record at a time, continues that trace as a child. Span links remain the
convention for batch handlers.

**Autoscaling.** KEDA's `kafka` scaler scales on total lag (`lagThreshold`,
default 10) and, by default, will not scale beyond the topic's partition count
(`allowIdleConsumers` lifts that, to no benefit for a consumer group). This is a
natural sibling of ADR-055's Temporal-backlog scaler: same controller, a different
trigger. Whether the scaler reads share-group backlog was not verified.

### Local stack and the E2E audit

A bus changes the release gate. Candidate rows, to be designed with the gate's
owner — none exist today. For the first problem these are superseded by the
removal gate's rows G1–G9 ([below](#raised-by-the-answers--settled-2026-12-18)):

| Candidate row | Asserts |
|---|---|
| Publish | After a checkout, the outbox row is marked published and the record is in the topic with the expected key and headers |
| Consume | The consumer's side effect exists exactly once for that event id |
| Duplicate | Republishing the same event id produces no second side effect |
| Relay down | With the relay stopped, checkout still succeeds and outbox age rises; on restart it drains in order |
| Broker down | With the broker stopped, checkout still succeeds (the outbox buffers); on restart the backlog drains |
| Poison | A malformed record reaches the dead-letter topic and does not stall the partition |
| Trace | The consumer span links to the producer's trace (Phase C telemetry sanity) |

Each row needs a broker in compose, which lengthens bring-up. The owner runs
local-stack and Kind sequentially for memory reasons, so the bus adds to both
budgets separately rather than at once.

### Candidate first problems

| Candidate | What it exercises | What it does not | Cost to start |
|---|---|---|---|
| **Order outbox → notification consumer** (both post-confirm notifications on `order.confirmed`; chosen, answer 6 revised) | Outbox and relay in `pkg`, produce path, idempotent consumer, dead-letter path | Replay, fan-out | Two service repos plus `pkg`. Replaces `SendNotification`, `SendReceipt` and `SendRefundNotification` in one step (the refund notice was added when answer 5 was revised), so it forces the ADR-001 question. A receipt on `payment.captured` was the first candidate and was dropped: capture precedes the pivot ([below](#order-confirmed-to-notifications-end-to-end)) |
| **Order status timeline by replay** | A second consumer group, replay from offset zero, a read model | Per-message retry | A new order outbox (`order.confirmed` and friends) — order's outboxes today only start workflows |
| **Audit trail consumer** | Long retention, append-only sink | Anything interactive | Smallest consumer; least like a real product need |
| **Second-consumer fan-out** | Group independence; one consumer lagging without affecting the other | — | Only meaningful after the first consumer exists |
| **Lag-driven autoscaling** | KEDA `kafka` scaler, partition-count ceiling | — | Needs load; reuses `scripts/k6/` |

The first candidate is the one RabbitMQ would serve best; the second and third
are the ones only a log serves. Which is picked first says a lot about whether
Kafka-first is being tested on its strengths.

**Exit and rollback.** The `Publisher` interface is the seam, but the exit is
pausing the relay, not reverting the sink to the log publisher: the log
publisher marks rows published and the cleanup deletes them, so a switch back
would silently drop every event not yet on Kafka. A paused relay lets the outbox
accumulate facts until the bus returns ([Rollback](#moving-the-notifications-out-of-the-saga)). What does not roll back for free
is a saga step that was removed — restoring it is a new worker build and a drain.
That asymmetry argues for adding the consumer **alongside** the saga step and
removing the step only after the consumer has been proven. Stopping criteria
belong in the RFC: for example a memory ceiling on Kind, a bring-up time ceiling,
or "no second consumer within a stated period".

## Candidate design from the owner's answers

The owner's answers ([Open questions](#open-questions)) narrow the candidate
shapes above to one design. Every node, topic and table in this section is
**reference — not deployed**; the RFC turns it into a proposal and its ADRs into
decisions. Names follow answer 14 and are illustrative until the RFC fixes them.
Items still open for the Kind phase are labelled **open — Kind phase**.

The topologies and the three scenarios are Draw.io views generated from IRs in
[`docs/architecture/messaging/`](../../../architecture/messaging/README.md) with
the `homelab-drawio` skill. In the topologies every added component and path is
dashed and labelled **reference**; in the sequence views every message is part
of the research design, and a participant is dashed and labelled **reference**
when it is new. The key
lifecycle and the cut-over order branch, so they stay Mermaid.

### Phase 1: local-stack topology

*Which containers the first phase adds to compose, and which service writes or
reads which topic.*

<p align="center"><a href="../../../architecture/messaging/rfc0035-local-stack.svg"><img src="../../../architecture/messaging/rfc0035-local-stack.svg" alt="local-stack phase: order-worker and order-service write and relay order.confirmed, payment relays its events in a second phase, three Kafka nodes, notification and order-timeline consumers, one Postgres container" width="960"></a></p>
<p align="center"><sub>Source <a href="../../../architecture/messaging/rfc0035-local-stack.drawio"><code>messaging/rfc0035-local-stack.drawio</code></a> · <a href="../../../architecture/messaging/img/rfc0035-local-stack.png">PNG</a></sub></p>

Three nodes in compose are dual-role (controller and broker) because compose has
no operator; their memory is the first measurement of this phase
([what to measure on compose](#memory-what-to-measure)).

### Phase 2: the Kind topology

*Where each part would live on Kind, and which of the Kind-phase questions each
one carries.*

<p align="center"><a href="../../../architecture/messaging/rfc0035-kind.svg"><img src="../../../architecture/messaging/rfc0035-kind.svg" alt="Kind phase: Flux, cert-manager, vmagent and KEDA; KafkaTopic and KafkaUser in Git; Strimzi Cluster Operator, Entity Operator, Kafka cluster and Kafka Exporter; payment, order and notification" width="960"></a></p>
<p align="center"><sub>Source <a href="../../../architecture/messaging/rfc0035-kind.drawio"><code>messaging/rfc0035-kind.drawio</code></a> · <a href="../../../architecture/messaging/img/rfc0035-kind.png">PNG</a></sub></p>

The Flux placement of these objects is the
[wave diagram](#where-a-broker-wave-would-sit-in-the-flux-chain). Which identity
the `KafkaUser` carries, where its Secret comes from, and whether `apps-local`
waits for the bus are listed under
[Deferred to the Kind phase](#deferred-to-the-kind-phase).

### Order confirmed to notifications, end to end

*The first problem (answer 6, revised 2026-12-21) on the happy path: from the
confirm pivot to the two customer notifications. Reference, not deployed.*

<p align="center"><a href="../../../architecture/messaging/rfc0035-order-confirmed.svg"><img src="../../../architecture/messaging/rfc0035-order-confirmed.svg" alt="Sequence: ConfirmOrder writes the order status and an order.confirmed outbox row in one transaction, the order relay claims the head of each key, produces with acks=all and marks the row published, notification consumes, writes the event id and two inbox rows in one transaction, then commits the offset" width="960"></a></p>
<p align="center"><sub>Source <a href="../../../architecture/messaging/rfc0035-order-confirmed.drawio"><code>messaging/rfc0035-order-confirmed.drawio</code></a> · <a href="../../../architecture/messaging/img/rfc0035-order-confirmed.png">PNG</a></sub></p>

Why `order.confirmed` and not `payment.captured`: the saga sends both
notifications only after `ConfirmOrder`, the pivot
([`docs/api/temporal.md`](../../../api/temporal.md)). Capture comes before the
pivot, and if confirmation fails the saga refunds and sends a refund
notification instead; a receipt triggered by capture would tell the customer
about an order that then failed. The capture event also carries only
`payment_id` and `amount_minor`, not the user or the order the email needs.
`order.confirmed` is written by the `ConfirmOrder` activity in the same
transaction as the status change, and carries what both emails need:
`order_id`, `user_id`, `total_minor`, the order `version` as the sequence, and
the trace context. `payment.captured` stays on the bus for the order timeline
(second phase).

The consumer writes the same delivery keys the saga writes today, so the
existing unique index keeps one row per order and kind even if the old and the
new path ever both ran. The event-id dedupe table covers everything else the
consumer writes (the sequence per key, the failure tables).

### Every order status change is an event

The relay's ordering rule needs gap-free sequences per key, and the order's
`version` column is not gap-free from the point of view of `order.confirmed`:
it starts at 1 when the order is created and rises on every status change
(`order-service/db/migrations/sql/000011_order_status_model.up.sql`,
`internal/core/repository/postgres_order_status_writer.go`, the only statement
that increments it). Publishing only `order.confirmed` would give a new
order's first event a sequence of 2 or more with nothing before it.

The candidate, chosen by the owner on 2026-12-21 together with a refactor of
order-service: **every write that changes `version` also writes an outbox
row**, in the same transaction, with the new version as its sequence. Order
creation writes `order.created` with sequence 1. The status writer is the single
place both happen, and a repository test fails any status change that leaves
no outbox row. Consequences:

- The stream `order.orders.events.v1` carries every lifecycle step, which the
  order timeline (second phase) needs anyway.
- A consumer that cares about one type still reads all of them: for any other
  type it only advances the key's last applied sequence. Notification sends the
  confirmation and receipt on `order.confirmed`, and the refund notice on
  `order.cancelled` or `order.failed` when the event carries a refund.
- Each order produces several events, not one. At this platform's volume that
  is a few rows per checkout; the relay batch and the cleanup absorb it.
- The removal gate can test order, because each key now has three or more
  consecutive sequences (G4).

### The confirm pivot settles before anything is published

Moving notifications onto the bus changes what a failed `ConfirmOrder` means.
Today the activity runs with the saga's default options, five attempts
(`activityOptions()` in `internal/saga/workflow.go`), and any failure takes the
compensation branch: refund, cancel shipment, release stock. If the transaction
committed but the completion never reached Temporal and the attempts ran out,
the saga would refund an order whose `order.confirmed` row was already
committed and published: the customer receives a confirmation, a receipt and a
refund notice.

The candidate, also part of the order-service refactor:

| Outcome of `ConfirmOrder` | How it is signalled | What the saga does |
|---|---|---|
| Definite business refusal: the authoritative command, after its replay check, finds the order no longer `pending` and refuses the transition | Non-retryable application error; the transaction did not commit | Compensate, as today. The refund notice now comes from the order's terminal event ([below](#customer-notices-follow-the-orders-own-order)) |
| Infrastructure failure (database, pooler, network), a concurrency conflict (`ErrConcurrencyConflict` is already retryable), a timeout, or any outcome that is not a definite refusal | Retryable error | Retry the same command, with unlimited attempts and **no elapsed bound that leads to compensation**. The command is idempotent (`applyOrderCommandOnce` replays a committed command), so a retry after a lost completion returns success |

There is deliberately no third row. A read of the order's status cannot decide
the outcome: a confirm transaction still in flight can commit after the read,
and the refund is an external side effect that would already have started.
Only the command itself, retried until it answers, settles the pivot.

The cost is that a long database outage leaves workflows waiting at the pivot
instead of refunding. An alert on the activity's attempt count and the
workflow's age pages an operator, who resolves through the order's existing
`manual_review` path if the outage cannot be fixed; order-service already keeps
a `confirmed → manual_review` edge for exactly this ambiguous seam
(`internal/core/domain/order_status.go`). Gate row G8 drills both rows.

### Customer notices follow the order's own order

Moving only the two success notices onto the bus would leave the refund notice
on the saga's gRPC path, and two paths cannot be ordered against each other: with
Kafka down, an order confirmed and then cancelled would send its refund notice
at once and its confirmation and receipt only when Kafka returns. The owner chose
on 2026-12-21 to move **all three** customer notices onto the bus (answer 5,
revised).

The order's terminal events carry the refund outcome. `CancellationWorkflow`
refunds before `cancelling → cancelled`, and the fulfillment saga refunds before
`pending → failed`, so both workflows record the refunded amount with that
transition, and the `order.cancelled` or `order.failed` event carries it.
Notification sends the refund notice when that amount is above zero, with the
same delivery key the saga uses today. Because every notice for an order now
comes from one key's stream, the consumer applies confirmation, receipt and
refund in the order they happened, whatever the outage.

That covers the converged paths only. Today a successful refund can also be
followed by a failed step (cancelling the shipment, releasing or disposing of
stock, or `CompleteCancellation` itself), and the workflow then attempts to park the
order in `manual_review` instead of `failed` or `cancelled` (if even that write
fails, the workflow fails and the order stays `pending` or `cancelling`); the refund notice has
already been attempted at that point (best-effort: a send that still fails after
its activity retries is logged and the workflow moves on). Which event carries the refund in that case,
and whether the customer hears of it before an operator resolves the order, is
an RFC question ([Q9](#open-for-the-rfc--design-detail-raised-by-the-third-review)).

### How the relay keeps key order

Answer 10 asks for per-key commit order from the first version. Kafka keeps the
order records were appended in; it cannot recover the order the database
committed them in. The candidate invariant for the claim-column relay:

1. **Sequence in the business transaction.** The outbox row's `sequence` is the
   aggregate's version, written in the transaction that changes it
   ([every status change is an event](#every-order-status-change-is-an-event)).
   Two transactions on one aggregate already serialize on its row, so sequences
   per key are gap-free and in commit order.
2. **Claim only the head of each key.** A per-aggregate **publication cursor**
   (`published_sequence`, starting at 0, in its own table) says how far a key
   has been published. Tx 1 claims, per key, only the row with
   `sequence = published_sequence + 1`, stamping a fresh **claim token**
   (unique per attempt) and `claimed_until`. Because the cursor, not the
   previous row, is the evidence, cleaning up published rows never blocks a
   key.
3. **Produce with no transaction open**, idempotent producer, `acks=all`, one
   record per key in flight.
4. **Mark only the attempt that still holds a live claim.** Tx 2 sets
   `published_at` and advances the cursor, in one transaction,
   `WHERE claim_token = $token AND claimed_until > now() AND published_at IS NULL`.
   An attempt whose lease ran out marks nothing, even before another attempt
   re-claims the row; the next attempt publishes the same event again. A token
   rather than the replica's name keeps a replica's own earlier attempt from
   marking a row it re-claimed.
5. **The consumer is the last line.** This orders **first publications**. A
   stale attempt can still append a copy after the new owner has moved on, so
   the physical log may hold an older sequence after a newer one. The consumer
   drops any event whose sequence is at or below the last applied one for its
   key. An event that skips a sequence is a transient error: it waits in place,
   and past the budget it blocks the key like any other failure.

The lease must be longer than the produce timeout, and the RFC fixes both
numbers. Gate row G4 covers two relays and a lease expiry.

### An ordered event topic when a handler fails

*How in-place retry, dead-lettering and per-key blocking behave on an event
topic (answer 10, settled 2026-12-18, revised 2026-12-21). Reference, not
deployed.*

<p align="center"><a href="../../../architecture/messaging/rfc0035-ordered-failure.svg"><img src="../../../architecture/messaging/rfc0035-ordered-failure.svg" alt="Sequence: A1 exhausts its retry budget; one transaction under key A's lock records it as failed, blocks key A and records a dead-letter intent; the offset is committed and the relay publishes the dead-letter copy; A2 is parked while B1 flows; the operator replays A1 with a new request id and the key drains in bounded batches until no parked rows remain" width="960"></a></p>
<p align="center"><sub>Source <a href="../../../architecture/messaging/rfc0035-ordered-failure.drawio"><code>messaging/rfc0035-ordered-failure.drawio</code></a> · <a href="../../../architecture/messaging/img/rfc0035-ordered-failure.png">PNG</a></sub></p>

**One row per key serializes everything.** The consumer keeps, per subscription
and key, a key-state row: the last applied sequence, whether the key is
flowing, blocked or draining, and a drain cursor. The normal handler, parking,
replay, skip and unblock all lock that row first (`SELECT … FOR UPDATE`), so a
live event cannot be parked after the drain decided the key was empty.

**The failure transition is one database transaction.** Under that lock,
storing the failed event, marking the key blocked and recording the dead-letter
intent commit together, in the consuming service's database, before the offset
is committed. The dead-letter copy then leaves through the service's own `pkg`
relay, like any outbox row. Each crash point has one outcome:

| Crash | What happens next |
|---|---|
| Before the transaction commits | The record is read again and retried |
| After the commit, before the offset commit | The record is read again; it is already stored as failed, so nothing changes |
| Before the dead-letter copy is acked | The relay sends it again; the consumer side ignores the repeat |

**Events have states, replays have their own identity.** A stored event is
`failed`, `parked`, `applied` or `skipped` for its subscription. A normal
delivery of an event that is already stored changes nothing. A replay is a
separate request with its own id that names the failed event: the operator's
tool records it (repeating the request is harmless), the relay sends the event
to the consumer's private replay topic with the request id in a header, and the
request id is how the consumer tells a replay from a redelivery even though the
event id is the same. Whether a given request may still apply the event (it may
be stale, or the event already skipped) is a separate check
([Q1](#open-for-the-rfc--design-detail-raised-by-the-third-review)); the key
stays blocked until the failed event is applied or skipped. Skipping marks the event
`skipped` and advances the key's sequence past it.

**Draining is bounded.** Recovery does not apply every parked event in one
transaction: the key moves to `draining`, and each transaction applies at most
a fixed batch in sequence order and moves the cursor with it. A parked event
that fails in a batch blocks the key again at that event, keeping the earlier
batches. The key returns to `flowing` only in the transaction, under the lock,
that finds no parked event left; live events for the key are parked until
then. The consumer framework also caps parked events per key, and crossing the
cap is an alert, so a key cannot accumulate an unrecoverable backlog unseen.

**When the record cannot be read.** Three cases, decided per case:

| Case | Outcome |
|---|---|
| Key and envelope readable, payload undecodable or schema version unknown | Permanent error: the failure transition at once, key blocked |
| Key readable, envelope unreadable | Blocks that key like the case above, stored under the fallback identity below |
| Key missing or unreadable | The key cannot be blocked. The record is stored under the fallback identity, dead-lettered and alerted, and the partition continues; this is counted as an ordering exception, because later events for the unknown key are not held |

A record without a readable event id is stored by its fallback identity — topic,
partition and offset — with the raw bytes, the headers and the decoding error,
so redelivery still finds it. Producers are the platform's own relays, so these
cases are producer bugs; the alert says so.

### The lifecycle of one key

*The states a key moves through in one consumer group on an ordered topic.
Reference, not deployed.*

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Flowing
    Flowing --> Retrying: transient error or sequence gap
    Retrying --> Flowing: handler succeeds
    Retrying --> Blocked: retry budget spent, failure stored
    Flowing --> Blocked: permanent or undecodable, failure stored
    Blocked --> Blocked: park later events
    Blocked --> Draining: failed event applied or skipped
    Draining --> Draining: one bounded batch
    Draining --> Flowing: none parked, unblock under lock
    Draining --> Blocked: a parked event fails
```

`Blocked` is the state the alert watches: the count of blocked keys and the
depth of parked events are the two metrics the consumer framework exports for
it. A record with no readable key never enters this machine; it is dead-lettered
and counted separately.

### A command topic when a handler fails

*Unordered retry on a command topic (answer 17, settled 2026-12-18, revised
2026-12-21). Reference, not deployed.*

<p align="center"><a href="../../../architecture/messaging/rfc0035-command-retry.svg"><img src="../../../architecture/messaging/rfc0035-command-retry.svg" alt="Sequence: a send-email command fails, is written to the 30 second retry topic and acknowledged before its offset is committed, then to the 5 minute retry topic, then to the dead-letter topic, while the command partition keeps moving" width="960"></a></p>
<p align="center"><sub>Source <a href="../../../architecture/messaging/rfc0035-command-retry.drawio"><code>messaging/rfc0035-command-retry.drawio</code></a> · <a href="../../../architecture/messaging/img/rfc0035-command-retry.png">PNG</a></sub></p>

Every hop waits for the broker's ack before the offset it came from is
committed; a publish that fails is retried in place and the offset stays put, so
the command partition keeps moving only while handoff to the retry topic
succeeds. A crash between an ack and its commit puts a second copy on the next
topic. Hops do not try to dedupe that copy, since a durable record of each hop
would be a second write beside the publish; instead the handler records the
command id together with the command's business effect, and a copy of a command
already done does nothing.

A retry topic holds one delay, so due times arrive **roughly** in order. Its
reader pauses the partition until the head is due (franz-go
`PauseFetchPartitions`), which delays a record behind a late head: concurrent
publishers and send retries can append an older due time after a newer one. The
RFC states the acceptable lateness rather than an exact delay. Moving a command
aside gives up order, which commands do not need; it costs two extra topics per
command topic and those duplicates. The tiered retry is written only when the
first command topic exists; the first problem uses an event topic.

### Retention and recovery

Kafka's 7-day retention (answer 16) bounds what Kafka can replay, and with a
per-partition byte cap a burst can delete segments sooner: Kafka deletes a
segment once either the time or the size limit is passed. Nothing that must
outlive that may live only in Kafka:

| State | Where it lives | Kept |
|---|---|---|
| Unresolved failures and parked events | The consuming service's database | Until an operator resolves them; Kafka retention cannot expire them |
| Dead-letter topic | Kafka | 7 days or its byte cap; an inspection copy, not the source of truth |
| Event-id dedupe rows | The consuming service's database | Until no event older than them can arrive: not before the topic's retention has passed, and never while an unresolved failure or an open replay request for that key exists |
| Business-effect keys (delivery keys, command ids) | Beside the effect | For the life of the effect, so a very late duplicate still does nothing |
| Key-state rows (last applied sequence) | The consuming service's database | While the aggregate can still change |
| Published outbox rows | The producing service's database | At least the topic's retention; the publication cursor, not these rows, is what the relay reads |
| Publication cursor per aggregate | The producing service's database | For the life of the aggregate |

**Recovery horizon.** Inside it (the topic still holds the records), a consumer
recovers by reading again. Beyond it, recovery is a rebuild: re-publish from the
producer's outbox for the window it still holds, or rebuild the consumer's state
from the source database, chosen per consumer in the RFC.

**A consumer must not jump silently.** In franz-go (Context7, 2026-12-21) the
default reset is a one-minute rewind, and a committed offset below the log start
resumes at the log start, skipping records retention already deleted. The
framework sets `ConsumeResetOffset(kgo.NoResetOffset())`, which makes any
`OffsetOutOfRange` fatal for that partition, and alerts on it. A group with no
commit at all starts from the configured start offset, so a new group and a
group whose commits expired look the same to the client; the framework
therefore records in its own database that a group was initialized, and refuses
to start from the beginning when that record exists but Kafka has no commit.
The three cases — new group, expired commits, offset below the log start — are
separate rows in the RFC's test plan.

### Moving the notifications out of the saga

*The order of work for answer 5 (no side-by-side period) and the gate that
protects it. Reference, not deployed.*

```mermaid
flowchart TB
  B0["Refactor order-service:<br/>every status change writes an event,<br/>pivot retries until it settles"]
  B1["Build the new path<br/>relay, topic, consumer<br/>same delivery keys as the saga"]
  B2["Activities read a switch:<br/>notify through the bus, so they<br/>return without sending"]
  B3["Add audit rows G1–G9<br/>to the local-stack E2E audit"]
  G{"G1–G9 all pass on local-stack<br/>with the switch on?"}
  FIX["Fix and rerun"]
  RM["Separate PR: remove the three<br/>notice activities, amend ADR-001,<br/>new worker build"]
  OK["Notifications travel<br/>on the bus only"]
  RB["Rollback (reference): before removal, switch off<br/>after removal: revert, new worker build;<br/>then resume the relay and drain"]

  B0 --> B1 --> B2 --> B3 --> G
  G -->|"no"| FIX --> G
  G -->|"yes"| RM --> OK
  OK -.->|"reference: only if the bus path fails"| RB

  classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
  classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
  classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
  class B0,B1,B2,B3,FIX service;
  class RM,OK worker;
  class RB planned;
```

**Why a switch, and why it keeps answer 5.** The gate must prove that the bus
path delivers on its own. If the saga kept sending while the gate ran, the
delivery key would make the old path produce exactly one row even with a dead
consumer, and every row would pass. The switch makes all three notice
activities — `SendNotification`, `SendReceipt` and `SendRefundNotification`, in
both workflows — return without calling notification-service; they stay
scheduled, so workflow history and versioning do not change. Only one path
sends each kind at any time, which is what answer 5 asked for. Gate row G7
proves the gate can fail.

**Rollback and recovery are two procedures.** *Rollback* stops depending on the
bus. Before the removal PR it is turning the switch off; after it, reverting
the PR and rolling out a new worker build. Workflows already past the pivot keep
the version they started on, so orders confirmed during a bus outage are not
picked up by the saga. Throughout, the relay is **paused**, never switched back
to the log publisher: the log publisher marks rows published and the cleanup
deletes them, so switching would drop the backlog silently. *Recovery* then
delivers what the bus owes: record the oldest unpublished outbox row (the
watermark) and the orders behind it, resume the relay, and verify that every
order from the watermark on has exactly one row per notification kind — the
delivery key makes any overlap with the saga's own sends harmless. Gate row G9
runs both.

The rows G1 to G9 are listed under
[Raised by the answers](#raised-by-the-answers--settled-2026-12-18).

---

## Alternatives

The owner chose **Kafka first** (answer 1), with RabbitMQ not rejected; this
section records what that choice was weighed against, in two layers: which broker strategy, and what else could do the job.

### Broker strategy: one broker, two, or one then the other

| Strategy | What you get | What it costs |
|---|---|---|
| **1. Kafka only** | One system to run, monitor, upgrade and teach. Replayable log, independent consumer groups, compaction. Queue-style work is done with retry and dead-letter topics, or with share groups. | All per-message behaviour (delay, attempt counting, dead-lettering, priority, TTL) is application code or rests on share groups, whose dead-letter story this research could not verify. Committing to "only" forecloses the cheaper tool for work-queue problems. |
| **2. RabbitMQ only** | Per-message acknowledgement, delivery limit, dead-letter exchange, delayed retry, priorities and routing as broker features; confirms after quorum persistence; streams where replay is wanted. | No compaction or tiered storage; replay has to be planned per stream; fan-out is a queue per consumer; the Kafka operations skill — the stated learning goal — is not acquired; ADR-066's revisit trigger pointed at a log-style broker. |
| **3. Kafka first, RabbitMQ later as a complement** (owner's direction, 2026-12-17) | The memory budget is spent on one broker now. The log arrives first, which is the capability nothing else on the platform has. RabbitMQ stays available for the workloads it is better at, added only when one exists. | The first consumer may be a work-queue-shaped problem solved the harder way on Kafka. Keeping the door open has a price paid now: the [coexistence discipline](#designing-for-coexistence-now). "Later" needs a concrete trigger, or it is either never or on impulse. Eventually two brokers must fit in memory together, which is unmeasured. |
| **4. Both at once** | Each workload on the tool that fits from day one; both sets of failure modes available to drill. | Two operators, two clusters, two secret and TLS integrations, two sets of dashboards, alerts and runbooks, two client libraries, a longer E2E gate — before either has a second consumer. On a host with about 20 GB for Kind, this is the option the stated constraint rules out today. |

**What Kafka covers adequately by itself**, so that it is not a reason to add
RabbitMQ:

- Fan-out of facts to several independent consumers, and replay for a new one.
- Per-key ordered processing.
- Latest-state-per-key topics (compaction).
- At-least-once side effects with a small, fixed retry policy — retry and
  dead-letter topics are extra code written once in a shared consumer framework.
  With per-key blocking, durable failure state and replay tooling it is the most
  intricate code in the module, not a few lines.
- Lag-based autoscaling.
- Queue-style consumption where order does not matter, **if** share groups hold up
  under verification (production-ready since 4.2; client support confirmed in
  franz-go; dead-letter behaviour unverified).

**Workloads that would justify adding RabbitMQ**, because building them on Kafka
means re-implementing a broker feature in every consumer:

- **Per-message work queues with varied, long or per-message delays** — "retry
  this in 15 minutes, that in 6 hours". Kafka retry topics handle a few fixed
  delay tiers; arbitrary delays are awkward.
- **Dead-lettering as an operational workflow** — many queues, each with its own
  limit, inspected and re-queued routinely.
- **Priority or expiry** — work that must overtake other work, or that is
  worthless after a deadline (per-message or per-queue TTL).
- **Routing by content or pattern** — one publisher, many queues selected by
  routing key or topic pattern, where consumers should not receive and discard.
- **Request/reply or task distribution** to a pool of workers where the sender
  wants one handler and an outcome — though on this platform that is first a
  Temporal question, not a broker one.
- **Many small, slow, independent jobs** where one stuck job must never delay the
  next and order is irrelevant — if share groups turn out not to cover it.

**A concrete revisit trigger rather than a promise.** Candidates for the RFC to
choose from, each observable:

| Candidate trigger | Observable as |
|---|---|
| A second consumer needs per-message delay or priority that the shared retry loop cannot express | A design note or PR adding delay tiers or a scheduler on top of Kafka |
| Retry/dead-letter code is being written a third time, or diverges between services | Code review; three copies is the conventional point to stop |
| Share groups fail verification for the pinned Kafka version (no dead-letter path, client gaps, or a drill shows records lost or stuck) | The verification row in the RFC's test plan |
| A work-queue workload appears that is not a saga step and does not need replay | A new service contract in `docs/api/` |
| Measured memory shows both brokers fit with a stated headroom | The measurement table above, filled in |

The last row is a **precondition**, not a reason: without it the other triggers
lead to "replace", not "add".

### Other ways to do the job

| Option | Pros | Cons |
|--------|------|------|
| **A. Apache Kafka on Strimzi** (primary direction) | Replayable log; independent consumer groups; per-key ordering; compaction; the largest ecosystem; the most transferable operations skill. Topics, users and ACLs as custom resources fit the platform-owns-authorization pattern. Share groups (4.2+) cover queue-style work. | Heaviest footprint (JVM brokers, operator, exporter); retry, delay and dead-lettering are application code for consumer groups; durability by replication is weak on a single host; partition count is a near-permanent choice; two coupled version pins. |
| **B. RabbitMQ quorum queues (+ streams)** | Per-message ack, delivery limit, dead-letter exchange and (4.3) delayed retry are broker features; confirms after quorum persistence; flexible routing; streams give replay where needed; operators manage cluster and topology declaratively. | Acknowledged messages are gone from queues, so replay needs a deliberate stream; no compaction or tiered storage; fan-out is a queue per consumer; three Erlang nodes are not free either (default operator limit 2 Gi per node); the Kafka-operations skill is not learned. |
| **C. Keep extending the Temporal saga** (do nothing new) | No new infrastructure; no new memory; one execution history; proven here. | Every reaction is a saga edit and a versioned rollout; no fan-out to unknown consumers; no replay; the payment outbox stays unused and its relay defect stays latent. |
| **D. Temporal as the queue** (each reaction a child workflow or one-step workflow) | Reuses the engine; retries, timers and visibility for free; no broker. | The producer must know every consumer (it starts their workflows); not a publish/subscribe model; history volume grows per event. |
| **E. PostgreSQL as the bus** (outbox + `LISTEN/NOTIFY` or polled inbox tables across services) | No new component; transactional. | Cross-service database coupling the platform has been removing; no consumer groups, lag metrics or replay tooling; does not teach broker operations. |
| **F. Redpanda instead of Apache Kafka** | Kafka-compatible clients; typically smaller footprint — directly relevant to the memory constraint. | BSL-licensed core; different operational model; the learning goal ("run Kafka") is only half met. Its footprint here is as unmeasured as Kafka's. |
| **G. NATS JetStream** | Small footprint; streams and work queues in one binary. | Not audited in this research; listed so its absence is visible. A different ecosystem from both Kafka and RabbitMQ. |

### Where RabbitMQ would fit the present need better

Stated plainly, because the owner asked for it:

- **The need that exists today is one producer and one candidate consumer doing a
  per-message side effect** (send the post-confirm notifications). That is a work queue with retries
  and a dead-letter path. RabbitMQ provides exactly that as broker features;
  Kafka consumer groups require the application to build it. Kafka share groups
  narrow the gap, but they are one year into production status and this research
  could not confirm a dead-letter facility for them.
- **Volume is tiny.** Nothing here needs Kafka's throughput, and ordering across a
  handful of order events is a weak requirement.
- **Durability on one host.** A quorum queue confirms after the quorum has
  persisted the message. Kafka's default relies on replicas failing
  independently, which a single Kind host cannot give.

**What choosing Kafka first costs, given that:** memory spent on the heavier
broker; retry-topic and dead-letter code (or an early bet on share groups) before
the first useful consumer; a partition-count and keying decision made with almost
no data; and a longer E2E gate.

**What choosing Kafka first buys that RabbitMQ first would not:** replay for
consumers that do not exist yet (the order timeline, an audit trail) without
planning a stream in advance; compaction; the ADR-066 revisit trigger answered
with the tool that trigger named; and hands-on practice with ISR, KRaft quorums,
rebalances and lag — the stated purpose of this platform. If the goal is the
smallest system that delivers a notification, RabbitMQ fits better. If the goal
is to learn to operate a replicated log, and to have one when the second and
third consumers arrive, Kafka fits better. Those are different
goals, and the RFC should say which one it is serving.

---

## Open questions

The owner answered the questions this research raised on 2026-12-17. The answers
are recorded here as inputs to the RFC; the RFC and its ADRs are where they
become decisions, with the tradeoffs argued in full. Two standing instructions
came with them: the codebase may be refactored or rebuilt without migrations
(Kind and local-stack are always built from scratch), and code that more than one
service needs lives in `duynhlab/pkg` from the start.

### Answered by the owner (2026-12-17, revisions dated in the rows)

| # | Question | Owner's answer | Cost the owner accepted |
|---|----------|----------------|-------------------------|
| 1 | Which broker first, and what triggers the second? | Kafka first. **No trigger is set** for RabbitMQ; it stays a compared alternative | No scheduled point to revisit the choice |
| 2 | How much coexistence discipline now? | A thin broker-neutral seam in `pkg`: envelope, publisher and handler interfaces, dedupe in a database table. Kafka is the only implementation | Kafka transactions and exactly-once chains stay unused behind the seam |
| 4 | What may travel on the bus? | Committed facts, **and** asynchronous commands outside the saga (one receiver, no compensation — for example a send-email request). Saga steps with compensation stay gRPC under Temporal | A rule separating command topics from event topics; ADR-001 is amended, not replaced |
| 5 | Do `SendNotification` / `SendReceipt` leave the saga? | Yes, in one step — no side-by-side period. `ClearCart` stays in the saga. **Revised 2026-12-21:** `SendRefundNotification` leaves both workflows too, so every customer notice for an order travels on one ordered stream ([why](#customer-notices-follow-the-orders-own-order)) | No comparison window; the gate rows must pass, with the activities switched off, before they are removed |
| 6 | Which first problem? | The customer notices of an order through notification: confirmation and receipt on `order.confirmed` (the refund notice joined them in answer 5's revision); then the order timeline as a second consumer. **Revised 2026-12-21:** first answered as "the payment receipt" on `payment.captured`; changed because capture precedes the confirm pivot | Starts on the queue-shaped side, where Kafka is weakest; order, not payment, is the first producer |
| 7 | Which goal does the RFC serve? | Learning to operate Kafka the way production does | Heavier than the present need justifies |
| 8 | Outbox relay shape | Claim column with short transactions first; Debezium on Kafka Connect as a later learning phase | Two mechanisms to understand for a while; the Debezium slot would sit beside PeerDB's on `product-db`, each allowed to retain up to 1 GB of WAL on the same volume, and would need its own alerts |
| 9 | Outbox schema | One shared outbox shape, built fresh in `pkg`: UUID event id, aggregate key, per-aggregate sequence, order id for correlation, schema version, trace context | `payment_outbox` is replaced rather than migrated |
| 10 | Is per-key commit order required? | **Yes, from the start** | A more complex relay and lower relay throughput; how it combines with retry is settled [below](#raised-by-the-answers--settled-2026-12-18) |
| 11 | Serialization | Protobuf in `pkg/proto` with buf | Payloads are not human-readable |
| 12 | Schema registry | None; buf compatibility checks in CI | Nothing enforces compatibility at run time |
| 13 | Envelope | A house envelope that borrows CloudEvents field names | CloudEvents still has to be audited before the RFC fixes the names |
| 14 | Topic granularity and naming | Versioned topics. An event topic `<domain>.<aggregate>.events.v1` has one writer, the producing domain. A command topic `<service>.commands.v1` has one reader, the receiving service, which owns it; several callers may write to it, each granted by ACL (settled 2026-12-18). Retry and dead-letter topics are private to the consumer | Consumers filter by type; a breaking schema change opens a `v2` topic |
| 15 | Partitions and key | 3 partitions, keyed by aggregate id | Raising the count later moves keys between partitions |
| 16 | Retention | 7 days, time-based deletion, no compaction | 7 days is the time target, not an exact window: Kafka deletes whole segments, so some records stay readable a little longer, and the per-partition byte cap from the disk measurement can delete segments sooner |
| 17 | Retry and dead-lettering | Consumer groups; a consumer framework in `pkg` owns retry and dead-lettering. Retry topics serve command topics only; event topics retry in place and block the key on dead-letter ([below](#raised-by-the-answers--settled-2026-12-18)) | The most intricate code in the module, written and tested in-house |
| 18 | Who owns a dead-letter topic? | The service that owns the consumer owns the topic, the runbook and replay; the platform owns shared tooling and the alert template | One runbook per consumer |
| 27 | Go client | franz-go | One primary maintainer |
| 28 | Shared `pkg` module timing | From the start: outbox, relay, publisher, consumer framework, designed against payment and order as the first two users | Every change is a `pkg` release plus service bumps |
| 29 | Message key in telemetry | Not recorded on spans. Spans carry topic, partition, offset and event id; business ids stay in structured logs, joined by trace id | Finding a trace by order id goes through logs first |
| 31 | local-stack | **Three Kafka nodes in compose**, and local-stack is the first phase | Compose memory grows and must be measured; in exchange replication and failover can be drilled before Kind |
| 32 | Tiered storage to RustFS | Out of scope | Long history would have to live on broker disks |

### Deferred to the Kind phase

The owner will run Kafka on Kind through an operator, after local-stack, because
memory on Kind is short. These stay open until that phase and do not block the
RFC:

- [ ] **Memory budget on Kind** — the
      [measurements](#memory-what-to-measure) are taken when
      the Kind phase starts, not before the RFC.
- [ ] **One broker or three; dual-role or dedicated controllers.**
- [ ] **Strimzi and Kafka versions to pin.** Strimzi 1.3.1 (Kafka ≤ 4.3.2) or 1.4.0 (Kafka ≤ 4.4.0); the newest pair was only read from the supported-versions table, not from release notes.
- [ ] **TLS trust root:** Strimzi's own CAs, a `homelab-ca` listener certificate, or cert-manager-issued CAs? The maturity of Strimzi's `type: cert-manager` integration was not established.
- [ ] **Client identity:** mTLS `KafkaUser`, SCRAM, or `tls-external` from `homelab-ca`?
- [ ] **Credential delivery:** how a `KafkaUser` Secret written in `kafka` reaches `order`, `payment` and `notification`, with the CA bundle, and rotates without a restart storm; plus ACL denial tests ([identity matrix](#declared-in-git-illustrative-shape)).
- [ ] **Secrets:** is "the User Operator writes Kubernetes Secrets directly" an accepted exception to the OpenBAO/ESO path?
- [ ] **Does `apps-local` depend on the Kafka wave?**
- [ ] **Namespace tier and admission** for Strimzi's images; the image-source rule's scope for a new platform namespace was not traced.
- [ ] **Upgrade verification:** render diff only, or a drill?
- [ ] **KEDA:** does the `kafka` scaler work against the pinned Kafka version? Not verified.
- [ ] **Delivery of pages** for the consumer alerts (G5 on Kind): compose discards them by design.

### Raised by the answers — settled 2026-12-18

The first answers pulled against each other in four places. The owner settled
them on 2026-12-18; the RFC writes each down as a decision. The gate was revised
on 2026-12-21 ([why](#revised-after-review--2026-12-21)).

- [x] **Per-key order versus retry topics.** A message moved to a retry topic is
      overtaken by later messages for the same key, so ordered topics do not use
      retry topics. Settled:
      - Every event carries the aggregate's `sequence`, written to the outbox in
        the same transaction as the state change. Consumers detect late and
        repeated events from it, without relying on broker order.
      - Events carry the state after the change, not a delta, wherever the
        domain allows.
      - The `pkg` consumer framework takes a retry policy per subscription, and
        handlers return a typed error: transient or permanent. An untyped error
        counts as transient.
      - **Ordered (event topics):** transient errors retry in place with backoff
        while the partition waits, within a bounded budget (about two minutes is
        the starting figure); then the event is dead-lettered. Permanent errors
        dead-letter at once.
      - **Per-key blocking, from the first version.** When an event for a key is
        dead-lettered, the framework records the key as blocked for that
        consumer group and parks every later event for the key, in order, until
        an operator replays or skips the dead-lettered event. Other keys keep
        flowing. This needs a blocked-key and parked-event store owned by the
        consuming service (in its database, beside the dedupe table), an
        unblock/replay/skip tool, and metrics for blocked keys and parked depth.
      - **Unordered (command topics):** transient errors go to tiered retry
        topics (30 seconds, then 5 minutes, as starting figures), then to the
        dead-letter topic. The partition does not wait while handoff to the
        retry topic succeeds; a failed handoff holds the offset.
      - Replay from a dead-letter topic goes to a topic private to that
        consumer, never back to the shared topic, so other consumer groups do
        not process it twice. The stored failure in the consumer's database,
        not the dead-letter topic, is what replay reads (revised 2026-12-21;
        [failure transition](#an-ordered-event-topic-when-a-handler-fails)).

      Cost accepted: one transient failure stalls one partition (about a third
      of the keys) for up to the retry budget; a blocked key holds its events
      until someone acts on it; the blocking store and its tooling are the most
      intricate part of the consumer framework.
- [x] **Memory for three nodes in compose.** Three nodes stand. The first task of
      the local-stack phase is to measure them on the owner's machine and record
      the figures in the RFC. local-stack and Kind still never run at the same
      time.
- [x] **The gate for removing the saga's notification steps** (settled
      2026-12-18 as G1–G6; revised 2026-12-21 to G1–G9). The new path is built
      while the three notice activities are still in the workflows, behind a
      switch that makes them return without sending. The rows run on
      local-stack **with the switch on**, so only the bus can produce a
      notification. Only when all nine pass (G7 proves the gate can fail)
      does a separate PR remove the three activities and amend ADR-001.

      | Row | Check | Pass bar |
      |-----|-------|----------|
      | G1 | Place 50 orders on a fresh stack | Per order, by delivery-key kind: confirmation 1, receipt 1, refund 0; each row matches an event id in the consumer's event table; every order's first event has sequence 1; outbox rows published; consumer lag back to 0 |
      | G2 | Redeliver the same event (stop the consumer before it commits, restart) | Redelivery adds zero rows; the dedupe-hit counter rises |
      | G3 | Stop Kafka; place an order, let it confirm, cancel it; start Kafka | Checkout and the cancellation succeed; the outbox-age alert is active in vmalert and resolves; after Kafka returns the inbox holds confirmation, receipt and refund, applied in that order |
      | G4 | Drive orders through three or more status changes each, with two relay replicas and one lease expired mid-publish, one Kafka node killed, one consumer member killed mid-batch and one revoked gracefully | Every expected sequence is published at least once; every key's events are applied in sequence order with none missing; late copies are dropped without suppressing a legitimate event; other keys keep progressing; each order has the expected rows for its scenario (table below) |
      | G5 | Publish malformed records: bad payload with a valid key, unknown schema version, unreadable envelope with a valid key, no key | First three: stored (the third under its fallback identity), key blocked, dead-letter copy published. Fourth: stored, dead-lettered, partition keeps flowing. Each raises its alert, active in vmalert's `/api/v1/alerts` and resolving after the operator acts; compose discards notifications (`-notifier.blackhole`), so delivery of a page is a Kind drill |
      | G6 | Signals that replace the Temporal UI | Metrics and alerts for oldest outbox row age, consumer lag, dead-lettered count, blocked keys and parked depth; one trace id from `ConfirmOrder` through the relay to the consumer; with an identifiable test key, payload and header, none appears in exported spans from either side |
      | G7 | Negative control: stop the consumer group, place orders | G1 fails within its window: no notification rows. A gate that passes here measures nothing |
      | G8 | Two pivot drills. (a) Capture succeeds, `ConfirmOrder` refused (forced business error). (b) `ConfirmOrder`'s transaction is held open past 10 attempts' worth of backoff (twice the old five-attempt budget) and then commits, while its completion is also lost once | (a) `order_confirmed` 0, `receipt` 0, `refund` 1 (from `order.failed`); no `order.confirmed` event. (b) The workflow is still at the pivot while the transaction is held, then continues forward; `RefundPayment` is never scheduled; one row per success kind |
      | G9 | Rollback and recovery: stop Kafka, place orders, turn the switch off, record the outbox watermark, start Kafka, resume the relay | Orders placed after the switch get their notifications from the saga; orders behind the watermark get them from the bus once the relay resumes; every order ends with the expected rows for its scenario; no outbox row was deleted unpublished |
      | | *Expected rows, by delivery-key kind (confirmation / receipt / refund)* | Confirmed order 1/1/0; confirmed then cancelled with a refund 1/1/1; definite refusal with converged compensation 0/0/1; any redelivery adds 0 |

      The unique constraint G2 relies on already exists: notification-service's
      partial unique index on `delivery_key`, and the consumer writes the same
      keys the saga does (read 2026-12-21).
- [x] **Command topics versus event topics.** An event topic has one writer and
      any number of readers, and the event **types** on it are past-tense facts
      (`order.confirmed`). A command topic has one reader, the service that owns
      it, and may have several writers granted by ACL; the command types on it
      are imperatives (`send-email`). Topic names follow answer 14. Answer 14's single-writer rule applies
      to event topics. ADR-001's amendment states that compensating saga steps
      stay gRPC under Temporal and only commands without compensation travel on
      a command topic.

### Open for the RFC — design detail raised by the third review

A third review on 2026-12-21 found that the remaining gaps are implementation
design, not research: each one has a direction worth starting from, and the
RFC (or an ADR under it) settles it, with a test in its plan. They are recorded
here so the RFC does not rediscover them.

| # | Question | Starting direction |
|---|---|---|
| Q1 | Who may replay or skip a failed event, and what happens to a second request, a replay racing a skip, or a replay that keeps failing? | A request names the blocked event and a recovery generation on the key-state row; only the current failed event is eligible; a stale request is acknowledged and ignored; the key enters `draining` only after the failed event is applied or skipped |
| Q2 | How is a blocked key recovered when the failed record had no readable envelope, so its sequence is unknown? | Skip is refused for such a record; recovery is a re-publish of the event from the producer's outbox (the cursor knows the expected sequence), or an operator states the sequence explicitly |
| Q3 | How long may one poll take, and how does the consumer shut down? | Bound the whole batch, not each record, below franz-go's rebalance timeout (60 s by default); move work that may exceed it to the key-blocking path; shut down with `CloseAllowingRebalance` |
| Q4 | How does the framework tell a new partition from lost commits? | Record initialization per topic-partition, not per group; a partition with no commit and no record of initialization starts at the beginning, one with a record fails loudly |
| Q5 | What does recovery reconcile after a consumer-side outage, when events were published but not applied? | Reconcile from the consumer's own position (last applied sequence per key against the producer's cursor), not only from the producer's oldest unpublished row |
| Q6 | How long is per-key state kept for terminal aggregates, and what can a rebuild beyond Kafka retention restore? | Keep key-state and event rows for at least the outbox and topic retention after the terminal event; state plainly that a rebuild restores current notices, not historical event ids or trace context |
| Q7 | What happens when a key's parked events reach the cap? | Not dropping and not committing past them: the partition stops with a page, so the cap is an operational limit with a runbook, not a silent one |
| Q8 | How do G4 and G8 force the conditions they test? | Fault injection named per row: pause the relay process after produce and before Tx 2 for the lease expiry; hold the confirm transaction open with a lock for G8(b); assert producer order from the log itself, not from the consumer |
| Q9 | Which customer effects follow a later `order.confirmed` from `manual_review → confirmed` (operator resolve), a second cancellation episode, or a successful refund followed by `manual_review` instead of `failed` or `cancelled`? | The events carry the actor, the command and any refunded amount; notification sends the confirmation only for the workflow pivot and the refund notice whenever an event records a refund, and the delivery key keeps a repeat harmless |

### Revised after review — 2026-12-21

An independent read-only review of this file (a second model, given the files
and the repository rules, not this file's conclusions) found three blockers.
Each was checked against the code before this revision, and the owner approved
the change of trigger.

| Finding | Evidence checked | Change |
|---|---|---|
| The notification steps were said to have no idempotency key | `order-service/internal/saga/activities.go` sends `DeliveryKey`; `notification-service` migration `000002_delivery_key` adds a partial unique index; both in the pinned commits. `docs/api/notification.md` was stale | Problem statement and as-built corrected; `docs/api/notification.md` corrected; the consumer keeps the delivery keys |
| A receipt on `payment.captured` precedes the confirm pivot | `order-service/internal/saga/workflow.go`: capture, then `ConfirmOrder`, then the two notifications; refund on confirm failure. The capture payload has only `payment_id` and `amount_minor` | First problem moved to `order.confirmed` (answer 6 revised); gate row G8 |
| The removal gate could pass with a dead consumer | With the saga still sending, the delivery key yields one row regardless | Switch-off gate, negative control G7 |

Other findings changed the design rather than the facts: the relay's
[ordering invariant](#how-the-relay-keeps-key-order), a single-transaction
[failure transition](#an-ordered-event-topic-when-a-handler-fails) with three
decode cases, acknowledged hops on [command retry](#a-command-topic-when-a-handler-fails),
[retention and recovery](#retention-and-recovery),
[rollback by pausing the relay](#moving-the-notifications-out-of-the-saga), the
commit rule and rebalance handling under
[Consuming](#consuming-commits-poison-messages-retry-and-dead-letter-topics), an
[identity matrix](#declared-in-git-illustrative-shape), the `kotel` key
formatter under [Observability](#observability), a
[compose measurement plan](#memory-what-to-measure), and diagram labels that say
**reference** for research-stage boxes (the `homelab-drawio` skill now accepts
the word). Corrections of fact: ISR includes the leader, followers fetch from
the leader, partition keys give no order across topics, transactions need
`read_committed` readers, a schema registry does not validate record bytes,
`max_slot_wal_keep_size` is per slot, Signal-With-Start after a workflow closes
depends on the reuse policy, and RabbitMQ 4.3 does not count a requeued
`basic.nack` toward the delivery limit.

**Second review, same day.** A second read of the revised file confirmed the
three blockers resolved and found two new ones, both checked against the code:
the fulfillment saga sends a refund notification after a failed confirm
(`refundPayment` in `workflow.go`), which the first G8 forbade; and the order's
`version` starts at 1 at creation, so publishing only `order.confirmed` would
leave every key's first event without a predecessor. The owner chose, with an
order-service refactor allowed: [every status change is an
event](#every-order-status-change-is-an-event), and [the confirm pivot
settles](#the-confirm-pivot-settles-before-anything-is-published) by retrying
infrastructure errors instead of compensating on them. The same round added a
per-key lock and event states for replay, bounded draining, a claim token in
the relay, the franz-go reset and rebalance lifecycle, approximate retry-topic
delays, retention tied to unresolved failures, a tighter identity matrix, and
gate rows that can detect their failures (G1, G4, G5, G8, G9). The diagram
skill now has an explicit `status: reference`, checked as a marker.

**Third review, same day.** It found that the confirm table still allowed a
refund after a timeout (contrary to the owner's choice; the timeout row is
gone), and that with only the success notices on the bus a cancellation could
send its refund notice before a delayed confirmation (all three notices now use
the bus). It also added a publication cursor to the relay, corrected
certificate revocation, the admission-policy scope and several smaller facts,
and moved nine implementation questions to
[Open for the RFC](#open-for-the-rfc--design-detail-raised-by-the-third-review).

**Fourth review, same day.** Narrower, facts and consistency only. It found a
concurrency conflict still listed as a refusal that compensates (now in the
retry row), a refund that can precede `manual_review` rather than a terminal
event (now stated, and added to Q9), notification counts that did not
distinguish three notice kinds (now a per-scenario table), an overstated
franz-go rebalance guarantee (corrected against tag v1.22.4), and smaller
drift in the Kyverno, Strimzi, registry, retention and naming text and in the
diagrams.

**Fifth and sixth reviews, same day.** Verification only: they closed the
remaining wording (a refund notice before `manual_review` is attempted, not
delivered, and parking itself can fail; the franz-go rebalance timeout applies
once a rebalance begins; the inbox owner filter per operation; seven days as a
retention target) and passed the Mermaid and Context7 gate boxes. A seventh
check confirmed the last correction and passed the as-built box.

### Not verified

- [ ] A dead-letter facility for share groups. (The default delivery-count limit is 5, from the Kafka 4.3 group configs, read 2026-12-21.)
- [ ] CloudEvents' Kafka binding and field names (answer 13 depends on it).
- [ ] The single-image, multi-node KRaft layout for compose with the official Apache Kafka image.
- [ ] RabbitMQ on Kubernetes beyond "the operators, their custom resources and the default 2 Gi limit exist"; a Go client for it was not audited.

---

## FAQ

**Does Kafka replace the Temporal saga?**

No. The saga orchestrates steps that need an outcome and compensation; ADR-001
chose that over choreography and nothing here revisits it. The bus announces
facts after they commit. The only overlap is the three customer-notice steps
(confirmation, receipt and refund), which the owner decided to move onto the bus
(answer 5, revised) once the removal gate passes.

**Is RabbitMQ rejected?**

No. The owner's position (2026-12-17) is that the two can run side by side, that
memory allows only one for now, and that the first is Kafka. This file treats
RabbitMQ as a possible later complement and lists the workloads and the
observable triggers that would justify it.

**If both may run eventually, why not start with the lighter one?**

It was a legitimate ordering; the owner chose Kafka first (answer 1). The
argument for Kafka first is that the log is the capability the
platform has no substitute for, and the operations skill is the learning goal.
The argument for RabbitMQ first is that today's one concrete need is queue-shaped.
Neither broker's footprint here has been measured.

**Is "exactly-once" achievable here?**

Inside Kafka, yes. Across PostgreSQL, no — and it is not needed. The outbox makes
publishing at-least-once, the dedupe table makes consuming idempotent, and
together they are effectively-once for database side effects.

**Why not use Debezium, since it avoids writing a relay?**

It trades a small relay for a Kafka Connect cluster and a logical replication
slot on a database whose WAL volume PeerDB's slots already pin. It
is a legitimate option with the best ordering and latency; its failure mode
(slot invalidated → events lost unless re-snapshotted) is worse than a poller's,
and it makes the producing side Kafka-specific.

**ADR-066 rejected Debezium and Kafka. Does this contradict it?**

No. ADR-066 rejected them as the *analytics CDC transport* for one consumer, and
listed "more independent consumers require replay and schema governance that
justify a broker" as a revisit trigger. An application event bus is a different
job. If the RFC is accepted, ADR-066 should gain a cross-reference, not a
supersession.

**Will three brokers fit on Kind?**

Unknown. It has to be measured on the actual host with the rest of the platform
running. This file deliberately contains no memory estimate, only the list of
what to measure.

**Does replication on a single host teach anything?**

It teaches the mechanism — ISR shrink, leader election, `min.insync.replicas`
refusing writes — which is the learning goal. It does not provide durability
against a host failure, and the research should not be read as claiming it does.

**Are share groups the answer to "Kafka has no DLQ"?**

Partly. They are production-ready since Kafka 4.2 and give per-record
acknowledgement and delivery counting. They give up ordering, and this research
could not verify a dead-letter facility for them. Treat them as an option to
verify, not a settled answer — and note that whether they hold up is one of the
candidate triggers for adding RabbitMQ.

**Could Valkey do this?**

Not as configured: persistence is off and eviction is `allkeys-lru`. It is a
cache by design.

**What breaks first if the broker is down?**

Checkout keeps working, because producers publish through the outbox: orders
commit and rows accumulate. Customers do see it: their confirmation, receipt
and refund notices arrive late, in order, all at once when the broker returns. The outbox-age alert says how
late, and it matters more than any broker metric. A long outage also grows the
outbox table on the shared database, so the RFC sets the delivery age that
pages and the table size at which it threatens checkout itself.

---

## References

Official product documentation only.

- Apache Kafka documentation — design (replication, delivery semantics, share
  consumer, log compaction), operations (KRaft, tiered storage, basic operations,
  hardware and OS), upgrade notes, producer and consumer configuration reference:
  <https://kafka.apache.org/documentation/>
- Strimzi documentation — deploying and managing, configuring (node pools,
  listeners, storage, resources and JVM options, metrics), security (CAs,
  cert-manager, `KafkaUser`, network policies): <https://strimzi.io/documentation/>
  · supported versions: <https://strimzi.io/downloads/>
- Debezium documentation — PostgreSQL connector, Outbox Event Router:
  <https://debezium.io/documentation/reference/stable/>
- RabbitMQ documentation — quorum queues, streams, dead lettering, limits,
  priority, comparison with Kafka, Kubernetes operators: <https://www.rabbitmq.com/docs>
- KEDA documentation — Apache Kafka scaler: <https://keda.sh/docs/latest/scalers/apache-kafka/>
- Temporal documentation — message passing and Signal-With-Start, Workflow Id
  policies: <https://docs.temporal.io/>
- OpenTelemetry semantic conventions — messaging spans, Kafka:
  <https://opentelemetry.io/docs/specs/semconv/messaging/>
- franz-go: <https://github.com/twmb/franz-go> · confluent-kafka-go:
  <https://github.com/confluentinc/confluent-kafka-go> · Sarama:
  <https://github.com/IBM/sarama> · kafka-go: <https://github.com/segmentio/kafka-go>
- Apicurio Registry: <https://www.apicur.io/registry/> · Confluent Platform
  licensing: <https://docs.confluent.io/platform/current/installation/license.html>
- Redpanda licences: <https://github.com/redpanda-data/redpanda/tree/dev/licenses>

---

## Context7 audit log

Scope: the version and behaviour claims about upstream products that the design
depends on. API names given only as candidates (for example franz-go calls not
listed below) are not verified.
Verification dates: **2026-12-17**, with rows added on 2026-12-21 (dated in the row). Tool: Context7; where Context7 did not return
the fact, the official product page was fetched and is marked **web**. "Confirmed"
means the source said what this file says; "corrected" means a draft assumption
was changed; "not verified" items are either listed in [Open questions](#open-questions) or named in the text as candidates
and are not stated as fact above.

| Claim / section | Source checked | Result |
|-----------------|----------------|--------|
| Kafka 4.0 is KRaft-only, ZooKeeper removed | `/apache/kafka/4.3.1` — upgrade notes | confirmed |
| Combined broker+controller mode is not recommended for critical deployments | `/apache/kafka/4.3.1` — KRaft operations | confirmed |
| 3 controllers tolerate 1 failure; majority required | `/apache/kafka/4.3.1` — KRaft operations | confirmed |
| Durability does not require fsync; default flush settings disable application fsync | `/apache/kafka/4.3.1` — hardware and OS | confirmed |
| `acks=all` waits for the current ISR; `min.insync.replicas` semantics | `/apache/kafka/4.3.1` — design | confirmed |
| Broker `min.insync.replicas` default `1`, recommended `2` | `/apache/kafka/4.3.1` — Streams resiliency table | confirmed |
| Producer defaults `acks=all`, `enable.idempotence=true`, `linger.ms=5` | Kafka 4.3 producer configs (**web**) | confirmed. Corrected a draft assumption taken from an older table that showed `acks=1` — that row is labelled "for version <= 2.8" |
| Consumer defaults `enable.auto.commit=true`, `group.protocol=classic`, `isolation.level=read_uncommitted` | Kafka 4.3 consumer configs (**web**) | confirmed |
| KIP-848 rebalance protocol GA in 4.0 (broker side) | `/apache/kafka/4.3.1` — upgrade notes | confirmed |
| Share groups: preview in 4.1, production-ready in 4.2; ack modes; 30 s default lock; `share.delivery.count.limit` added in 4.3 | `/apache/kafka/4.3.1` — upgrade notes, design | confirmed. Status resolved: production-ready since 4.2 |
| Share groups: dead-letter facility | `/apache/kafka/4.3.1` | **not verified** — no result; open question |
| Transactions are producer-side; external systems need offsets stored with output | `/apache/kafka/4.3.1` — design | confirmed |
| Adding partitions changes key mapping; data not redistributed | `/apache/kafka/4.3.1` — basic operations | confirmed |
| Log compaction guarantees; `delete.retention.ms` default 24 h | `/apache/kafka/4.3.1` — design | confirmed |
| Tiered storage needs a `RemoteStorageManager` implementation | `/apache/kafka/4.3.1` — tiered storage; `/strimzi/strimzi-kafka-operator/1.3.1` | confirmed |
| Strimzi removed ZooKeeper support from 0.46; `KafkaNodePool` dual-role example; API `kafka.strimzi.io/v1` | `/strimzi/strimzi-kafka-operator/1.3.1` | confirmed |
| Strimzi 1.3.1 → Kafka 4.2.0 – 4.3.2; 1.4.0 → Kafka 4.3.0 – 4.4.0; Kubernetes 1.32 – 1.37 | strimzi.io supported-versions table (**web**) | confirmed. Context7's newest indexed Strimzi is 1.3.1; 1.4.0 seen only in the table |
| **Sizing:** Strimzi default Kafka heap = 50 % of the container memory limit, max 5 GB; 128M minimum heap and no maximum when no limit is set; total JVM memory can exceed the heap | `/strimzi/strimzi-kafka-operator/1.3.1` — common configuration (JVM options) | confirmed. Strimzi publishes **no minimum** broker or operator memory; the 64 Gi node-pool figure and the 64/128 Mi exporter and 500–512 Mi Topic Operator figures are documentation examples only |
| **Sizing:** Kafka minimum memory for a broker or controller | `/apache/kafka/4.3.1` | **not found** — no official minimum located; must be measured |
| **Sizing:** RabbitMQ Cluster Operator default limits 2 Gi memory / 2000m CPU per node | `/rabbitmq/rabbitmq-website` — using the operator | confirmed |
| **Sizing:** quorum-queue WAL memory up to 512 MiB by default; allocate at least 3× the WAL size limit | rabbitmq.com quorum-queues page (**web**) | confirmed |
| `KafkaUser` auth types `tls`, `tls-external`, `scram-sha-512`; Secret contents | `/strimzi/strimzi-kafka-operator/1.3.1` | confirmed |
| Listener certificate via `brokerCertChainAndKey`; rolling update on change | `/strimzi/strimzi-kafka-operator/1.3.1` | confirmed |
| cert-manager as issuer for cluster and clients CA (`type: cert-manager`) | `/strimzi/strimzi-kafka-operator/1.3.1` | confirmed that it is documented; **maturity not verified** — open question |
| Strimzi generates network-policy rules for the listener ports, open to all namespaces unless `networkPolicyPeers` is set per listener; `STRIMZI_NETWORK_POLICY_GENERATION` | `/strimzi/strimzi-kafka-operator/1.3.1` | confirmed; how many NetworkPolicy objects it creates (one per cluster with a rule per listener, in the current source) is **not verified** for 1.3.1 |
| `strimziMetricsReporter` (brokers and controllers only) vs `jmxPrometheusExporter`; `kafkaExporter` | `/strimzi/strimzi-kafka-operator/1.3.1` | confirmed |
| franz-go: pure Go, idempotent by default, transactions, KIP-848, share groups, `kotel` | `/twmb/franz-go` (master; newest tagged in Context7 v1.22.4) | confirmed |
| confluent-kafka-go requires cgo; `-tags musl` on Alpine; KIP-848 | `/confluentinc/confluent-kafka-go` (master) | confirmed. Share-group support **not verified** |
| Sarama: idempotent and transactional producer; version constants to 4.3.1 | `/ibm/sarama` (main; v1.60.2 indexed) | confirmed. KIP-848 / share groups **not verified** |
| kafka-go: tested with Kafka 0.10.1.0 – 2.7.1; `ReadMessage` auto-commits | `/segmentio/kafka-go` (v0.4.51) | confirmed. Absence of idempotence/transactions is "no result", **not verified** as absent |
| KEDA `kafka` scaler: `lagThreshold` default 10; replicas capped at partition count unless `allowIdleConsumers` | `/websites/keda_sh` — docs 2.22; the KEDA 2.21 page (the pinned chart `2.21.1`) checked by the second review, 2026-12-21 (**web**) | confirmed for both versions |
| Debezium outbox router default columns, topic `outbox.event.<aggregatetype>`, id as header, aggregateid as key | `/debezium/debezium/v3.7.1.final` | confirmed |
| Debezium PostgreSQL: slot retains WAL during outages; unique slot and publication per connector | `/debezium/debezium/v3.7.1.final` | confirmed |
| RabbitMQ quorum queue delivery limit defaults to 20 from 4.0 | `/websites/rabbitmq` (4.3 docs) | confirmed |
| RabbitMQ 4.3: delivery limit counts `delivery-count`; `basic.reject` increments it, a requeued `basic.nack` does not | `/websites/rabbitmq/4.3` — quorum queues, poison message handling (2026-12-21) | **corrected**: the comparison diagram and table had a counted `nack` |
| franz-go: default reset is a one-minute rewind; below the log start it resumes at the log start; `NoResetOffset()` makes any `OffsetOutOfRange` fatal for the partition | `/twmb/franz-go` — `pkg/kgo/config.go` (`ConsumeResetOffset`) as indexed by Context7, and `pkg/kgo/config.go` at tag **v1.22.4** (commit `6cce274`, the latest release on the Go module proxy), line 715 `RewindOffset(time.Minute)`, 2026-12-21 (**web**); the RFC re-checks against the version it pins | confirmed; **corrected** the earlier `auto.offset.reset` wording |
| franz-go: `BlockRebalanceOnPoll` holds this member's `OnPartitions{Assigned,Revoked,Lost}` callbacks until `AllowRebalance`, and a member that is still blocked when an active rebalance reaches its rebalance timeout is removed from the group; use `PollRecords` to bound work; commit in `OnPartitionsRevoked`; `Close` hangs while the block is held, `CloseAllowingRebalance` does not | `/twmb/franz-go` — `config.go`, `docs/producing-and-consuming.md`, `examples/group_committing`, 2026-12-21; re-read at tag v1.22.4 (`pkg/kgo/config.go` `BlockRebalanceOnPoll`, `pkg/kgo/client.go` `CloseAllowingRebalance`, **web**) | **corrected**: the consumer loop had said no rebalance can start while records are processed |
| franz-go `PauseFetchPartitions` pauses fetching for given partitions until resumed | pkg.go.dev `kgo` (**web**, checked by the third review, 2026-12-21) | confirmed that the call exists and pauses; the scheduling built on it is a design, not a verified fact |
| PostgreSQL `max_slot_wal_keep_size` is per slot at checkpoint; `wal_status` reserved / extended / unreserved / lost | `/websites/postgresql` — runtime-config-replication, `pg_replication_slots`, 2026-12-21 | confirmed; **corrected** "invalidated at checkpoint" |
| Flux `healthChecks` accepts kstatus-compatible custom resources; `healthCheckExprs` adds CEL; `wait: true` ignores `healthChecks` | `/websites/fluxcd_io_flux` — Kustomization API, 2026-12-21 | confirmed |
| Kafka deletes a segment when either `retention.ms` or `retention.bytes` is passed | Kafka 4.3 topic configs (**web**, via the second review) | confirmed by the reviewer's check; not re-read here |
| Share group `share.delivery.count.limit` default 5 | Kafka 4.3 group configs (**web**, 2026-12-21) | confirmed; Context7 returned only the 4.3 upgrade note |
| `kotel` records the record key through `KeyFormatter`, default the key as a string | `/twmb/franz-go` returned no detail; pkg.go.dev `plugin/kotel` (**web**, 2026-12-21) | confirmed from the package docs |
| Quorum queue dead-lettering: `at-most-once` default, `at-least-once` opt-in with `reject-publish` | `/websites/rabbitmq` | confirmed |
| Quorum queue delayed retry available from 4.3, with the delay formula; priorities 0–31 from 4.3 | `/websites/rabbitmq` | confirmed. Corrected a draft assumption that RabbitMQ needs a plugin or TTL trick for delayed retry |
| Quorum queue confirms after quorum replication; default 3 members | rabbitmq.com quorum-queues page (**web**) | confirmed. The page does not use the word "fsync"; the "written and flushed to disk" wording comes from RabbitMQ's Kafka comparison page (**web**) and is attributed as such |
| RabbitMQ streams: retention by size/age, replay from offset, super streams | `/websites/rabbitmq` | confirmed |
| RabbitMQ Cluster Operator and Messaging Topology Operator custom resources | `/rabbitmq/rabbitmq-website` | confirmed at the level stated |
| Temporal Signal-With-Start semantics; Workflow Id conflict and reuse policies | `/websites/temporal_io`; SDK `/temporalio/sdk-go/v1.50.0` (the version in two service `go.mod` files) | confirmed |
| OTel messaging conventions at `Development` stability; span links as default correlation | `/open-telemetry/semantic-conventions/v1.43.0` | confirmed |
| Apicurio Registry: Apache-2.0, PostgreSQL/Kafka storage, Confluent API compatibility | apicur.io (**web**) | confirmed |
| Confluent Schema Registry under the Confluent Community License | docs.confluent.io licence page (**web**, first 100k characters) | confirmed; the licence's restrictions were not read |
| Redpanda core under BSL | Redpanda repository licence README (**web**) | confirmed |
| Karapace, NATS JetStream, CloudEvents bindings, a RabbitMQ Go client | — | **not audited**; named only as options |

Platform as-built claims were checked against the worktree on 2026-12-17 and cite
their file in [vs platform as-built](#vs-platform-as-built). Service-source claims
were read from the sibling `payment-service` checkout and `*-service/go.mod`
files, read-only; the order-service saga and notification-service delivery-key
claims were read from the sibling checkouts on 2026-12-21.

---

## Research review gate

- [x] Answers a **real-world problem** you'd recognize at work (on-call, design review,
      incident, scale, compliance) — not generic vendor marketing
- [x] **Problem statement** names situation, who feels it, and cost of doing nothing
- [x] At least **two alternatives** documented with tradeoffs
- [x] **Platform as-built** section filled from manifests/docs (not boilerplate) — reopened 2026-12-21 by review; corrected; passed the seventh independent check the same day
- [x] Primary use-case direction stated (may remain "undecided")
- [x] **Context7 audit** complete; scope, source versions and verification date recorded with the evidence — reopened 2026-12-21 by review; corrected; passed the sixth independent check the same day
- [x] At least **one Mermaid** diagram; labels match deployed vs **planned** reality — reopened 2026-12-21 by review; relabelled **reference**; passed the fifth independent check the same day
- [x] No Kubernetes manifest changes smuggled into this research file
- [ ] Owner sign-off: **ready for RFC**

---

_Last verified: 2026-12-21 (Context7, official docs and a code cross-check of the review's findings); first audit 2026-12-17._
