# ADR-090: Keep the Documentation Procedure in a Dedicated homelab-docs Skill

> **Decision summary:** We will keep the procedure for writing, editing and
> reviewing documentation in the `homelab-docs` project skill, with a
> dispatcher that routes to it (now the duynhlab plugin's `platform-mode`
> router and the AGENTS.md Reference table), because one skill
> carrying both the operating procedure and the writing procedure stopped
> fitting in an agent's working context. We accept a second project skill in
> exchange for a docs procedure an agent loads only when it writes a page.

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Decision date** | 2026-11-01 |
| **Owners** | `duynhne` |
| **Deciders** | `duynhne` |
| **Scope** | Where the homelab documentation procedure lives among the project skills |
| **Affected components** | `.agents/skills/homelab-docs/`, the dispatcher (`platform-engineer` until 2026-12-22, then the duynhlab plugin's `platform-mode` router and `AGENTS.md`), ADR-083 |
| **Related RFC** | [RFC-0033](../../rfc/RFC-0033/) |
| **Related research** | [research.md](../../rfc/RFC-0033/research.md) |
| **Supersedes** | [ADR-083](../ADR-083-documentation-steward/) in part: only the clause "Homelab will not create a second project documentation skill" |
| **Superseded by** | — |
| **Implementation tracking** | [#1477](https://github.com/duynhlab/homelab/issues/1477) — every obligation had shipped before acceptance, so the issue records evidence and closes with the acceptance PR |
| **Adoption** | Complete — the skill shipped in #1474 and points to `docs/_templates/` since 2026-11-01 |

## Context

ADR-083 decided the four reader contracts, the Documentation Steward and
domain-owner review split, and the example-safety markers. It also said that
the existing `platform-engineer` skill would point to four planned templates
under `docs/_templates/`, and that Homelab would not create a second project
documentation skill.

Since then, `platform-engineer` has become a dispatcher. Its RFC/ADR procedure
moved to `homelab-proposals` (#1472) and its commit and PR text to `git-pr`
(#1473). The docs procedure (page shapes, style rules, an editing workflow, a
five-pass review and a prose pass) is about 430 lines of references. Putting
it in `platform-engineer` would load it for every manifest change.

PR #1474 added `homelab-docs` as its own skill without recording that it
departs from ADR-083. `docs/_templates/` does not exist yet.

## Scope

### In scope

- Where the documentation writing, editing and review procedure lives.
- How `platform-engineer` and `homelab-docs` divide the work.

### Out of scope

- The four reader contracts, the Steward review split, the example-policy
  markers and the observability pilot. ADR-083 still decides these.
- The content of the planned `docs/_templates/`.

## Decision drivers

| Priority | Driver | Why it matters |
|---------:|--------|----------------|
| 1 | One owner per procedure | Two copies of the docs rules drift, and reviewers enforce only one |
| 2 | Agent context cost | A procedure loaded on every task crowds out the task's own evidence |
| 3 | Consistency with the other skills | Proposals and Git text already have their own skills under the same dispatcher |

## Decision

We will keep the documentation procedure in `.agents/skills/homelab-docs/`.
The dispatcher routes every page, runbook and hub edit to `homelab-docs` and
does not restate the docs rules. Since 2026-12-22 the dispatcher is the
duynhlab plugin's `platform-mode` router together with the `AGENTS.md`
Reference table; `platform-engineer` held that role before.

`homelab-docs` builds on `AGENTS.md § Docs conventions` and does not copy it.
When the ADR-083 templates exist under `docs/_templates/`, `homelab-docs`
points to them; the dispatcher does not.

### Decision rules

| Rule | Required behavior |
|------|-------------------|
| **Ownership** | `homelab-docs` owns how a page is written, verified, edited and reviewed |
| **Dispatch** | The dispatcher routes docs work to `homelab-docs` and holds no docs procedure itself |
| **Conventions** | Repository-wide docs rules stay in `AGENTS.md`; the skill links them |
| **Boundary** | `homelab-proposals` owns research, RFC and ADR files; `homelab-troubleshooting` decides where an incident finding goes, and `homelab-docs` writes the page |

## Alternatives considered

| Option | Benefits | Costs / risks | Result |
|--------|----------|---------------|--------|
| **A — Dedicated `homelab-docs` skill** | Loaded only for docs work; one owner; matches the other split skills | A second project skill, against ADR-083's wording | Selected |
| **B — Fold the procedure into `platform-engineer`** | Keeps ADR-083 as written | Every task loads the docs procedure; undoes the dispatcher split | Rejected |
| **C — Templates only, no procedure** | Smallest footprint | The templates do not exist yet, and a template does not tell an agent how to verify or review | Rejected |

### Why the selected option won

It keeps one owner for the docs procedure and costs context only when an agent
writes docs, as `homelab-proposals` and `git-pr` already do.

### Why the closest alternative lost

Option B honours ADR-083's wording, but the reason for that wording was one
operating procedure. The dispatcher still provides that, so the extra skill
does not split authority.

## Consequences

### Positive consequences

- Agents load the docs procedure only when they edit docs.
- The rule for which skill owns a runbook edit is explicit.

### Negative consequences and accepted trade-offs

- There is one more project skill to version and keep in step with `AGENTS.md`.

### Neutral consequences

- ADR-083's obligation "Point `platform-engineer` to the templates" becomes
  "Point `homelab-docs` to the templates" once this ADR is accepted.

## Implementation obligations

| Obligation | Owner | Tracking | Completion signal |
|------------|-------|----------|-------------------|
| Ship `homelab-docs` and route to it from `platform-engineer` | `duynhne` | #1474 | Done |
| On acceptance, record the partial supersede in ADR-083 (Superseded by row, § Amendments) and in the ADR index | `duynhne` | [#1477](https://github.com/duynhlab/homelab/issues/1477), done 2026-11-01 | ADR-083 points to this ADR |
| Point `homelab-docs` to `docs/_templates/` when ADR-083 adds them | `duynhne` | Done 2026-11-01 | `homelab-docs` links each template |

## Validation and compliance

| Requirement | Verification |
|-------------|--------------|
| One owner | `AGENTS.md` and the `platform-mode` router contain no docs procedure, only the routing row |
| No copied conventions | `homelab-docs` links `AGENTS.md § Docs conventions` instead of restating it |

## Revisit triggers

- `docs/_templates/` and the Steward tooling make the skill's references
  redundant.
- The project skills are merged back into one for another reason.

A changed decision requires a new ADR that supersedes this one.

## References

- [ADR-083](../ADR-083-documentation-steward/)
- [RFC-0033](../../rfc/RFC-0033/)
- [homelab-docs skill](../../../../.agents/skills/homelab-docs/SKILL.md)
- [platform-engineer skill, last version before its removal](https://github.com/duynhlab/homelab/blob/4d080563dc2e3f84137f4a249d0795b7f077fafa/.agents/skills/platform-engineer/SKILL.md)
- [duynhlab/skills](https://github.com/duynhlab/skills), the plugin whose `platform-mode` router dispatches now

## History

| Date | Status / adoption | Change |
|------|-------------------|--------|
| 2026-11-01 | Proposed / Partial | Records the `homelab-docs` skill shipped in #1474 as a partial supersede of ADR-083 |
| 2026-11-01 | Proposed / Complete | `docs/_templates/` exists and homelab-docs 1.2.0 routes every shape to its template |
| 2026-11-01 | Accepted / Complete | Owner accepted the decision; ADR-083 records the partial supersede; tracking issue #1477 opened |
| 2026-12-22 | Accepted / Complete | Amended in place: `platform-engineer` left homelab; its working rules became the duynhlab plugin's principles and runbooks, its repository facts moved to `AGENTS.md § Working in this repo`, and the plugin's `platform-mode` router plus the `AGENTS.md` Reference table took over the dispatch. `homelab-docs` stays in homelab |
