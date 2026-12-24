# Applications (+ Temporal / KEDA)

Service RED/correctness incidents and the workflow layer that drives
fulfillment. Application *code* lives in service repos; here you diagnose the
deployed behavior and route the fix.

## Authoritative docs

- Per-alert + cross-signal workflows:
  [microservices runbooks](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/microservices/).
- Service contracts and call graph: [api/api.md](https://knowledge-base.duyne.workers.dev/guides/api/api/),
  [api/README.md § Service contracts](https://knowledge-base.duyne.workers.dev/guides/api/#service-contracts).
- Shutdown contract: [api/graceful-shutdown.md](https://knowledge-base.duyne.workers.dev/guides/api/graceful-shutdown/).

## Diagnose (cross-signal)

Use the correlation pivots in [evidence-correlation](../evidence-correlation.md):

- **5xx** → error-rate panel → `trace_id` from VictoriaLogs → errored span → DB
  vs downstream vs app code.
- **Slow** → P95/P99 → slowest span → DB query / GC / saturation → Pyroscope.
- **No traffic** → heartbeat, then `kubectl get endpoints -n <ns> <app>`,
  selector vs pod labels, then upstream health.

The decision trees already exist in the
[investigation workflows](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/microservices/#investigation-workflows) —
link them, don't restate them.

## Temporal / KEDA

- Temporal server/worker/scaler alerts:
  [temporal runbooks](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/temporal/).
- Autoscaler own-health: [keda runbooks](https://knowledge-base.duyne.workers.dev/guides/observability/runbooks/keda/).
- Who owns replicas (KEDA + Worker Controller), the backlog signal, and the
  drill traps: [platform/worker-autoscaling.md](https://knowledge-base.duyne.workers.dev/guides/platform/worker-autoscaling/).
- Workflows as built, saga vs 2PC, task queues:
  [api/temporal.md](https://knowledge-base.duyne.workers.dev/guides/api/temporal/),
  [api/workflows.md](https://knowledge-base.duyne.workers.dev/guides/api/workflows/).

A stuck order is usually a saga/worker/scaler question, not an HTTP one: check
worker versions, task-slot/backlog, and the scaler before the service's RED
panel.

## Boundary

Handler/business-logic fixes are service-repo changes, not homelab mitigations.
From homelab you can scale, roll, or route; code and unit tests belong to the
owning `*-service` repo. `docs/api/` is the contract truth.

## Known traps

Verified against the repo on 2026-10-29. Each line points at the doc that
owns the detail.

- A fresh Kind cluster has no demo data: checkout confirm fails closed with 503 until `make seed`; restock with `make e2e-restock` — [setup § Seed data](https://knowledge-base.duyne.workers.dev/guides/platform/setup/#seed-data--demo-accounts), [k6 § Operations](https://knowledge-base.duyne.workers.dev/guides/testing/k6/#operations).
