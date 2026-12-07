---
name: grow-my-brain
description: "Studies the user's own projects: scores each on the rubric from its own history, turns patterns that work across them into general skills for their coding agents, checks off backlog items they have applied, and updates their XP profile from evidence in their own commits. USE FOR: 'grow my brain', building skills from my own work, 'what have I learned lately', checking my progress, refreshing my profile. DO NOT USE FOR: other people's repos (use teardown or onboard-dev), installing rules or checks into a project (use gear-up), first-time setup (use setup-brain), writing the growth note itself (use my-dev-xp)."
metadata:
  created: 2026-12-05
  updated: 2026-12-07
  source: skill-mngr
---

# Grow my brain

> **Status: outline.** The steps are the plan. Refine them on the first real run.

Turns the user's own work into general skills, and measures their growth from their own commits.

## Before you start

- Read this computer's projects from `config/settings.local.json`: `machines.<hostname>.projects` (short name, then path). Skip any path that does not exist here.
- `<private_root>` is `machines.<hostname>.private_root` in the same file; when unset, it is this repo's `private/` folder.
- Read `<private_root>/xp/profile.md`, `inventory.md` and `backlog.md`.
- Read `knowledge/ai-agents/rubric/rubric.md`.

## Steps

1. For each project, run the `teardown` steps 2 to 7 in place: `python tools/git_facts.py <project path>` for the facts, then read, find the system, find the judgment calls, score. No clone. The note goes to `<private_root>/projects/<project>/audits/<date>-study.md`, from `templates/study.md` with `intent: mine`. If `<private_root>/projects/<project>/brief.md` is missing, create it from `templates/project-brief.md`. Update the "Parts of the system in place" table in `<private_root>/projects/<project>/progress.md` (from `templates/progress.md` if missing).
2. Look across the projects for what keeps coming up: patterns that work, mistakes that repeat. Read each project's `<private_root>/projects/<project>/friction.md` as well; it is the log of what agents keep getting wrong there.
3. Write skills:
   - Useful in two or more projects: `python tools/new.py skill <name>` scaffolds `agentkit/skills/<name>/` from the template. It must name no project; describe the pattern.
   - Useful in one: `<private_root>/projects/<project>/skills/<name>/SKILL.md`, from `templates/skill/SKILL.md`. `python tools/sync.py push <project> --apply` installs it into that project.
   - Extend an existing skill before adding a second one that covers the same ground. `agentkit/skills/README.md` lists what exists.
4. Check the backlog: for each open item in `<private_root>/xp/backlog.md`, look for evidence in commits since it was added. Mark it done with a link to the commit.
5. Run `my-dev-xp` to update the profile and save a snapshot.
6. Add every new private file to `<private_root>/INDEX.md`.

## Gotchas

- Never change the user's project files. Read only. Installing rules or checks into a project is `gear-up`'s job.
- A skill written from general knowledge comes out generic. Every skill needs evidence from the user's own code or history.
- A general skill that only makes sense with the project's name in it is not general. It goes under `<private_root>/projects/<project>/skills/`.
- The study note of an own project is private because it names the project. Nothing from it goes to `studies/`.

## Verify

- A new `audits/<date>-study.md` exists for each project studied, every score citing evidence or `n/a`.
- `<private_root>/xp/snapshots/<date>.md` exists.
- `python tools/check.py` passes, which also validates any new skill under `agentkit/skills/`.
