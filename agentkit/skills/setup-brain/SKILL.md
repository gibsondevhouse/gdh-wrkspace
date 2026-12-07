---
name: setup-brain
description: "Sets up this workspace for its owner on a new machine or drive: makes the settings file, creates the private overlay (the brain), asks a short self-assessment, studies one to three of the owner's own projects and writes the first XP profile with a snapshot. USE FOR: the first run after cloning, an empty or missing private overlay, 'set me up', 'start my profile', moving to a fresh drive or machine. DO NOT USE FOR: studying a repo (use teardown), refreshing an existing profile (use my-dev-xp or grow-my-brain), installing rules or checks into a project (use gear-up)."
metadata:
  created: 2026-12-05
  updated: 2026-12-07
  source: skill-mngr
---

# Set up a brain

> **Status: outline.** The steps are the plan. Refine them on the first real run.

The brain is the private overlay plus the owner's XP files: everything this workspace knows about one person. This skill creates everything the overlay needs and a first profile grounded in evidence, so the first growth note has something to compare against.

## Before you start

- `config/settings.local.json` must exist. If it does not, copy `config/settings.example.json` to it and ask the user to fill in `me.handle`, `me.identities` and the `machines.<hostname>` entry. `config/README.md` explains each field. `hostname` prints the machine name.
- The private root: read `machines.<hostname>.private_root` from `config/settings.local.json`. When it is unset, the private root is this repo's own `private/` folder. Every `<private_root>/...` path below means that folder.
- If `<private_root>/xp/profile.md` already exists, this brain is set up. Stop and offer `my-dev-xp` instead.

## Steps

1. Create whatever is missing from the layout in `private/README.md` with `python tools/new.py private`. Never overwrite an existing file.
2. Create the starting files from `templates/`:
   - `templates/xp-profile.md` → `<private_root>/xp/profile.md`
   - `templates/inventory.md` → `<private_root>/xp/inventory.md`
   - `templates/backlog.md` → `<private_root>/xp/backlog.md`
   - `<private_root>/people/identities.json` with the user's handle and identities from `me` in settings
   - `<private_root>/INDEX.md`, the private overlay's own index (same rule as the public `INDEX.md`: every private document gets a line)
3. Ask the self-assessment, at most ten questions: what they build, which tools and languages they use, what they feel shaky on, what they want to get better at. Record the answers in `profile.md`, marked self-reported. Put the "shaky" and "want to get better at" answers in `backlog.md` as the first queue items.
4. Run `grow-my-brain` on one to three of the user's projects listed under `machines.<hostname>.projects`, so scores rest on evidence.
5. Save the first snapshot: `<private_root>/xp/snapshots/<date>.md`, a copy of `profile.md`.
6. Tell the user the promise in two sentences and point them to `knowledge/ai-agents/the-system.md`. Offer `gear-up` on one of the projects just studied.

## Gotchas

- Self-reported answers set the backlog and the starting inventory. They never set a rubric score. Scores come from evidence only; the rubric is `knowledge/ai-agents/rubric/rubric.md`.
- Nothing from `<private_root>/` is ever written into `knowledge/`, `studies/` or `agentkit/`. The check command fails if git tracks anything under `private/`.
- If `machines.<hostname>` has no entry, stop and ask for it. Never guess a path.

## Verify

- `<private_root>/xp/profile.md` exists and its frontmatter has a `rubric_version` matching `knowledge/ai-agents/rubric/rubric.md`.
- `<private_root>/xp/snapshots/` holds today's snapshot.
- `<private_root>/people/identities.json` holds the user's handle.
- `python tools/check.py` passes.
