---
type: template
severity: "warning / critical — and for a shared file, which threshold makes it which"
category: "the alert's `category` label (availability / latency / saturation / errors / data / platform)"
source: repo path of the rule manifest that defines the alert
metrics: the metric families the expr reads
status: "active / inactive on Kind / gated (`flag`) / not deployed — same vocabulary as the folder index"
validation: "`static-valid` / `live-signal` / `predicate-exercised` / `alert-observed`, with date/evidence link"
dashboard: "the Grafana board (folder → title) where verification starts"
local_stack: "only when the compose twin differs: job name, port, or \"not present locally\""
---

# AlertName

<!--
The ONE canonical runbook template (there is deliberately no per-folder copy —
the two that existed drifted apart within a month). Rules of use:

  * File name and H1 are the exact `alertname` label, verbatim casing, so the
    file is greppable straight from a page. One file per alert; a High/Critical
    pair MAY share a file when the procedure is identical (the envoy-gateway
    precedent) — name the file after the common stem and say so in line 1.
  * Every alert that has a runbook carries a `runbook_url` annotation pointing
    at it (absolute GitHub URL, the house convention). An alert without a
    runbook is a recorded gap, not a default.
  * Validation levels are defined by `alerting/alert-lifecycle-and-runbooks.md`. A live zero-valued series proves signal compatibility, not firing semantics.
  * DOMAIN SPECIFICS — extra frontmatter keys, the preferred diagnosis dialect,
    domain dashboards — live in the folder README's "Domain specifics" section,
    never in a forked template.
  * Sections marked (required) must exist in every runbook. Optional sections
    are dropped, not left as placeholders.
-->

<!-- Optional domain rows (folder README defines which apply): Clusters,
     Custom queries, Applies to (version range). Drop rows that add nothing —
     an empty cell is noise, a missing row is a decision. -->

## Meaning

(required) What fires and when: threshold, `for` duration, and what the metric
actually measures — including the honest qualifier when firing is not always an
incident.

## Impact

(required) The business or operational consequence if this is ignored — what
the shopper/operator experiences, not a restatement of the expr. Say when the
impact is conditional ("only during a deploy", "only if X co-fires").

## Safety

(optional, required when any command changes state) Context, prerequisites, blast radius, timeout, stop condition, and cleanup/rollback. Classify commands as read-only, reversible local Kind, or destructive incident-only.

## Diagnosis

(required) Evidence-gathering, cheapest first. Use the sub-headings that apply:

### PromQL

```promql
# The alert expr
<the rule's expr, comparison included: scripts/docs-alertcheck.py compares it>

# Drill-down: one query per question that localizes the cause
```

### Grafana

- **Folder → Dashboard** — the one question this board answers here.

### kubectl / logs

```bash
# Identifiers from the alert labels first, failing fast when unset:
NS="${NS:?set NS to the alert's namespace label}"
# then the commands.
```

### VictoriaLogs / traces

LogsQL or a trace pivot, when the metric alone cannot name the culprit.

## Mitigation

(required) Safe immediate actions, cheapest and most reversible first, numbered.
Name the parameters that must NOT be touched casually. Link procedural runbooks
instead of inlining multi-step surgery.

## Recovery validation

(optional, strongly recommended) Prove both layers: the alert expression stays false for two evaluation intervals, and the original user/platform symptom is gone. Include backlog, replica, or queue drain checks when a zero instantaneous value can hide unfinished recovery.

## Escalation

(required) The page-vs-ticket call: what makes this an incident, what stays a
ticket, and **what not to do** (the action that looks helpful and makes it
worse). If another alert co-firing changes the answer, say which.

## Related

(optional) Sibling alerts that share a cause, dependencies that fail together,
and the recent-changes check when config drift is a plausible cause:

```bash
git log --oneline -5 -- <path to the manifest this alert guards>
```
