---
type: template
---

# RFC-NNNN: Title

<!-- The title must be short and descriptive. Copy this file ONLY after research.md
     review gate passes and the owner approves "ready for RFC".
     Template v3 (2026-08-24): added § Decision outcome between
     § Other solutions considered and § Architecture & Diagrams.
     Template v2 (2026-08-18): added § Other solutions considered between
     § Alternatives and § Architecture & Diagrams. RFCs authored from
     RFC-0000/README.md before those dates use the earlier template — no
     backfill unless the owner asks. -->

| Status | Scope | Research | Created | Last updated |
|--------|-------|----------|---------|--------------|
| provisional | platform-wide | [./research.md](./research.md) — gate passed YYYY-MM-DD | YYYY-MM-DD | YYYY-MM-DD |

<!--
Status: one of provisional, Accepted, implemented, deferred, rejected, withdrawn, replaced.
        (Use researching in the index only while research.md exists without this README.)
        Legacy index rows may still say implementable — equivalent to Accepted.
Scope:  one of infra | service:<name> | platform-wide.
Research: link to ./research.md in this folder — required before provisional.
Created / Last updated: YYYY-MM-DD.
-->

> **Don't forget: every decision is a tradeoff.** Make the costs explicit, not just
> the upside — capture the alternatives you rejected and *why* (**Alternatives**),
> and the downsides of the choice (**Design Details → drawbacks**, **Rollout &
> rollback**). An RFC with no stated tradeoff is usually under-analyzed.

## Prerequisites

<!-- Do not publish this RFC until every item below is true. -->

- [](./research.md) merged; [research review gate](./research.md#research-review-gate) ticked
- Context7 audit complete (see the research evidence and its dated sources)
- Owner approved **ready for RFC**
- **Do not** repeat the mechanism deep-dive here — summarize and link `./research.md`
- When Status → **`Accepted`**: list expected ADR folder(s) under [`docs/proposals/adr/`](../../adr/) and expected [`docs/api/`](../../../api/README.md) files to touch (or N/A — infra-only)

## Summary

<!-- One paragraph — decision and delta only. Background lives in ./research.md -->

## Motivation

<!-- Why this matters now. Pull facts from research; do not re-teach concepts. -->

### Goals

<!-- Specific goals. How will we know this succeeded? -->

### Non-Goals

<!-- What is explicitly out of scope. -->

## Proposal

<!--
The specifics of what you're proposing — enough detail for reviewers to understand it,
without yet diving into full API/implementation specifics (those go in Design Details).
-->

### User Stories

<!-- Optional if discussions/issues are linked above. -->

### Alternatives

<!--
Decision alternatives — may be a shorter subset of research.md § Alternatives.
Link research for the full plain-language analysis.
-->

## Other solutions considered

<!--
What other options exist? Why are they not a suitable or the best choice?
One row per option — name it, sketch the shape, and state the concrete reason
we rejected it (cost, ops burden, blast radius, missing capability, licence,
lock-in, doesn't fit deployed reality). Complements § Alternatives above:
Alternatives = decision-level tradeoffs on the chosen path; this section =
every other option we looked at and ruled out.
-->

| Option | Shape | Why not chosen |
|--------|-------|----------------|
| `<option-A>` | <!-- one-line sketch --> | <!-- concrete rejection reason --> |
| `<option-B>` | <!-- --> | <!-- --> |

## Decision outcome

<!--
State the choice once, in one place, and name the option exactly as
§ Alternatives and § Other solutions considered name it — so the three sections
read together.

Fill this at architecture review (Process step 6), not at first publish: a
`provisional` RFC may legitimately still say `undecided`.

Rationale argues against § Goals and the research criteria — not "it is newer"
or "it is more modern". Name the runner-up and the factor that decided between
them.

Do NOT restate per-option pros/cons here: research.md § Alternatives owns those
("decision stays open"), and the cost side of the chosen path belongs in
§ Design Details → drawbacks.
-->

**Chosen option:** `<option-A>` <!-- or: undecided — architecture review pending -->

**Rationale:** <!-- how it satisfies § Goals better than the runner-up, and the deciding factor -->

**Decided:** <!-- optional — YYYY-MM-DD + who, when the choice was made outside this RFC's PR -->

## Architecture & Diagrams

<!--
REQUIRED. At least one Mermaid diagram (target state, rollout, or trust boundaries).
May reuse or link mechanism diagrams from ./research.md — duplication OK if labelled.
This repo is Mermaid-only — never ASCII art.
-->

```mermaid
flowchart LR
    A["Target component A"] --> B["Target component B"]
```

## Design Details

<!--
Enough detail that the specifics are understandable (may include API specs / snippets).
Address at least:
- How is this enabled / disabled?
- Does enabling it change any default behavior?
- Can it be disabled again once enabled?
- How does an operator determine the feature is in use?
- Drawbacks of enabling it?
-->

## Security considerations

<!--
Optional for service-scoped RFCs. Kyverno/PSS impact, secrets handling, NetworkPolicy /
trust boundaries, tenancy/impersonation. State "none" if genuinely not applicable.
-->

## Observability & SLO impact

<!--
Optional for service-scoped RFCs. New metrics/alerts/dashboards, effect on existing SLOs
and error budgets, what to watch during rollout.
-->

## Rollout & rollback

<!--
Optional for service-scoped RFCs. Phased plan, feature gating, fallback path, blast radius,
and how to roll back safely.
-->

## Testing / verification

<!-- How the change is validated end-to-end (tests, drills, manual checks). -->

## Resulting decisions

<!--
During architecture review, split independent decisions into separate ADRs.
Create each ADR at Proposed (copy ADR-0000-template); link here.
On approval: RFC → Accepted; each ADR → Accepted; Adoption → Not started.
See adr/README.md § RFC Resulting decisions.
-->

| Decision | ADR | Status |
|----------|-----|--------|
| {one-line decision} | `../../adr/ADR-NNN-slug/` | Proposed |

## Implementation History

<!--
Major milestones: first release with an initial version; GA; retirement/supersession.
When Status → implemented, confirm:
- [ ] Linked ADR(s) Adoption → Complete (or Partial with note)
- [ ] docs/api/ synced (or N/A — infra-only) — routes/RPCs/ownership/rollup + Design records links
- [ ] Runbooks updated when ops-relevant (topic-dependent path)
- [ ] Resulting decisions table reflects final ADR status
-->

## Related

- [./research.md](./research.md) — plain-language research and Context7 audit trail
- <!-- Optional: docs/<area>/<topic>/README.md if spun off -->
- <!-- docs/api/{service}.md — as-built contract after implemented -->
- <!-- ADRs linked in Resulting decisions (Proposed at review, Accepted with RFC) -->
- <!-- Linked PRs -->
