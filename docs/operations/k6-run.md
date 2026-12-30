# Run the k6 checks

Run the k6 suite against a gate, read its verdict, and use it for load, profile
comparison and Temporal backlog drills. This page is for someone who has a
running stack and wants the evidence for a pull request or a release. It leaves
out what each row claims and why the suite is built this way: see
[k6 assertion layer](https://knowledge-base.duyne.workers.dev/docs/ci-cd/k6/).

## Before you start

- `k6` is on PATH (v2.x).
- A stack is running: the Kind cluster or the compose stack. Nothing else is
  needed.
- Pick the gate. Every `make e2e*` command below takes `GATE=kind` or
  `GATE=compose`. There is no default: without `GATE`, make stops with an error.

## Steps

### Seed the Kind cluster

On a fresh Kind cluster, seed first. The gate needs the demo catalog and stock.

```bash
make seed                   # Kind only: the gate needs the demo catalog and stock
```

Without the seed, checkout confirm fails closed with `503` on an empty catalog
and the saga rows fail. Skip this step on compose, which seeds itself through
its `<svc>-seed` services.

### Run the gate

```bash
make e2e GATE=kind          # saga, smoke, staff, operator, in that order
```

Each script prints a PASS/FAIL table. In `smoke.js`, a unit that has no row id
for the chosen gate is reported as skipped. If any assertion fails, k6 exits
non-zero and the table names the checks that failed. Make stops at the first
script that fails.

The saga runs first because the trace coverage row in `smoke.js` needs the spans
it creates. The rest of the suite has its own targets:

| Target | Rows |
|---|---|
| `make e2e-session` | `A4`, `A5`. Separate because `A4` ends the realm session on purpose |
| `make e2e-analytics-api` | `A25` on compose, K4.13 on Kind |
| `make e2e-observability` | `C17` to `C20`. Compose only, and it ignores `GATE` |

The evidence lands in the suite's output folder (see
[Where it lives](#where-it-lives)), which is git-ignored: markdown ready to
paste into a pull request. `smoke.js` also writes the raw summary JSON.

### Run the rate limit rows

```bash
make e2e-ratelimit GATE=kind
```

Rows RL.1 and RL.2 appear in the table. Under the ceiling nothing is limited.
Over it, `429` carries the draft-03 headers a client needs to back off.

### Run a load test

```bash
make e2e-load GATE=kind ORDERS_PER_SEC=2
```

The table shows the rate, the confirmed and rejected orders, and the peak
Temporal backlog. The one assertion, LD.1, is that the backlog series is
readable. Rejected orders do not fail the run, so read the numbers.

A single SKU carries finite seeded stock. Sustained load meets
`insufficient stock to reserve` and the saga fails. That is correct: it refuses
to oversell. Past that point the run measures the inventory, not the platform.
`saga.js` arms stock through the staff receipt endpoint for exactly this
reason. To put the stock back, see [Restore demo stock](#restore-demo-stock).

### Keep a report or the run metrics

Both are optional. Add them to a `make e2e*` command.

| To get | Add |
|---|---|
| An HTML report | `K6_WEB_DASHBOARD=true K6_WEB_DASHBOARD_EXPORT=report.html` |
| Run metrics alongside the platform's own | `K6_OUT=experimental-prometheus-rw`, with `K6_PROMETHEUS_RW_SERVER_URL` pointed at VictoriaMetrics. k6 v2.4.0 warns that this output is deprecated and planned for removal in k6 v3 |

### Compare the profiles of two runs

Every request a `make e2e*` target sends carries the baggage member
`k6.test_run_id=$K6_TEST_RUN_ID`. The Makefile sets one value per `make`
invocation (`e2e-<UTC timestamp>`). Set it yourself to name a run:

```bash
make e2e-load GATE=compose K6_TEST_RUN_ID=before-fix
# ...change, rebuild...
make e2e-load GATE=compose K6_TEST_RUN_ID=after-fix
```

Services with `PROFILING_K6_RUN_LABEL=true` (local-stack and Kind) copy the
value into the `k6_test_run_id` profile label. Pyroscope's diff view can then
put `k6_test_run_id="before-fix"` against `"after-fix"` without the background
traffic of the window.

- The value must match `^[A-Za-z0-9_-]{1,64}$`. Anything else stops the script
  at init.
- A bare `k6 run` sends no baggage.
- The rules for the key are in
  [tracing § Baggage](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/tracing/#baggage). The
  rules for the label are in
  [profiling § Profile label policy](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/profiling/#profile-label-policy).

### Build a Temporal backlog

`load.js` is the script that drives `approximate_backlog_count` above zero. That is the signal the
[ADR-055](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-055-keda-worker-autoscaling/) KEDA scaler reads
(installed 2026-09-05). Run the load test from
[Run a load test](#run-a-load-test).

When the peak of a run passes the scaler's `targetQueueSize` of 5, the
versioned worker Deployment should grow toward `maxReplicaCount: 3` and return
to 1 after the 120 s cooldown. That observation is the Kind audit row for
ADR-055.

### Hold a versioned worker at zero

Use this for a backlog drill. `kubectl scale` cannot drain a versioned worker.
Since ADR-055 two controllers own the count: KEDA's HPA (from the
`ScaledObject` per version) and the Worker Controller (which floors the target
version at 1).

1. Pause KEDA first.

   ```bash
   kubectl -n order annotate scaledobject --all autoscaling.keda.sh/paused="true"
   ```

2. Use the controller's managed mode to set the count to zero.

   ```bash
   kubectl -n order patch wd order-fulfillment --type=merge \
     --field-manager=flux-client-side-apply -p '{"spec":{"replicas":0}}'
   ```

   Without that field manager, Flux removes the field at the next reconcile of
   `apps-local` and the drill ends early.

This holds the worker at zero for the drill. Revert both afterwards: see
[Restore the worker after a drill](#restore-the-worker-after-a-drill).

## Where it lives

| Object | File |
|---|---|
| The k6 suite | [`scripts/k6/`](../../scripts/k6/) |
| Output folder for the evidence | `scripts/k6/out/` |
| The `make e2e*` targets | [`Makefile`](../../Makefile) |
| Gate preset, which holds the rate limit ceiling the suite expects | [`scripts/k6/lib/config.js`](../../scripts/k6/lib/config.js) |
| Edge policy that sets the rate limit | [`kubernetes/infra/configs/envoy-gateway/policies/btp-api.yaml`](../../kubernetes/infra/configs/envoy-gateway/policies/btp-api.yaml) |
| Checkout funnel module | [`scripts/k6/lib/funnel.js`](../../scripts/k6/lib/funnel.js) |
| Dashboard reference check | [`scripts/k6/lib/dashboards.js`](../../scripts/k6/lib/dashboards.js) |
| Compose gate runbook | [`local-stack/docs/e2e-audit.md`](../../local-stack/docs/e2e-audit.md) |

## Verify

A run passes when all of these hold:

- k6 exits zero. A failed assertion breaches the threshold of its row, and k6
  exits non-zero.
- Every row in the PASS/FAIL table reads PASS. Check RL.2 by eye: when the
  limiter never engages, the table prints FAIL but k6 exits zero.
- No row reads `DID NOT RUN`, except SG.4 on compose. That outcome means the row
  never executed, and k6 can still exit zero.
- The only skipped rows are the ones the chosen gate does not have, such as the
  TLS rows on compose.
- The output folder holds the markdown table of each script.

## Roll back

### Restore the worker after a drill

1. Remove the replica count from the worker.

   ```bash
   kubectl -n order patch wd order-fulfillment --type=json -p '[{"op":"remove","path":"/spec/replicas"}]'
   ```

2. Resume KEDA.

   ```bash
   kubectl -n order annotate scaledobject --all autoscaling.keda.sh/paused-
   ```

Leaving `spec.replicas` set is the two-writer bug that `make validate` refuses.

### Restore demo stock

```bash
make e2e-restock GATE=kind
```

`restock.js` tops demo stock back up to the seed baseline. The seed cannot do
this, because its inserts are `ON CONFLICT DO NOTHING`.

## Troubleshooting

| Symptom | Meaning |
|---|---|
| `DID NOT RUN` | The row never executed. The usual cause is an earlier throw in the same scenario. |
| `no login form for realm …` | Keycloak answered 200 with a page that has no login form. Check that the realm and the client exist. An SSO session is not the cause: the suite reads the code from that redirect. |
| `503` on checkout confirm on Kind, and the saga rows fail | The catalog is empty. Run `make seed`. |
| `503` on `/protected/` | The service's staff JWKS is unreachable. It is not an identity outage. See [service communication](https://knowledge-base.duyne.workers.dev/docs/services/communication/). |
| `429` below the ceiling | The configured number moved in the edge policy, and the suite's gate preset is stale. |
| A20 fails on `the total's cents are …` | A stale checkout session was adopted. The funnel module handles this, so suspect a script that builds sessions by hand. |
| `insufficient stock to reserve` | Sustained load used up the seeded stock of a single SKU. Run `make e2e-restock GATE=kind`. |
| K5.8 `… -> attributed to the gate` | `CheckoutAvailabilityUnknownSKU` is firing, and every `unknown_sku` event in its 15m window matches an `Untracked Widget <epoch>` trap that A21 created in the last 20m. It is not counted. `NOT the gate` means a real untracked SKU, and the row fails. |
| `unknown uid <name>` on a dashboard | Older boards reference a datasource by display name, which is legal, and the dashboard reference check counts names as live. A genuinely unknown value is a real dangling reference. |
| The script stops at init after you set `K6_TEST_RUN_ID` | The value does not match `^[A-Za-z0-9_-]{1,64}$`. |

## Related

- [k6 assertion layer](https://knowledge-base.duyne.workers.dev/docs/ci-cd/k6/): what each script asserts, how rows become a verdict, and the known gaps.
- [Kind E2E audit](kind-e2e-audit.md): the Kind gate runbook these checks serve.
- [ADR-055](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-055-keda-worker-autoscaling/): the KEDA scaler the backlog drill exercises.
- [ADR-056](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-056-k6-e2e-assertion-layer/): the decision to assert with k6.
- [Tracing](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/tracing/#baggage) and [profiling](https://knowledge-base.duyne.workers.dev/docs/observability/instrumentation/profiling/#profile-label-policy): the baggage key and the profile label behind run comparison.
