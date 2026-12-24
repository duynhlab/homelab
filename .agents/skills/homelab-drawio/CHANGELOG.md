# homelab-drawio changelog

The skill's version is `metadata.version` in [SKILL.md](SKILL.md); the rules
for bumping it are in [AGENTS.md § Skill versioning](../../../AGENTS.md#skill-versioning).
Newest first.

## [Unreleased]

## [1.2.2] - 2026-12-24

- Embed a diagram with Markdown image syntax: the docs site does not render
  raw HTML.

## [1.2.1] - 2026-12-22

- Point at the duynhlab plugin's `git-pr` skill and AGENTS.md § Working in
  this repo: `git-pr`, `git-worktrees` and `platform-engineer` left
  homelab.

## [1.2.0] - 2026-12-22

- Add `scripts/check_all.py` and run it in CI (`diagrams` job in `ci.yml`):
  every committed `.drawio` must match its IR byte for byte, carry no ERROR,
  and stay within its warning count in `docs/architecture/validate-baseline.json`
  (174 warnings across 19 diagrams today). New diagrams still pass `--strict`.
  Pin the Python dependencies in `requirements.txt`.
- `connectivity.orphan_node` no longer fires on a diagram with no edges at all:
  a layer or stack map places boxes without connecting them (66 false warnings
  on the two RFC-0011 maps).
- SKILL.md points the palette and the Mermaid default at `homelab-docs`
  `references/conventions.md`, where they moved from AGENTS.md.

## [1.1.2] - 2026-12-22

- Point the diagram-workflow links, script comments and the palette's
  `_source` at `homelab-docs` `references/conventions.md`, where the rules
  moved from AGENTS.md.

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
