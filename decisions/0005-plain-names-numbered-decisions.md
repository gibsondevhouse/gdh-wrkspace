---
title: Plain folder names, numbered only where order is the point
kind: decision
status: accepted
created: 2026-12-07
updated: 2026-12-07
---

# Plain folder names, numbered only where order is the point

## Context

The owner's drives use numbered folders (`06_projects/01_active/`) to force an order in file browsers. That works for a personal drive. In a repo meant to be read on GitHub by people who have never seen it, numbers become noise, and inserting a folder between `03` and `04` means renaming everything.

## Decision

Top-level and topic folders have plain lowercase names. Reading order is given by `INDEX.md` and `README.md`, not by the filesystem.

Numbers are used exactly where order *is* the content: decision records (`NNNN-<slug>.md`), snapshots and notes dated `YYYY-MM-DD`.

## Rejected

- **Numbered top-level folders:** brittle to insertion, meaningless on GitHub, and they encode a reading order that the index already gives.
- **Numbered knowledge documents:** a document's position in a list is not a fact about the document.

## Consequences

Easier: folders can be added without renaming neighbors. Links never break because of a renumbering.

Harder: a file browser sorts alphabetically, so `agentkit/` comes before `knowledge/`. The README map is the fix.
