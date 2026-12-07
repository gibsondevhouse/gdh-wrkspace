---
title: Public shell, private overlay
kind: decision
status: accepted
created: 2026-12-07
updated: 2026-12-07
---

# Public shell, private overlay

## Context

The workspace must be publishable so it can be shared with people who are starting out. But a real workspace holds profiles of real developers, notes on the owner's own projects, growth notes about the owner's soft spots, and per-machine paths. None of that may ever be public, and "be careful" is not a mechanism.

## Decision

A folder `private/` inside the repo is ignored by git (`/private/*` with `!/private/README.md`). It holds `people/`, `projects/`, `xp/` and `scratch/`. Its layout is documented and its READMEs ship; its contents never do. `clones/` works the same way for other people's code. `config/*.local.json` works the same way for per-machine settings.

The check command (`tools/check.py`) fails if git tracks anything under those paths.

Anyone who wants the overlay versioned runs `git init` inside `private/`: a repository nested inside an ignored folder is invisible to the outer one, and can be pushed to a private remote.

## Rejected

- **A second, private repo as a sibling folder:** two clones to keep in sync, two places to `cd`, and every tool that reads "the workspace" has to know about both. The overlay keeps one root.
- **Encrypting private files in place (git-crypt and similar):** still risks a plaintext commit by mistake, and needs a tool installed on every machine. Ignoring is simpler and the check enforces it.
- **A `.private` dotfolder:** hidden from the people this is meant to teach. Visible and documented is better.

## Consequences

Easier: `git push` to a public remote is always safe. The private overlay travels with the drive, or with its own private repo.

Harder: a document that mixes pattern and instance has to be split before it can live in `knowledge/`. That is a feature.
