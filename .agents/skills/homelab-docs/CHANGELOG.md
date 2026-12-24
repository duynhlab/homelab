# homelab-docs changelog

The skill's version is `metadata.version` in [SKILL.md](SKILL.md); the rules
for bumping it are in [AGENTS.md § Skill versioning](../../../AGENTS.md#skill-versioning).
Newest first.

## [Unreleased]

## [1.5.0] - 2026-12-24

- Conventions: pages are read by section (descriptive headings, no
  hand-written contents, hubs that navigate, anchors recorded when renamed).
- Conventions: alert runbooks quote the rule's expression, name their causes
  and use fail-fast shell variables; `scripts/docs-alertcheck.py` and
  `scripts/docs-check-selftest.sh` check both.
- Conventions: `status` is one value from a closed set per `type`, and a
  superseded or archived page links its successor in `superseded_by`
  (`replaced_by` is gone); `scripts/docs-statuscheck.py` checks both.

## [1.4.0] - 2026-12-24

- A new page is linked from its area hub only; `docs/README.md` no longer
  lists every page.
- Conventions: page metadata is YAML frontmatter with a required `summary`;
  titles name the subject in sentence case; diagram images are Markdown.

## [1.3.2] - 2026-12-22

- Conventions: no hub directory around a single page; a one-doc subsystem
  lives in `docs/api/<subsystem>.md` with its Design record on top.

## [1.3.1] - 2026-12-22

- Point at the duynhlab plugin's `git-pr` skill and AGENTS.md § Working in
  this repo: `git-pr`, `git-worktrees` and `platform-engineer` left
  homelab.

## [1.3.0] - 2026-12-22

- Add `references/conventions.md`: the repository-wide docs conventions,
  documentation history and evidence, manifest comments and the diagram
  workflow, moved out of AGENTS.md unchanged so the skill owns the rules it
  writes to. SKILL.md and `style-rules.md` link there.

## [1.2.0] - 2026-11-01

- Add `references/teaching.md`: layer a page basic → complex with the
  platform's own components as the example, open with observable outcomes,
  write every step as action → command → real output → what to notice →
  checkpoint, define terms on first use, use GitHub alerts only for a
  deviation or a state change, and close with next steps. Adapted from an
  open-source docs-writer agent; the step shape and depths are homelab's.
- Page shapes map every shape to its ADR-083 contract and to the generic
  templates in `docs/_templates/` (tutorial, how-to, reference,
  explanation), beside the area variants.
- Review framework gains Pass 3b: Teaching.
- Finish the change runs `scripts/docs-check.sh` (links, fences, Mermaid,
  token patterns, inbound links) instead of listing the checks by hand.

## [1.1.0] - 2026-11-01

- Runbook shape follows `docs/observability/runbooks/_TEMPLATE.md` (adds
  Safety, Recovery validation, Escalation) instead of restating the older
  five-section order.
- Route the optional RFC domain doc (RFC process step 4) here.
- Link ADR-090, which partly supersedes ADR-083's "no second documentation
  skill" clause.

## [1.0.0] - 2026-11-01

- Baseline: a router over the homelab docs conventions with five references:
  page shapes mapped to Diátaxis, style rules with the homelab term table and
  the current-state-vs-records boundary, an editing workflow with triage, a
  five-pass review framework with homelab blockers, and a prose-quality pass.
  Adapted from an open-source technical-writing skill; the verification order
  (manifests and cluster first, records by status, Context7 for upstream) and
  the status labels are homelab's own.
