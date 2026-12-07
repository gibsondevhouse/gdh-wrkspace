---
title: Practices: comfy-org/comfy-mcp
kind: reference
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - https://github.com/Comfy-Org/comfy-mcp
source_commit: 42cf0d1ccec128c9c4c2056b8efa0317d30dc73e
tags: []
---

# Best practices: Comfy-Org/comfy-mcp

What this team does the same way every time. Only practices with evidence, and only ones a reasonable person might not do by default.

| # | Practice | Why they do it | How it is enforced | Evidence | Carries over? |
|---|---|---|---|---|---|
| 1 | State the one architecture rule first, with a list of things a change must never do | So every contributor and agent hits it before writing code | Review. "A PR breaking any of these should be rejected." | `AGENTS.md` lines 9-29, `CONTRIBUTING.md` | yes: any project |
| 2 | Write the reason next to the rule, including what was tried before | So nobody "fixes" a deliberate choice | Habit, and review | `.github/workflows/ci.yml` lines 3-18, `pyproject.toml` lines 54-72 and 132-166 | yes: any project |
| 3 | One rulebook file; other agent files only point to it | One place to edit | An `AGENTS.md` integrity check on every PR | `CLAUDE.md`, `.github/workflows/agents-md-integrity.yml` | yes: any project |
| 4 | Keep the rulebook short by moving reference detail to `docs/agents/`, with the hard rule left in the main file | The main file is read every session | Review | `docs/agents/testing.md` lines 1-5 | yes: any project |
| 5 | One PR is one commit on `main`, titled `type(scope): what is now true (#PR)` | History reads as a list of behaviors | Squash merging: 1 merge commit in 278 | `git log` at `42cf0d1` | yes: any project using PRs |
| 6 | Say in the commit what was verified, and how | A claim with its proof can be trusted later | Habit: 43 lines start a claim with "verified against" or "reproduced" | commit `42cf0d1` | yes: any project |
| 7 | Pin the linter's rule list. Add rule sets one at a time, each with a written reason. | A linter release once turned a passing project red with 60 findings | The pinned `select` list, plus `RUF100`, which flags a suppression that suppresses nothing | `pyproject.toml` lines 132-167 | yes: any project with a linter |
| 8 | Every dependency has a version range and a comment saying why | Few dependencies, each one a decision | Review; Dependabot | `pyproject.toml` lines 13-72, `.github/dependabot.yml` | yes: any project |
| 9 | A checker never runs from the code it is checking | A PR could edit the checker and pass | Shared workflows loaded from a pinned commit in another repo | `.github/workflows/public-repo-hygiene.yml` lines 5-10 | only projects with outside contributors |
| 10 | Treat everything written as public: no secrets, no internal hostnames, no internal ticket numbers | The repo was private and planned to go public | Secret scan on every push, hygiene check, `tests/test_hygiene.py` | `AGENTS.md` "Destined-public hygiene", `.github/workflows/secret-scanning.yml` | yes: any project that might be shared |
| 11 | A change to the tools updates `README.md`, `AGENTS.md` and `CHANGELOG.md` in the same PR | Docs that lag behind mislead agents | Review; doc tests such as `tests/test_freshness_docs.py` | `CONTRIBUTING.md`, `CHANGELOG.md` "Unreleased" | yes: any project |
| 12 | A release checks that the tag matches the version, then installs the published package and tests it | Catches a broken upload | `.github/workflows/publish.yml` | `.github/workflows/publish.yml` lines 26-45 and 129-156 | only projects that publish packages |
| 13 | Comments drafted by an agent say so at the top | Readers know who is speaking | Habit | PR #291 comments, 2026-11-23: "Agent-drafted on behalf of..." | yes: any project where agents post |

## Worth copying first

1. **Practice 2, the reason next to the rule.** Free to adopt, and it is the cheapest form of project memory.
2. **Practice 7, the pinned linter rules.** It shows the whole loop in one file: a mistake, a rule, and a check that stops the mistake coming back.

## Specific to them

- Practice 9 and the CLA (Contributor License Agreement, a legal form outside contributors sign) check exist because strangers send code. A solo project does not need them.
- The thin-wrapper rule itself is about this repo's relationship with `comfy-cli`. What carries over is having one such rule, not this one.
- Testing on two Python versions matters for a published library, less for an app you run yourself.
