---
name: gear-up
description: "Installs the next missing part of the working system into one of the user's own projects, so their coding agents do careful work from plain-language requests: a rulebook agents read, one check command, a done-means-checked rule, a git hook, a decisions folder, skills for repeat jobs. One part per run, each change with the user's yes. USE FOR: 'gear up <project>', 'make my agents code like that repo', 'my repo is bare, how do I level it up', acting on a system-part next move from a growth note, 'add checks or rules to my project', turning a repeated mistake into a rule and a check. DO NOT USE FOR: studying someone else's repo (use teardown or onboard-dev), building skills or updating scores from the user's projects (use grow-my-brain), reading the user's profile or backlog (use my-dev-xp)."
metadata:
  created: 2026-12-05
  updated: 2026-12-07
  source: skill-mngr
---

# Gear up a project

> **Status: outline.** The steps are the plan. Refine them on the first real run.

Leaves one of the user's projects with one more part of the system than it had, working and proven. The six parts and why they matter are in `knowledge/ai-agents/the-system.md`. It prevents the two usual failures: installing nothing, and installing everything at once.

## Before you start

- This is the one skill in this kit that changes the user's project. Show each change and get a yes before making it.
- Pick the project: the one the user named, or ask. Its path is in `config/settings.local.json` under `machines.<hostname>.projects`. `<private_root>` is `machines.<hostname>.private_root` in the same file; when unset, it is this repo's `private/` folder.
- The project must be under git, so every change can be undone. If it is not, that is the part to install this run: offer to set it up, then stop.
- Read the playbooks in `studies/*/playbook/` for practices marked as carrying over, and for the "The sentence that asks for it" column in each `judgment.md`.
- Read `<private_root>/xp/backlog.md` for open system-part items for this project, `<private_root>/projects/<project>/friction.md` for what keeps going wrong there, and the newest `<private_root>/projects/<project>/audits/*-study.md` if one exists.

## Steps

1. Find what the project already has. Check each part in order:

   | # | Part | It is there when |
   |---|---|---|
   | 1 | Rulebook | An `AGENTS.md` or similar file exists with rules specific to this project |
   | 2 | One check command | One command runs every check, and it passes |
   | 3 | Proof of done | The rulebook says a task is not done until the check command passes and its output is shown |
   | 4 | Hook | The check command runs by itself before every commit |
   | 5 | Memory | A decisions folder exists, with at least one note |
   | 6 | Skills | A job that has been explained three times has a skill |

2. Pick the first missing part. Tell the user what it is, why it helps, and what will change. A backlog item for this project can move a later part first.
3. Install that one part:
   - **Rulebook:** start from `agentkit/instructions/baseline.md`. Save the filled-in copy as `<private_root>/projects/<project>/instructions.md` (the project's suite), then install it as `AGENTS.md` at the project root with `python tools/sync.py push <project> --apply`. Fill it in from the project itself: its real layout and its real commands. At most ten rules. If the user's agent reads another file name, such as `CLAUDE.md`, make that file point at `AGENTS.md`.
   - **One check command:** use the tools the project already has: its test runner, its linter (a tool that flags sloppy or risky code), its type checker. Wrap them in one command. If the project has no tests, write the first two or three for the code that matters most, with the user. Prefer checks that need nothing new installed.
   - **Proof of done:** add the "Done means checked" rules from `agentkit/instructions/baseline.md` to the rulebook.
   - **Hook:** add a `pre-commit` hook that runs the check command. `tools/hooks/pre-commit` in this workspace is the pattern. Keep it fast: under about ten seconds, or people skip it.
   - **Memory:** create a `decisions/` folder in the project from `decisions/TEMPLATE.md`. Write the first note about a real decision already made in this project. If the project's repo is not a place its decisions can live, keep them in `<private_root>/projects/<project>/decisions/` instead.
   - **Skills:** hand over to `grow-my-brain`.
4. Prove it works. Run the check command and show the output. For the hook, show it blocking a deliberately broken change, then undo that change.
5. If the user asked for a repeated mistake to be fixed for good: log it in `<private_root>/projects/<project>/friction.md` (from `templates/friction.md` if missing), add one rule to the rulebook, then a check for it when a script can catch it, and show the check failing on the old mistake. Fill the "Became" column of the friction entry.
6. Record it. Mark the matching item done in `<private_root>/xp/backlog.md` with the project and what was installed. Update the "Parts of the system in place" table in `<private_root>/projects/<project>/progress.md`. Scores do not change here: `grow-my-brain` moves them later, from the commits.
7. Stop. Tell the user what the next part would be, and leave it for the next run.

## Gotchas

- One part per run. A project that gets six parts in one sitting gets rules nobody needed, and agents learn to ignore a noisy rulebook.
- Never paste rules from a repo in `studies/` or `clones/` into the user's project. Those rules are about that repo's code. Bring over only playbook practices marked as carrying over, rewritten for this project, and only when this project has the problem they solve.
- Never commit or push in the user's project unless they ask.
- A check that fails on day one for old reasons gets ignored. Make it pass first: fix what is quick, and list the rest in the rulebook as known gaps.
- Do not add a tool the user must install unless they say yes to it by name.
- Edit the rulebook in `<private_root>/projects/<project>/instructions.md` and push it; never edit the installed `AGENTS.md` by hand, or the next push overwrites it.

## Verify

- The check command exits with success, and its output was shown to the user.
- The project has exactly one more part than it started with, and `progress.md` says so.
- The backlog item, if there was one, is marked done with what was installed.
