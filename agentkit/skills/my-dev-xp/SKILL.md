---
name: my-dev-xp
description: "Keeps the user's developer profile honest and turns every gap into something that closes it: compares a study (or the user's own friction log) against their profile and inventory, writes a growth note (soft spots, what is new to them, strengths confirmed, the parts of the working system they lack, next moves), updates the backlog and inventory and, from their own commits only, their scores; then, when asked, drafts the knowledge guide or agent skill that resolves a backlog item. USE FOR: the last step of teardown, onboard-dev and grow-my-brain; 'how am I doing', 'what should I learn next', 'show my XP', 'what are my soft spots', 'capture what we learned as a guide or a skill', turning repeated friction into docs and skills. DO NOT USE FOR: scoring or studying a repo (use teardown), installing a rule, check or hook into a project (use gear-up), security findings (use security-skill-gap), writing a guide on a topic with no gap behind it (use tell-me-about)."
metadata:
  created: 2026-12-05
  updated: 2026-12-07
  source: skill-mngr
  merged_from:
    - knowledge-skill-gap (shinjuterasu, 2026-12-02)
---

# My dev XP

> **Status: outline.** The steps are the plan. Refine them on the first real run.

Turns every study into a growth note for the user, keeps their profile honest, and closes the loop: a gap that is named goes on the backlog, and a backlog item that is ready becomes a guide in `knowledge/` or a skill in `agentkit/skills/`.

Two modes, one skill, because they share the backlog:

- **Record** (steps 1 to 8): after a study, or on request, find the gaps and write them down.
- **Close** (steps 9 to 12): take one gap and draft what resolves it.

## Before you start

- `<private_root>` is `machines.<hostname>.private_root` in `config/settings.local.json`; when unset, it is this repo's `private/` folder.
- Read `<private_root>/xp/profile.md`, `inventory.md` and `backlog.md`.
- Read the newest note for the repo just studied: `studies/<owner>__<repo>/note.md`, or for an own project `<private_root>/projects/<project>/audits/<date>-study.md`.
- Run alone with no new note: give the user a summary of their profile, their trend since the last snapshot, and their open backlog. Then ask whether they want to close an item (step 9) or stop.

## Steps

### Record

1. **Shore up:** dimensions where the repo outscores the user. For each, find two or three files in the repo that show how it is done.
2. **New to you:** patterns, tools and techniques in the note that are missing from `inventory.md`. Add the judgment calls from the repo's `playbook/judgment.md` that the user's own projects show no sign of.
3. **Already yours:** dimensions where the user outscores the repo.
4. **Their system, and yours:** from the note's "The system behind it" table, list the parts the user's projects do not have yet. The six parts are in `knowledge/ai-agents/the-system.md`.
5. **Next moves:** at most three, each concrete and small enough to finish in one sitting. A part of the system to install in a named project with `gear-up`, a guide or skill to write (step 9), or a thing to try in a named project. When the user's `agent-system` score is 2 or lower, or `n/a`, the first move is always a system part.
6. Write `<private_root>/xp/growth/<date>__<owner>__<repo>.md` from `templates/growth-note.md`. Add its line to `<private_root>/INDEX.md`.
7. Add the next moves to `<private_root>/xp/backlog.md`, skipping any already there. Each item says what resolves it: `knowledge/<topic>/`, a skill, or a project part.
8. Only when the note came from the user's own projects: update the scores in `profile.md` and save `<private_root>/xp/snapshots/<date>.md`.

### Close

9. **Gather the evidence** for the item the user picked (or the top of the queue): the growth note that raised it, `<private_root>/projects/<project>/friction.md` entries, recent `git log` on the project, build, lint or test failures and the workarounds that followed.
10. **Classify the gap**, then propose before writing, unless the user already said to write:
    - **Developer knowledge gap:** a concept, trade-off or platform mechanic the user should understand to avoid the next pitfall. Resolves into a guide: `python tools/new.py guide <topic> "<Title>"` (or `reference`, `runbook`), then hand the writing to `tell-me-about`, which also makes the `.docx` copy when `docs_export` is set. Topic is one of the ten in `knowledge/`.
    - **Agent skill gap:** a repeatable procedure, convention or tool gotcha an agent should follow by itself next time. Useful across projects: `python tools/new.py skill <name>` scaffolds `agentkit/skills/<name>/`. Useful in one project: `<private_root>/projects/<project>/skills/<name>/SKILL.md` from `templates/skill/SKILL.md`, installed with `python tools/sync.py push <project> --apply`.
    - **Project rule or check gap:** the same mistake on one project, twice. That is `gear-up`'s job; hand over.
    - **Security gap:** anything about auth, secrets, headers, input or dependencies. Hand over to `security-skill-gap`.
11. **Draft it.** A guide follows the `tell-me-about` structure (summary, core concepts, how it works, examples from the user's work with the project's name removed, limits and gotchas, quick reference). A skill follows `agentkit/skills/_template/SKILL.md`: `name`, `description` with `USE FOR` and `DO NOT USE FOR`, numbered steps, `## Gotchas`, `## Verify`.
12. **Move the backlog item to Done** with a link to the guide or skill, and fill the "Became" column of the friction entry that raised it.

## Gotchas

- Studying someone else's repo never changes the user's scores. It changes the backlog.
- Plain language. The user may be new to a term; explain it once.
- Three next moves at most. A long list does not get done.
- A guide that needs the project's name to make sense is not knowledge yet. Split it: the pattern goes to `knowledge/`, the instance stays in `<private_root>/projects/<project>/`.
- Extend an existing guide or skill before adding a second one on the same ground. Check `INDEX.md` and `agentkit/skills/README.md` first.
- Nothing from `<private_root>/` is quoted into a public file: no handle, no project name, no host.

## Verify

- The growth note exists and every shore-up item links to a file in the studied repo.
- Every new backlog item names what resolves it; every closed one links to it.
- A new guide has frontmatter and an `INDEX.md` line (`new.py` adds both); a new skill passes the skills check.
- `python tools/check.py` passes.
