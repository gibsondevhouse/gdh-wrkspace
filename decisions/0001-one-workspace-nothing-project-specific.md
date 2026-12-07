---
title: One workspace for everything known, nothing project-specific
kind: decision
status: accepted
created: 2026-12-07
updated: 2026-12-07
---

# One workspace for everything known, nothing project-specific

## Context

Knowledge had grown in two places on two drives: an app-with-a-brain on one (skill-mngr, Windows), a Markdown knowledge base on the other (shinjuterasu, macOS). Each held skills, decisions, notes on developers, notes on projects and a backlog, in different shapes. Each had started to absorb the other. Neither could be published, because project and people details were mixed in everywhere.

## Decision

One repository, `gdh-wrkspace`, holds everything its owner knows: knowledge by topic, decisions about how to work, agent files, studies of other repos, templates and tools. It holds nothing about any single project and nothing about any real person. Those live in a gitignored overlay (`decisions/0002`).

The two older workspaces are folded in according to `docs/migration-map.md`. skill-mngr survives as an app whose engine scripts move here; shinjuterasu is absorbed entirely.

## Rejected

- **Keep two repos and cross-link:** the drift was the problem. Two sources of truth for skills meant neither was trusted.
- **One repo with project folders inside it:** cannot be published without an audit, and the audit never happens.
- **A wiki or notes app instead of a git repo:** agents read files. The workspace must be plain files in a folder they can open.

## Consequences

Easier: one place to look, one index, one check. The repo can be public from day one. Rookies can fork the empty shell.

Harder: the migration is a real job (the map lists eleven redundancies). Project-specific guides have to be split into pattern and instance.

Revisit: after the migration, when the first month of use shows whether the ten topics are the right ten.
