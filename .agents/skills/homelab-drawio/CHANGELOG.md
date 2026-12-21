# homelab-drawio changelog

The skill's version is `metadata.version` in [SKILL.md](SKILL.md); the rules
for bumping it are in [AGENTS.md § Skill versioning](../../../AGENTS.md#skill-versioning).
Newest first.

## [Unreleased]

## [1.2.0] - 2026-12-21

- `status: reference` for nodes and edges: not deployed, design still in
  research (AGENTS.md step 2). Drawn like `planned`, with its own legend line;
  the label must say `reference`, as `planned` must say `planned`.
- The lifecycle word must be a marker, its own segment of a line
  (`relay · reference`, `search (planned)`, or a line that is only the word):
  "Unplanned outage", "Reference data", "reference_id" and prose such as
  "planned route" no longer pass, and a label carrying both markers is an
  error. Every committed diagram already used the marker form.
  `validate_house.py` reads the HTML label line by line and names the marker
  it found.
- `diagram.lifecycle: research | accepted` refuses the other lifecycle's word
  in a view (`house.lifecycle_word`).
- Catalogue: Apache Kafka (Simple Icons) and Strimzi (CNCF Artwork),
  explicitly labelled RFC-0035 candidates, for the messaging views.

## [1.1.1] - 2026-12-16

- `export.py` and `generate.py` give every `drawio`, `dot` and ImageMagick
  call a timeout (300s export, 120s `dot` and ImageMagick, 60s version probe),
  so a hung tool ends the run with a message instead of stalling the agent
  (SkillSpector review).

## [1.1.0] - 2026-12-08

- **Sequence view** (`question: sequence`): participants left to right,
  messages top to bottom, tier frames, phase bands, step numbers and
  activation bars, all derived from IR order with no coordinates
  (`scripts/sequence.py`). Its own gates replace the top-down geometry gates.
  In the exported SVG the messages take turns in step order.
- **Layer bands** (`bands`) for top-down views: full-width background bands
  over contiguous layers with a label column.
- New rule `geometry.short_segment`: a route segment under 8px at an end or
  under 16px between two turns.
- A legend sample is no longer reported as an unlabelled dashed edge.
- `--strict` is the bar for a diagram embedded in a hub page.

## [1.0.1] - 2026-11-01

- Eval 0 asserts the v2 palette from `assets/homelab.json`; the v1 fills
  failed a correct diagram. Evals 0–2 save under `docs/architecture/<domain>/`.
- `icon_style.py` commands in house-style and icons run from the skill
  directory, as SKILL.md says.
- Link to git-pr after the git-commits rename (#1473).

## [1.0.0] - 2026-09-22

- Baseline: IR-driven Draw.io authoring, created in #1069. Latest behaviour: edges stay in their frames with 14 px lanes (#1390) and `house.missing_logo` with the PgBouncer and PeerDB icons (#1391).
