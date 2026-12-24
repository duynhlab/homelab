# Entry modes

Four ways an operator arrives, and the authoritative document each starts at.
Pick the mode first; it decides which template and which owner applies.

## 1. Alert-led

You have a firing alert with an `alertname` label.

1. Open the runbook by the alert's exact name: `read_doc` with `<AlertName>`
   (the file is `docs/runbooks/<component>/<AlertName>.md`). No page by that
   name: `search_docs` with `shelf: runbooks`.
2. Follow the per-alert runbook in the order of
   [`_templates/runbook.md`](https://knowledge-base.duyne.workers.dev/docs/_templates/runbook/):
   Meaning → Impact → Safety → Diagnosis (cheapest first) → Mitigation
   (most reversible first) → Recovery validation → Escalation.
3. No file for a real alert = a recorded gap. Use the
   [alert catalog](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/alert-catalog/) for
   severity/impact and report the gap; do not invent steps.

SLO burn-rate pages are the exception: they have **no** per-alert tree. Route
through [slo-burn-rate-alerts.md](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/slo-burn-rate-alerts/)
to the owning service, not a RED runbook.

## 2. Symptom-led

A user-visible symptom with no alert (or the alert is not trustworthy yet).

1. Match the symptom to a domain in the SKILL.md routing table.
2. Open that domain file's symptom hub (e.g. the edge symptom table, the DB
   symptom map, the Vector troubleshooting section).
3. Verify the signal chain before concluding
   ([evidence-correlation.md](evidence-correlation.md)) — a "service down" with
   a dead exporter is a telemetry incident, not an app incident.

## 3. Task-led

A known operational task (rotate a password, unseal OpenBAO, add a service DB,
promote DR). These are **procedural** runbooks, not alert runbooks — they do not
use `_templates/runbook.md`.

- Databases: [runbooks/postgresql/procedures.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/procedures/).
- Secrets: [runbooks/secrets/README.md](https://knowledge-base.duyne.workers.dev/docs/runbooks/secrets/).

Confirm the current deployed state first — some documented features are planned,
not enabled locally.

## 4. Qualification

"Does it still work?" — pre-tag, post-fix, or regression proof. This is **not**
an incident path.

- [kind-e2e-audit](https://knowledge-base.duyne.workers.dev/docs/reliability/kind-e2e-audit/) — the cluster gate (K0–K6).
- [local-stack e2e-audit](../../../../local-stack/docs/e2e-audit.md) — the Compose twin.
- [k6 assertion layer](https://knowledge-base.duyne.workers.dev/docs/reliability/k6/) — `make e2e GATE=compose|kind`.
- [telemetry-kind-verification](https://knowledge-base.duyne.workers.dev/docs/runbooks/observability/telemetry-kind-verification/) — signal qualification.

Use qualification to **validate a recovery**, kept separate from the incident
triage itself.
