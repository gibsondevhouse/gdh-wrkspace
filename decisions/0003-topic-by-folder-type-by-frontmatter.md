---
title: Topic by folder, type by frontmatter
kind: decision
status: accepted
created: 2026-12-07
updated: 2026-12-07
---

# Topic by folder, type by frontmatter

## Context

The older knowledge base had both topic folders (`security/`, `frontend/`) and type folders (`runbooks/`, `decisions/`) at the same level. A runbook about deploying a frontend app had to choose between living with the frontend guides or with the other runbooks, and either choice made it hard to find from the other side.

## Decision

Inside `knowledge/`, folders are topics only. Every document carries a `kind:` in its frontmatter (`guide`, `standard`, `checklist`, `runbook`, `reference`). A runbook lives next to the guide it supports. There is no `runbooks/` folder.

`decisions/` and `studies/` stay as top-level folders because they are different *kinds of thing* with their own lifecycle (numbered, append-only; pinned to a commit), not topics.

The ten topics are: `ai-agents`, `architecture`, `backend`, `data`, `frontend`, `generative-media`, `infrastructure`, `process`, `security`, `testing`. A new topic needs a decision record.

## Rejected

- **Type folders at the top (`guides/`, `runbooks/`, `standards/`):** you look for "the deployment runbook" by topic, not by type. Types are what you filter on once you are in the right place.
- **Tags instead of folders entirely:** folders are what a file browser and an agent see first. Tags are extra, not instead.
- **Vendor or framework folders (`cloudflare/`, `sveltekit/`):** every one is a bet that the vendor is still in use in five years. Topics outlive vendors.

## Consequences

Easier: one place per subject. The check command can validate `kind`. A future "list every runbook" is one script, not one folder.

Harder: nothing much. The frontmatter is one more thing to fill in, and `tools/new.py` fills it.
