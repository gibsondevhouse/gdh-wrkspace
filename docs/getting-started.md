---
title: Getting started
kind: runbook
status: current
created: 2026-12-07
updated: 2026-12-07
---

# Getting started

Ten minutes from clone to your first indexed document and your skills installed.

## You need

- git
- Python 3.9 or later
- Optionally, a coding agent that reads Agent Skills: Claude Code, Codex, Gemini CLI, Cursor, Copilot CLI, OpenCode

## 1. Clone it where it will live

A USB drive works: the workspace is built to travel. A folder in your home directory works too.

```
git clone <this repo> workspace
cd workspace
```

On a drive that records no file ownership (exFAT, FAT32), git needs to be told once that it is safe:

```
git config --global --add safe.directory <full path to the clone>
```

## 2. Prove it is healthy

```
python tools/check.py
```

Everything should pass. If it does not on a fresh clone, that is a bug in the workspace, not in your setup: open an issue.

## 3. Make your settings file

```
cp config/settings.example.json config/settings.local.json
```

Fill in:

| Field | What to put |
|---|---|
| `me.handle` | Your GitHub handle, or any name you go by |
| `me.identities` | Every name and email you have committed under |
| `machines.<hostname>` | One entry per computer. `hostname` prints the name. |
| `machines.<hostname>.private_root` | Optional: where your private `people/`, `projects/`, `xp/` live, if not in this repo's `private/` |
| `machines.<hostname>.skill_targets` | Optional: the folders your agents load user-level skills from on that machine; `sync.py` has a built-in list for the common agents |
| `machines.<hostname>.projects` | Your own projects on that machine: short name, then path |

The file is ignored by git. Each machine has its own entry, so one file travels with the drive.

## 4. Create the private overlay

```
python tools/new.py private
```

That creates `private/people/`, `private/projects/`, `private/xp/` and `private/scratch/` with their READMEs. Git never sees them. If you want them versioned, `git init` inside `private/` and push it somewhere private.

## 5. Write your first document

```
python tools/new.py guide process "Definition of done"
```

That copies `templates/guide.md` to `knowledge/process/definition-of-done.md`, fills the frontmatter, and adds the line to `INDEX.md`. Open it and write.

```
python tools/check.py
```

Still passes. Now it is done.

## 6. Install your skills

Put a skill in `agentkit/skills/<name>/SKILL.md` (start from `_template/`), then:

```
python tools/sync.py status                  # what would change, nothing changes
python tools/sync.py push general --apply    # copy agentkit/ into each agent's folder
```

`sync.py` never deletes, refuses to push a skill that fails the specification, and tells you when an installed copy is newer than the source. If you edited an installed copy by accident, `python tools/sync.py pull general --apply` brings it back. A project of yours gets its own suite under `<private_root>/projects/<name>/` and installs with `push <name>`.

## 7. On the next machine

Plug the drive in or clone again, add that machine's entry under `machines`, and run step 6. Your knowledge, decisions and agent files come with you. Your private overlay comes with the drive, or with its own private repo.

## What to do every week

- When something goes wrong twice, write it down: a rule in `AGENTS.md` for agents, a guide in `knowledge/` for you, a decision record if you chose between approaches.
- Run `python tools/check.py` before every commit. A git hook can do it for you: `cp tools/hooks/pre-commit .git/hooks/pre-commit`.
