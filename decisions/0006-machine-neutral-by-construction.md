---
title: Machine-neutral by construction
kind: decision
status: accepted
created: 2026-12-07
updated: 2026-12-07
---

# Machine-neutral by construction

## Context

The workspace is cloned on a Windows desktop and a MacBook, and often lives on a USB drive formatted for both. Such a drive records no file ownership, has no symlinks, no executable bits, and is case-insensitive. Drive letters change between machines. Absolute paths in one older workspace's skills were Mac-only; a CRLF commit from the other turned every later diff into a whole-file change.

## Decision

- Every path in a document is relative to the repo root or to `clones/`. Personal absolute paths (`/Users/<name>/`, `/Volumes/<drive>/`, `C:\Users\<name>\`, `/home/<name>/`) are forbidden and the check command scans for them.
- Line endings are LF everywhere; `.gitattributes` normalizes on commit and `.editorconfig` tells editors.
- Nothing depends on a symlink, an executable bit or case-sensitive names.
- Anything that differs per machine lives in `config/settings.local.json` under `machines.<hostname>`.
- Git is the only sync channel between machines. Nothing is mirrored at the filesystem level.

## Rejected

- **A mirroring tool between the drives:** two copies that drift silently, and conflicts with no history.
- **Allowing absolute paths in skills "because skills are machine-local":** that is how the older workspace ended up with Mac-only skills. Skills read paths from config.

## Consequences

Easier: the same file reads correctly on both machines. A new machine needs one config entry.

Harder: scripts have to resolve paths from the repo root and from config, never from where they happen to be run. Tests cover that.
