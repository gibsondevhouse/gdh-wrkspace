---
title: Rubric
kind: standard
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - gdh-dev/apps/desktop/rubric/rubric.md
tags: [rubric, scoring, evidence, agent-system]
---

# Rubric

Version 0.2.0 (draft). The one yardstick for every profile: repos, developers, teams and you. Scoring them all on the same dimensions is what makes them comparable, and what makes progress measurable. Versions are tracked in [CHANGELOG.md](CHANGELOG.md).

> **Draft.** The dimensions are a starting list, and the levels have no detailed descriptions yet. Treat scores as rough until version 1.0.0.

## Requirements

1. **Score each dimension 1 to 5.** Check: every dimension in the table below has a number or `n/a`.
2. **Every score cites evidence:** a file path, a commit or a PR. Check: no score without a citation beside it.
3. **No evidence, no score: write `n/a`.** A solo project with no PRs scores `n/a` on review, not 1. Check: no 1 where the evidence is merely absent.
4. **Every note, profile and snapshot records the rubric version it was scored with.** Check: the version appears in the scored document's frontmatter or header.

## Scale

| Score | Meaning |
|---|---|
| 1 | Missing |
| 2 | Ad hoc: done sometimes, no clear pattern |
| 3 | Consistent: done the same way most of the time |
| 4 | Strong: consistent, and enforced by tooling or review |
| 5 | Exemplary: worth copying |

## Dimensions

| id | Dimension | Looks at |
|---|---|---|
| `testing` | Testing | Whether tests exist, what they cover, whether they change alongside the code |
| `ci` | CI and automation | Checks that run on every change: build, lint, tests, release |
| `commits` | Commit hygiene | Message quality, size, one change per commit |
| `review` | Review culture | Whether changes get reviewed, how thoroughly, what gets pushed back |
| `docs` | Documentation | README, setup steps, contributing guide, comments where code isn't obvious |
| `architecture` | Architecture consistency | A structure you can predict, patterns used the same way throughout |
| `dependencies` | Dependency care | Few, pinned, kept up to date |
| `agent-system` | Agent system | The system that lets coding agents do careful work: a rulebook agents read, checks that enforce it, proof before "done", skills for repeat jobs, written decisions, and mistakes turned into rules. The six parts are in [The system](../the-system.md). |

### Scoring `agent-system`

Count the six parts in [The system](../the-system.md) that the evidence shows. This is a rough guide until the levels are written:

| Score | Looks like |
|---|---|
| 1 | No rulebook for agents and no automatic checks |
| 2 | A rulebook exists, or some checks exist, but nothing ties them together |
| 3 | A rulebook and one check command, used on most changes |
| 4 | Checks run by themselves (a git hook or CI) and block bad changes; decisions are written down |
| 5 | All six parts, and history shows the loop: a mistake, then a new rule or check |

A repo built without coding agents can still score here: its contributing guide is its rulebook, and its checks are checks.

## Exceptions

None. A dimension that cannot be scored is `n/a`, never skipped silently.

## Still to define

For each dimension:

- What a 1, 3 and 5 look like, with an example of each.
- Which evidence counts.
- Whether it applies to a repo, a developer, a team, or all three.

## Evidence

- The rubric's own history is in [CHANGELOG.md](CHANGELOG.md).
