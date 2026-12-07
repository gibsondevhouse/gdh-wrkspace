---
title: Judgment calls: comfy-org/comfy-mcp
kind: reference
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - https://github.com/Comfy-Org/comfy-mcp
source_commit: 42cf0d1ccec128c9c4c2056b8efa0317d30dc73e
tags: []
---

# Judgment calls: Comfy-Org/comfy-mcp

The experienced team's touch: the places where they chose differently from what a coding agent does when nobody tells it otherwise. Rules say what to do. This file records how they decide.

Each entry has evidence of a real choice: a review comment, a rule that names what not to do, or a design that was replaced. Read at commit `42cf0d1`. Inline review comments were not read, so there are likely more calls than these.

## The feature needs something the engine can't do. Where does the code go?

- **What an agent does by default:** adds it here, where the request came in. For example, a direct HTTP call to ComfyUI.
- **What this team does:** refuses. "New functionality belongs in comfy-cli." A feature that cannot be a `comfy` command needs a change there, "not a workaround here".
- **Why:** if two programs both hold behavior, they drift apart. One owner means one answer.
- **What it costs them:** a feature can wait on another repo's release. Some tools look duplicated, and an automated cleanup agent keeps wanting to merge them.
- **Evidence:** `AGENTS.md` lines 16-29; `.github/workflows/groom.yml` header: the most duplicated-looking passthroughs "are duplicated ON PURPOSE... Close a builder PR that does that."
- **How to ask for it:** "Before adding this, tell me which part of the project should own this behavior. If it isn't the part you're editing, stop and say so."

## A fix helps one group of users and would break another. Ship it?

- **What an agent does by default:** makes the fix general, because general looks cleaner.
- **What this team does:** narrows the fix to the cases that work on every released version today, asks for "a test for each side", and names when the limit can be lifted.
- **Why:** with the general version, users pointing at a remote ComfyUI would have gone from "works, with the local catalog" to an error, and no released `comfy-cli` could fix it.
- **What it costs them:** remote users stay unfixed for now, and there is one more special case to remove later.
- **Evidence:** PR #291, the maintainer's change request.
- **How to ask for it:** "Who does this change make things worse for? Narrow it until the answer is nobody, and add a test for each side."

## The docs list what is supported. Is the list right?

- **What an agent does by default:** copies the list from the existing docs.
- **What this team does:** tries each item against the real tool, writes down which version it was checked against, and says in the doc that the list is a snapshot and how to check for real.
- **Why:** the documented example was the one item that failed. "An agent following the documentation reached for the one alias that fails."
- **What it costs them:** time. Every doc fix needs a working setup of the real tool.
- **Evidence:** commit `42cf0d1` (PR #221); PR #278, where the maintainer asked which app version writes a file the code depends on because they "couldn't find" it in the source.
- **How to ask for it:** "Don't trust the existing docs. Try each claim for real, and write down the version you checked against."

## The linter upgrade adds hundreds of new rules. Take them?

- **What an agent does by default:** fixes or silences every new warning so the build passes.
- **What this team does:** pins the rule list. Adds rule sets one at a time with a written reason. Turns one down by name: unused-argument checks, which reported 306 sites and "finds no defects".
- **Why:** "Widening them is a deliberate decision, not something a linter release should make on our behalf."
- **What it costs them:** they miss new, useful rules until someone opts in on purpose.
- **Evidence:** `pyproject.toml` lines 132-167.
- **How to ask for it:** "Pin the linter rules. For each rule set, tell me what real bugs it finds in this project before turning it on."

## Tests against the real outside program are slow and can fail for outside reasons. Block PRs on them?

- **What an agent does by default:** adds them to the checks every PR must pass. More checks feels safer.
- **What this team does:** runs them weekly, on purpose not as a PR gate.
- **Why:** a failure "means comfy-cli drifted, which no PR to this repo can cause or fix".
- **What it costs them:** drift can go unnoticed for up to a week.
- **Evidence:** `.github/workflows/cli-contract.yml` lines 3-6.
- **How to ask for it:** "Only block a change on checks that the change itself can break. Put the others on a schedule."

## A docs-only PR doesn't need the test suite. Skip the workflow?

- **What an agent does by default:** adds a path filter so the workflow doesn't start for docs changes.
- **What this team does:** always starts the workflow and decides inside the job whether to run the tests.
- **Why:** a required check that never starts never reports, and the PR "blocks permanently". Their earlier design used two workflows with opposite filters and only worked while the filters covered every case.
- **What it costs them:** a little server time on every docs change.
- **Evidence:** `.github/workflows/ci.yml` lines 3-18; `AGENTS.md` "Toolchain".
- **How to ask for it:** "If this check is required, make sure it always reports, even when it has nothing to do."

## The program needs `comfy-cli`. Declare it as a dependency?

- **What an agent does by default:** adds it to the dependency list. Anything else looks like a bug.
- **What this team does:** leaves it out, checks the installed version when the server runs, and writes "don't 'fix' that" in the rulebook.
- **Why:** declaring it would pull about 40 more packages into every install, and users often run a specific build of it.
- **What it costs them:** users install two things, and the first tool call fails until both are there. The README has to explain it.
- **Evidence:** `pyproject.toml` lines 54-72; `AGENTS.md` "Toolchain".
- **How to ask for it:** "Before adding a dependency, tell me everything it brings with it and whether we could check for it when the program runs instead."

## Two confirmation prompts look alike. Share the code?

- **What an agent does by default:** merges them into one general function.
- **What this team does:** shares the body of the prompt, and keeps each tool's conditions separate. "Mirror the engine's contract per tool; never generalize one gate to another."
- **Why:** the prompts guard different dangers: spending money, running third-party code, exposing the computer to the network. The differences "are load-bearing".
- **What it costs them:** more code, and a long section of the rulebook explaining each gate.
- **Evidence:** `AGENTS.md`, the paragraphs on spend gates.
- **How to ask for it:** "These look alike. Before merging them, list what each one protects against. Merge only what is truly the same."

## What they say no to

| Idea | Why not | Evidence |
|---|---|---|
| An HTTP client in the server | `comfy-cli` owns all contact with ComfyUI | `AGENTS.md` lines 21-24 |
| Borrowing code from the cloud version of the server | It solves problems this local, single-user program does not have | `AGENTS.md` lines 25-29 |
| Adding `comfy-cli` to the dependency list | About 40 extra packages; users pin their own build | `pyproject.toml` lines 54-72 |
| A path filter on the PR test workflow | Required checks would never report | `.github/workflows/ci.yml` lines 8-12 |
| The unused-arguments lint rule | 306 reports, no defects | `pyproject.toml` lines 163-166 |
| Hand-made test fakes | One change to how the CLI starts would mean editing every test | `AGENTS.md` "Tests" |
| Contract tests as a PR gate | No PR here can cause or fix that failure | `.github/workflows/cli-contract.yml` lines 3-6 |
| Internal ticket numbers in code or docs | The reader of a public repo cannot open them | `tests/test_hygiene.py` lines 1-7 |
| Reviewing a draft PR, or one with failing CI | CI and bot findings come first, then people | maintainer comments of 2026-10-20 on PRs #248, #278, #284, #291 |

## Patterns in the calls

They ask "who owns this?" before "how do I build this?", and they would rather leave a gap than hold behavior in the wrong place. They narrow a change until it can't hurt anyone on a released version. And they refuse anything that makes a decision for them without being asked: a linter's new defaults, a dependency's extra packages, a cleanup tool's idea of duplication.
