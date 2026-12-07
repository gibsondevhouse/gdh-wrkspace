---
title: Rubric scores and dossier disciplines are two axes, not one
kind: decision
status: proposed
created: 2026-12-07
updated: 2026-12-07
scope: every profile in the private overlay
---

# Rubric scores and dossier disciplines are two axes, not one

## Context

Two ways of recording a developer arrived from the two older workspaces. One scores people and repos on eight rubric dimensions (testing, ci, commits, review, docs, architecture, dependencies, agent-system), with a version and dated snapshots, so scores are comparable over time. The other files evidence under seven disciplines (ui, auth, data, backend, tooling, docs, runtime) with a strict evidence standard, append-only. They overlap, and the migration map asked whether to merge them into one axis.

## Decision

Keep both, as two axes with two jobs. The **rubric** answers "how good, compared to what, and is it moving?": a small fixed set of dimensions, scored 1 to 5 with evidence or `n/a`, rewritten with a snapshot each time. The **disciplines** answer "what exactly do they do, and where is the proof?": filing by area, append-only, never scored. A profile holds the rubric; `disciplines/` beside it holds the dossier. A rubric score may cite a discipline file as its evidence.

## Rejected

- **Merge into eight dimensions:** the disciplines are about subject area; the dimensions are about quality. "ui" is not a score and "review" is not a filing cabinet.
- **Merge into seven disciplines:** loses comparability across people and over time, which is what the rubric exists for.

## Consequences

Easier: each axis stays simple, and the templates already exist for both. The rubric can change version without touching evidence; evidence can grow without rescoring.

Harder: two files to keep in step per person. The rule that a score cites evidence is what ties them.
