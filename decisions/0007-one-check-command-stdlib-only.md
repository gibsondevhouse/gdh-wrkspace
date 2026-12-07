---
title: One check command, standard-library Python only
kind: decision
status: accepted
created: 2026-12-07
updated: 2026-12-07
---

# One check command, standard-library Python only

## Context

A workspace with rules nobody enforces is a wiki. The older app had learned this: it had one check command and a pre-commit hook that ran it. The older knowledge base had rules in prose ("every document gets an index line") and no enforcement, and documents went unindexed.

The workspace also has to run from a USB drive on a machine where nothing has been installed.

## Decision

`python tools/check.py` runs every check this workspace has: frontmatter present and valid, every document indexed, no personal absolute paths, LF only, no reserved instruction-file names outside the root, skills valid, nothing private tracked by git, no secret-shaped strings. "Done" means it passed on the final state of the files, with its output shown.

`tools/` uses only what ships with Python 3.9+. No `pip install`, no `requirements.txt`, no virtual environment. Tests use `unittest`.

When a rule in `AGENTS.md` can be checked by a script, it is added to `check.py`. When it cannot, it stays prose.

## Rejected

- **A Makefile or npm scripts:** needs `make` or Node on every machine. Python is already there for the engine.
- **A linter from PyPI (markdownlint, yamllint):** one `pip install` away from "it works on my machine". The checks here are small and specific.
- **Pre-commit framework:** same reason. A twelve-line `tools/hooks/pre-commit` that calls `check.py` does the job.

## Consequences

Easier: one command to remember. Rules become checks instead of reminders. A fresh clone is checkable in seconds.

Harder: every check is hand-written. Keep each one small and tested.
