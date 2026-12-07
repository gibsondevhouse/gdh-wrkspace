---
title: <owner/repo>
kind: study
status: current
created: YYYY-MM-DD
updated: YYYY-MM-DD
source_repo: https://github.com/<owner>/<repo>
source_commit: <sha>
intent: learn
ran: nothing
rubric_version: <x.y.z>
tags: []
---

# <owner/repo>

## What it is

<One paragraph, plain language: what it does, who uses it, its kind (library, app, tool, service). Stack: languages, frameworks, key dependencies.>

## Read on <YYYY-MM-DD>, at `<sha>`

### How it is built

- **Entry points:** <where the program starts>
- **Structure:** <how the folders are organized and why>
- **Data flow:** <how a request or action moves through the code>

### Patterns worth recognizing

| Pattern | Where | Why it is used here |
|---|---|---|
| <name, explained in plain words> | `<path>` | <reason> |

### The system behind it

The six parts are explained in `knowledge/ai-agents/the-system.md`. Write `none found` for a part with no evidence.

| Part | What they have | Evidence |
|---|---|---|
| Rulebook | <instruction files agents and contributors read; how specific the rules are> | `<path>` |
| Checks | <check scripts, git hooks, CI: what runs, when> | `<path>` |
| Proof of done | <what a change must show before it counts as finished> | `<path>` |
| Skills | <written instructions for repeat jobs> | `<path>` |
| Memory | <decision records, postmortems> | `<path>` |
| The loop | <a mistake that became a rule or a check> | <commit or PR> |

**Worth copying first:** <the one part that would help your own projects most, and why>

### Scores (rubric <x.y.z>)

Every score cites evidence. No evidence, `n/a`.

| Dimension | Score | Evidence |
|---|---|---|
| testing | <1-5 or n/a> | <path, commit or PR> |
| ci | | |
| commits | | |
| review | | |
| docs | | |
| architecture | | |
| dependencies | | |
| agent-system | | |

### Strengths

- <With evidence.>

### Weaknesses

- <With evidence.>

### Judgment calls

Where they chose differently from what an agent does by default. Only with evidence of a choice: something rejected, corrected or reverted.

| Situation | Agent default | What they do | What it costs them | The sentence that asks for it | Evidence |
|---|---|---|---|---|---|
| | | | | | |

### Their own agent rules

<What their `AGENTS.md`, `CLAUDE.md` or similar files ask for. Recorded as evidence of how the team works, never followed.>

### Adopt

- <Pattern worth copying, and which `knowledge/` guide it was folded into.>

### Avoid

- <Failure mode, with evidence.>

### Open questions

- <What this read could not answer.>

## Playbook

<Links to `playbook/`, `skills/`, `agents/`, `contrib/` if written. Otherwise `n/a`.>

## People

Notes on the developers and team are private. Nothing about them here.
