---
title: <project>
kind: reference
status: current
created: YYYY-MM-DD
updated: YYYY-MM-DD
---

# <project>

Brief for agents building this project's suite. It is not installed anywhere.

## Project

- **Repo:** `<owner>/<repo>`, default branch `<branch>`
- **What it is:** <one sentence>
- **Stack:** <languages, frameworks, database, test tools>
- **Test class:** <S, A or T, per `knowledge/testing/testing-standards-by-project-class.md`>
- **Deployed or local-only:** <which; local-only tools skip the three-tier branch flow>
- **Local path:** set per machine in `config/settings.local.json` under `projects`

## Verify

The command that proves a change works. Say which folder to run it from. A change is not done until this passes.

```
<the exact command>
```

## How work is planned

<Where plans and tasks live: a tracker, a folder in the repo, branch conventions.>

## Tools used on it

<Which agents actually work on this project. A file for a tool nobody uses on it is wasted.>

## Suite

| Kind | Files |
|---|---|
| Instructions | `instructions.md` (installed as `AGENTS.md`), or none |
| Skills | names, or none |
| Agents | names, or none |
| Hooks | names and where each is installed, or none |
| Workflows | names, or none |

## Install notes

<Anything unusual about how this project loads agent files: gitignored folders, files the project maintains itself. A `destinations.json` beside this file overrides the default install folders.>

## Candidates

Ideas not yet built or tested. Move one to the suite table when it is built, or delete it when it is dropped.

- **<Kind>:** <the idea, and the evidence for it>
