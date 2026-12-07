---
title: Agent files live in a visible agentkit/ and are installed by a script
kind: decision
status: accepted
created: 2026-12-07
updated: 2026-12-07
---

# Agent files live in a visible `agentkit/` and are installed by a script

## Context

Skills had three homes: `brain/general/skills/` and per-project `skills/` in one workspace, `.agents/skills/` in the other, plus the user-level folders each agent reads (`~/.claude/skills`, `~/.agents/skills`, `~/.codex/skills`, and so on). Edits happened in whichever copy was open. The older workspace had already decided "the brain is the source" (2026-12-05) but the other workspace had its own source.

## Decision

`agentkit/` at the root is the one source for skills, agents, hooks, workflows and instruction templates. It is a plain visible folder, not a dotfolder. `python tools/sync.py push --apply` copies it into each agent's user-level folder listed in `config/settings.local.json` for this machine. `sync.py` never deletes, and warns before overwriting a copy that is newer at the target. `pull` brings such edits back.

Project-specific suites live in `private/projects/<project>/` and install into that project's repo the same way.

Third-party skills are not vendored. `agentkit/skills/SOURCES.md` lists them with their installer.

## Rejected

- **`.agents/skills/` in this repo, so tools auto-load it:** opening this workspace in an agent would load every skill at once, including ones meant for other contexts. Also hidden from the people this repo teaches.
- **Symlinks from each agent's folder into the repo:** no symlinks on exFAT drives; and Windows symlinks need elevated rights.
- **Vendoring third-party skills:** each installer writes a different variant per agent, and the copies go stale.

## Consequences

Easier: one place to edit. One command to install. A fresh machine is three steps from having every skill.

Harder: `sync.py` has to be good. It must be cautious about overwrites and must never delete. Its tests matter.
