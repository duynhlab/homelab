# git-pr changelog

The skill's version is `metadata.version` in [SKILL.md](SKILL.md); the rules
for bumping it are in [AGENTS.md § Skill versioning](../../../AGENTS.md#skill-versioning).
Newest first.

## [Unreleased]

## [2.4.1] - 2026-12-16

- § Author and co-author: the `git commit-tree` rewrite moves the branch with
  `git reset --soft`, not `--hard`, so uncommitted work survives (SkillSpector
  TM1 finding).

## [2.4.0] - 2026-12-15

- § Author and co-author: record that some agent commit paths re-inject
  `Co-authored-by: ... <cursoragent@cursor.com>` on every `git commit`,
  including `--amend -F --no-verify`, and give the `git commit-tree` rewrite
  that removes it. Name `Grok Build` alongside `Cursor` as a forbidden
  tool-injected co-author.

## [2.3.0] - 2026-11-04

- The co-author trailer is `Co-Authored-By: duynhbot <bot@duynh.me>`. The
  bot account was renamed from `duynebot`; the email is unchanged, so GitHub
  still links the co-author. Older commits keep the old name.

## [2.2.0] - 2026-11-01

- Add § Squash merge: keep a PR at one commit, or set the squash message so
  it carries one duynebot trailer; GitHub's default for a multi-commit PR
  repeats it after a `---------` line.

## [2.1.0] - 2026-11-01

- Tie closing keywords to complete issue acceptance evidence; partial deliveries
  retain their verification work.

## [2.0.0] - 2026-11-01

- Renamed from `git-commits`: the skill now owns PR titles and descriptions
  as well as branch names and commits. The PR title follows the commit
  subject rules because it becomes the squash subject.
- Add § Pull requests: read the current description before updating, lead
  the Summary with why in about 100 words, list no files, report only checks
  that ran, and publish with `--body-file`.
- Add § Writing style (ASD-STE100 sentence rules, no dictionary).
- Closing keywords move to the PR description; a commit never carries one.

## [1.0.0] - 2026-10-16

- Baseline: commit and branch conventions centralised in #1281; semantic `type(scope):` subjects, the duynhne author and the duynebot co-author since #1399.
