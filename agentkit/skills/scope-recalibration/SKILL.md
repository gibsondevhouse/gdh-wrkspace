---
name: scope-recalibration
description: "Identifies scope creep by comparing the current branch's changes against the original ticket or goal, then walks the user through a 5 to 8 question interview to decide what to keep, defer, split or revert to reach a clean, merge-ready PR. USE FOR: 'this branch drifted', a diff much larger than the ticket, a PR that mixes a feature with unrelated refactors, the first step of self-review when scope is in doubt. DO NOT USE FOR: reconciling a whole project's state across tracker, docs, GitHub and disk (use code-reality), the promote-or-park decision itself (use self-review)."
metadata:
  created: 2026-12-02
  updated: 2026-12-07
  source: shinjuterasu
---

# Scope recalibration

Detect scope creep on the active branch and guide a focused 5 to 8 question decision interview to get back to a clean, merge-ready PR.

## Steps

1. **Gather ground truth and the diff:**
   - Inspect `git status`, `git branch`, `git log -n 10 --oneline`, and `git diff --stat <base>...HEAD` (against `main` or the upstream base).
   - Find the intended goal: the active ticket in your tracker, the project's `AGENTS.md` and plan files, or the user's original request. **If you use Linear:** `get_issue` on the referenced issue gives the acceptance criteria.

2. **Diagnose scope creep:**
   - Group all changed and added files into:
     - **Core scope:** directly required for the target ticket or PR.
     - **Adjacent or opportunistic:** nice-to-have refactors, styling tweaks, or extra features not strictly required.
     - **Out of scope or tangents:** unrelated fixes, premature abstractions, or half-started side quests.
   - Present a concise **scope drift summary** before starting the interview.

3. **Run the 5 to 8 question recalibration interview.** Ask in chat, two to four questions at a time so it stays fast; if your agent has a structured question tool with multiple-choice options, use it. Cover:
   1. **Exact definition of done:** what is the minimum shippable outcome for *this* PR?
   2. **Out-of-scope changes:** for each tangential change found, **revert**, **stash or cherry-pick to a new branch**, or **keep**?
   3. **Half-finished work:** should incomplete helpers, UI or endpoints be stripped out or gated behind a feature flag?
   4. **PR splitting:** should large changes be split into a foundation PR plus a follow-up PR?
   5. **Deferral tracking:** should deferred items be logged as tickets in your tracker so nothing is forgotten?
   6. **Verification bar:** which checks (the project's check command, lint, build, manual QA) must pass before merging?
   7. **Branch and commit hygiene:** squash or clean up messy WIP commits before opening or updating the PR?

4. **Produce the merge-ready action plan:**
   - Summarize the user's decisions into an ordered **PR recovery checklist**:
     - Exact files and commits to revert, split, or keep.
     - Tickets to create or update for deferred scope. **If you use Linear:** `save_issue` creates them; put the PR link in the description.
     - Final verification commands to run before opening or merging the PR.
   - Ask whether the user wants you to execute the cleanup now.

5. **Log the drift.** If the same kind of creep has happened on this project before, add a line to `<private_root>/projects/<project>/friction.md` (`<private_root>` is `machines.<hostname>.private_root` in `config/settings.local.json`, defaulting to this repo's `private/`). Two entries make it a `gear-up` rule.

## Gotchas

- Grouping is a judgment; show the grouping before asking any question, so the user can move a file between groups first.
- Never revert, stash or rewrite history before step 4's explicit yes. Reverts on a shared branch are a push, and a push needs the user's ask.
- A deferred item without a ticket is a forgotten item. Do not let "we'll do it later" end the interview without a ticket or a written line somewhere.
- Keep the interview to eight questions. A longer one is a planning session, not a recalibration.

## Verify

- The recovery checklist names every file in the diff exactly once: keep, split or revert.
- After the cleanup, `git diff --stat <base>...HEAD` lists only core-scope files, and the project's check command passes.
- Every deferred item has a ticket ID or a line in a plan file.
