# Repository conventions for docs, comments and diagrams

The repository-wide rules this skill writes to. They apply to every page under
`docs/`, runbooks, READMEs, manifest comments and diagrams, whichever skill or
task produced the change.

## Docs conventions

- **English only**; **Mermaid is the default** for diagrams (never ASCII art). Reach for **Draw.io** only when it is asked for by name or an existing `.drawio` is being edited → [`homelab-drawio` skill](../../homelab-drawio/SKILL.md).
- Architecture guides use the house shape (model: [`docs/observability/profiling/README.md`](../../../../docs/observability/profiling/README.md)): hook → quick facts → concept → architecture → platform behavior → operations → references. Adapt to the reader's task: hubs prioritize navigation, runbooks prerequisites/actions/expected results/recovery, and references lookup. Include diagrams where they answer a useful question.
- **Be accurate to the deployed reality.** Mark designed-but-not-yet-deployed things as **planned** (don't describe targets as current); cross-check claims against the manifests.
- **Synthesize external material in-house** — learn from articles/newsletters, then write it in our own words + Mermaid; **don't embed third-party links** (official product docs already in a References section are fine).
- One hub per area; link every new doc from its area hub. [`docs/README.md`](../../../../docs/README.md) links the hubs, not every page.
- **No hub around a single page.** A subsystem with one doc gets one
  `docs/api/<subsystem>.md` that opens with a Design record row (RFC and ADR
  links), not a new area directory with a README wrapping it. Open a directory
  only when the area has several docs. **Why:** the payment docs (#434, #435)
  started as `docs/payments/{README,reconciliation}.md` and were folded into
  `docs/api/payments.md`; a one-page hub is only indirection.
- **New pages start from [`docs/_templates/`](../../../../docs/_templates/README.md)** (the ADR-083 reader contracts: tutorial, how-to, reference, explanation) or the area's own template. Run `make docs-check` before pushing a docs change; CI runs the same script on the changed pages.
- **RFC domain spin-off:** when an owner promotes research to `docs/<area>/<topic>/README.md`, use the house shape above, English only, link `RFC-NNNN/research.md` + `RFC-NNNN/README.md`. Diagrams may repeat research — keep labels accurate to deployed vs **planned** reality.

## Frontmatter and titles

The docs site and the MCP index (`duynhlab/knowledge-base`) read every page
under `docs/` as data, so page metadata is YAML frontmatter, not a table in
the body.

- One `key: value` per line, snake_case keys; a value is plain text or a
  double-quoted string (quote anything with `:`, backticks, links or quotes).
  No lists, no nesting. `scripts/docs-check.sh` checks the shape.
- `summary` is required on every page except runbooks, where the first
  sentence of **Meaning** is used: one sentence under 160 characters that says
  what the page covers or decides. It is the line search and agents see.
- `type` names the shape when it is one of `runbook`, `adr`, `rfc`,
  `research`, `chapter`, `how-to`, `tutorial`, `reference`, `explanation`,
  `audit`, `diagrams`, `template`. A copy of a template changes it.
- `status` is one value from the set of the page's `type`; where it applies
  and why go in `status_note`. `scripts/docs-statuscheck.py` holds the sets:
  - `adr`, `rfc`, `research`: `proposed`, `researching`, `provisional`,
    `accepted`, `implemented`, `superseded`, `withdrawn`, `rejected`,
    `deferred`, `deprecated`; a finished `research.md` is `frozen`.
  - `runbook`: `active`, `inactive`, `inert`, `gated`, `not deployed`.
  - any other page: `active`, `archived`, `not deployed`, `as-executed`.
  A page without `status` reads as unknown, never as active.
- A superseded or archived page names its successor in `superseded_by`: one
  Markdown link relative to the page, or several separated by commas when the
  content was split. `status: superseded` requires it.
- `severity`, `category`, `audience`, `adoption` and `deployment_status` start
  with one lower-case word or short phrase; the detail goes in a `_note` key.
- The other rows of a template (source, metrics, dashboard, owners, scope and
  so on) are frontmatter keys too. Leave a key out instead of writing `—`.
- Facts about the subsystem (versions, backends, manifests) are content: they
  stay in a quick-facts table in the body.
- The H1 names the subject in sentence case: no "Guide", "Documentation" or
  "Runbook:", no parenthetical, no clause after a dash (that clause is the
  `summary`). Records are `ADR-NNN: Title` and `RFC-NNNN: Title`; research is
  `RFC-NNNN research: Title`. An alert runbook's H1 is the alert name.
- A diagram image is Markdown, `[![alt]({name}.svg)]({name}.svg)`. Raw HTML does not
  render on the site.

## Pages read by section

A reader arrives from search, and an agent reads one section by its heading
without seeing the rest of the page.

- A heading names what its section says. `Overview`, `Introduction`, `Notes`
  and `Details` say nothing in a heading list; learning chapters keep their
  fixed template headings.
- No hand-written table of contents: GitHub and the docs site both build one.
- A hub (`README.md`) navigates: one sentence on the area, then a table from
  the reader's need to the page that answers it. A fact lives on the page
  that owns the subject; the hub links to it.
- Renaming a heading renames its anchor. Fix the links in the same change and
  record the old anchor for the docs site in `knowledge/redirects.json` of
  `duynhlab/knowledge-base`. A `runbook_url` points at a file, so a runbook
  keeps its file name.

## Alert runbooks

- The quoted alert expression is the rule's, comparison included, under a
  `# Alert expr` or `# The alert expr` comment in a `promql` block.
  `scripts/docs-alertcheck.py` compares it with the rule of the same name
  under `kubernetes/`; drill-down queries follow under their own comments.
- **Meaning** states the condition the rule has: threshold, window and `for`.
  An error rate above zero is not "every request failed".
- Causes have names, not numbers: a table of Observation, Confirm and Next
  step, each row pointing at a Mitigation step.
- A shell variable the reader must set fails fast when unset:
  `NS="${NS:?set NS to the alert's exported_namespace}"`. A bare
  `NS=<namespace>` is a redirect when pasted.
- `status` is the page's claim about the rule; leave it out when there is no
  evidence. A rule in Git is not proof that it is loaded.

## Documentation history and evidence

- Use Git history and PRs for editorial change history. Ordinary guides,
  references and indexes do not need a manually maintained update footer.
- Update explanations in place to describe the resulting system. Release
  changes belong in CHANGELOG; design rationale belongs in the owning ADR/RFC.
- Keep dates that belong to decisions, incidents, releases and measurements,
  including RFC/ADR lifecycle metadata and historical evidence records.
- Record verification beside the relevant claim or procedure: scope, date,
  source or environment/version, and evidence reference. Distinguish repository
  review from runtime testing; refresh the date only when that check is repeated.
- Before removing a narrative footer, preserve unique operational knowledge in
  its owning section and unique evidence in its existing record. Consolidate
  the useful content instead of relocating the editing diary verbatim.

## Manifest comments

- Explain a current, non-obvious constraint, its reason or the consequence of
  changing it, beside the relevant field. Prefer 1–3 lines per explanation;
  retain more when necessary to make an operational warning unambiguous.
- Keep one explanation per concern. Update or replace comments attached to
  changed fields so they describe the resulting configuration; omit comments
  that merely restate YAML. Review within the task's scope.
- Put long operational guidance in the owning guide/runbook and link it.
  Release history, incident timelines, logs and validation evidence belong in
  commits, PRs or the owning record, not accumulated beside a value.
- Keep disabled configuration when it represents an intentional current state,
  with a short reason and a reference for re-enabling it. Remove obsolete
  alternatives only after checking their purpose.
- Preserve tooling directives (including Flux image-policy markers), license
  notices and comments inside embedded scripts/configuration with their own
  semantics. Comment cleanup must preserve parsed and rendered configuration.

## Diagram workflow

Treat every architecture diagram as an executable summary of the repository,
not decoration. [`docs/api/api.md`](../../../../docs/api/api.md#platform-api-topology) is the
reference style.

1. **Choose one question.** State whether the diagram explains topology, a
   request path, ownership, lifecycle, or a historical migration. Split a
   diagram that tries to answer more than one of these.

   **Repeating a diagram in another file is allowed**, and is not the same as
   splitting one badly. Two files may draw the same system when each owns a
   different question about it — `docs/api/workflows.md` owns the work layer's
   topology, `docs/api/temporal.md` owns how a task finds its build, and
   `docs/proposals/rfc/RFC-NNNN/` owns why the shape was chosen. When you carry a
   diagram across, say in the lead-in which question *this* copy answers, and
   **link** the canonical explanation rather than restating it. What is forbidden
   is two files claiming the same answer, because then only one can be right after
   the next change. `docs/api/` is the trusted source for every microservice, so a
   diagram it lacks is a gap worth closing even when a proposal already has one.
2. **Verify current reality.** Check service code, `docs/api/{service}.md`,
   `local-stack/compose.yaml`, and the relevant Kubernetes manifests. A current
   topology must include every relevant deployed service, worker, backend, and
   protocol. Historical diagrams must say **historical** in the surrounding
   text.

   For anything not deployed, the label follows the **design record's status**,
   not your confidence in it:

   | Record state | Label | Example |
   |---|---|---|
   | ADR/RFC `Accepted`, not yet applied | **`planned`** | a decided rollout that has not landed |
   | ADR `Proposed` under an `Accepted` RFC | **`planned`** + name the record + **`not installed`** | `planned — ADR-055, not installed` |
   | Research phase, direction still open | **`reference`** + **`not deployed`** | shapes explored in `research.md` |

   A `Proposed` ADR is committed in *direction* and not in *decision*, so its
   nodes may be drawn — naming the record is what keeps that honest, and it gives
   a reader one place to check whether the answer has changed.
3. **Use semantic structure.** The outermost subgraph/frame is the system
   boundary (the cluster); only off-platform nodes (browser, Git, registry,
   third parties) sit outside it. Prefer domain/layer subgraphs nested in it, stable node IDs,
   quoted labels, `<br/>` for intentional line breaks, and database shapes for
   persistent stores. Label edges with protocols or ports only when that detail
   helps answer the diagram's question.
4. **Use semantic colors.** Architecture flowcharts use the shared palette
   below. Signal-specific observability diagrams may additionally use the
   metric/log/trace/profile classes. Do not invent decorative per-node colors
   or rely on color alone to communicate state.

   ```text
   classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
   classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
   classDef worker fill:#fef3c7,color:#78350f,stroke:#d97706;
   classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
   classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
   classDef external fill:#f1f5f9,color:#334155,stroke:#64748b;
   classDef metric fill:#ffe8cc,color:#111,stroke:#e8590c;
   classDef log fill:#d3f9d8,color:#111,stroke:#2f9e44;
   classDef trace fill:#c5f6fa,color:#111,stroke:#0c8599;
   classDef profile fill:#f3d9fa,color:#111,stroke:#9c36b5;
   classDef collector fill:#e0f2fe,color:#0c4a6e,stroke:#1971c2;
   classDef planned fill:#fff,color:#475569,stroke:#64748b,stroke-dasharray:5 5;
   ```

5. **Make state explicit.** Solid arrows are current paths. Dotted arrows mean
   optional, indirect, reference, or documented exceptions and must have a
   label. Planned nodes and edges must also contain the word `planned`; a dashed
   border is supplementary, not the only signal. In Draw.io, **moving** dashes
   (`flowAnimation`) mark a current primary flow and are not a dotted arrow; a
   static PNG shows them as dashes, so read the legend (house style § Edges in
   the [`homelab-drawio` skill](../../homelab-drawio/references/house-style.md#edges)).
6. **Provide a legend at the right level.** A platform-wide architecture with
   four or more semantic classes needs a compact legend. Area-level and smaller
   diagrams may rely on the nearest area legend when they use exactly the same
   palette. Sequence diagrams and data charts do not need class
   definitions.
7. **Render before review.** Render every changed Mermaid block with `mmdc` or
   Kroki, inspect the output for clipping and ambiguous crossings, then run
   link/fence checks. For an area-wide refactor, render every Mermaid block in
   that area, including unchanged diagrams, to catch shared-reader regressions.
