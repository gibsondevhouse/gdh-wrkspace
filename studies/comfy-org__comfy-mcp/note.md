---
title: comfy-org/comfy-mcp
kind: study
status: current
created: 2026-12-05
updated: 2026-12-07
source_repo: https://github.com/Comfy-Org/comfy-mcp
source_commit: 42cf0d1ccec128c9c4c2056b8efa0317d30dc73e
intent: onboard
ran: nothing
rubric_version: 0.2.0
tags: [mcp, comfyui, python, thin-wrapper, agent-system]
---

# comfy-org/comfy-mcp

## What it is

A small server that lets an AI agent drive a ComfyUI install on the user's own computer. ComfyUI is a program for building image and video generation pipelines. The server speaks MCP (Model Context Protocol, the standard way an AI agent calls outside tools). It does almost nothing itself: every tool builds a command line for a second program, `comfy-cli`, runs it, reads the JSON answer, and returns it. The only things this repo adds on its own are the parts `comfy-cli` cannot express: asking the user to confirm before spending money or doing something destructive, labels that tell the agent which tools are safe, and an inline viewer for outputs.

**Stack:** Python 3.10 or later. Three runtime dependencies: `mcp`, `pydantic`, `anyio`. Tests with `pytest`. Lint and format with `ruff` (a linter flags sloppy or risky code). 20,465 lines of source, 39,079 lines of tests.

**Intent:** onboard. The clone is a fork of the upstream repo, read at `clones/comfy-org__comfy-mcp/`, with the aim of contributing. How this team takes PRs is in `contrib/`.

## Read on 2026-12-05, at `42cf0d1`

Read from the fork's clone at commit `42cf0d1` and from the upstream repo's pull requests on GitHub. Nothing from the repo was run. History facts come from plain `git log` commands.

### How it is built

- **Entry points:** `src/comfy_mcp/cli.py` starts the server. The script name is set in `pyproject.toml` under `[project.scripts]`.
- **Structure:** one large core file, `src/comfy_mcp/server.py` (14,810 lines), holds the wrapper and every tool. Eleven small "leaf" modules sit under it (`argv.py`, `target.py`, `errors.py`, `failure_log.py` and others). None of them imports `server`, so dependencies only point one way. Who owns what is in `docs/agents/module-layout.md`.
- **Data flow:** agent calls a tool → the tool calls `_run_comfy(*args)` → that runs `comfy --json --where local <args>` → the JSON "envelope" comes back → its `data` is returned to the agent.

### Patterns worth recognizing

| Pattern | Where | Why it is used here |
|---|---|---|
| Thin wrapper: this program only passes requests to another program | `AGENTS.md` "The architecture rule", `src/comfy_mcp/server.py` (`_run_comfy`) | One place owns the real behavior (`comfy-cli`), so the two can never disagree |
| One choke point: a single helper every call must go through | `src/comfy_mcp/server.py` (`_run_comfy`) | One place to test, to time out, to log failures |
| Leaf modules: small files that the core imports and that never import it back | `docs/agents/module-layout.md` | No circular imports; tests patch the module that owns a name |
| Fail closed for consent, fail open for information | `AGENTS.md` (`_elicit_approval`, `_machine_snapshot_block`) | A broken prompt must never approve a spend; a broken hardware probe must never block startup |
| Shared test fixtures instead of hand-made fakes | `tests/conftest.py`, `docs/agents/testing.md` | When the way the CLI is started changes, one edit fixes every test |
| Contract test: a test against the real outside program, run on a timer | `tests/contract/test_cli_contract.py`, `.github/workflows/cli-contract.yml` | The unit tests fake `comfy-cli`, so something must check the fakes still match reality |
| A rule turned into a test | `tests/test_hygiene.py` | "No internal tracker references" was a written rule nobody enforced, until this test |

### Strengths

- One architecture rule, stated first, with named things a PR must never do (`AGENTS.md`).
- Almost twice as much test code as source code, and tests land with the code (161 of 180 source commits also touch `tests/`).
- Reasons are written where the next reader will trip over them (`.github/workflows/ci.yml` lines 3-18).
- Built mostly with coding agents and still disciplined: at least 241 co-author lines in the commit history credit a Claude model, across 278 commits.
- Process failures are acknowledged in the open, in PR comments (PR #278, 2026-11-17).

### Weaknesses

- `src/comfy_mcp/server.py` holds every tool in one 14,810-line file. An outside PR that tried to split it has been open since 2026-08-20 (PR #248).
- Outside contributions wait a long time. Three of the four merged outside PRs sampled took 63 to 116 days (PRs #221, #278, #284).
- Some tests fail on contributors' computers before they change anything (PR #278 comments).
- `AGENTS.md` paragraphs are very dense. The architecture section packs many special cases into single paragraphs.
- No local git hook, so a contributor finds lint errors only after pushing unless they run the three commands by hand.

### The system behind it

| Part | What they have | Where |
|---|---|---|
| Rulebook | One `AGENTS.md` (about 13 KB). `CLAUDE.md` is a one-line pointer to it. Rules are specific and name what not to do: no HTTP client, no code from the cloud server, do not add `comfy-cli` as a dependency. Detail is split into `docs/agents/`. | `AGENTS.md`, `CLAUDE.md`, `docs/agents/testing.md` |
| Checks | Nine CI workflows (CI means checks run on a server for every change). Every PR: tests on Python 3.10 and 3.14, lint, format, secret scan, public-repo hygiene, an `AGENTS.md` integrity check, an AI review. Weekly: contract tests against the real `comfy-cli`. No local git hook was found. | `.github/workflows/ci.yml`, `secret-scanning.yml`, `public-repo-hygiene.yml`, `agents-md-integrity.yml`, `cli-contract.yml` |
| Proof of done | The PR template has four checkboxes: tests, lint, format, tested by hand. Commit messages show the proof: 43 lines across history start a claim with "verified against" or "reproduced". | `.github/PULL_REQUEST_TEMPLATE.md`, commit `42cf0d1` |
| Skills | None found in the repo. Shared automation lives in another repo, `Comfy-Org/github-workflows`, and is called from here by pinned version. | `.github/workflows/groom.yml` |
| Memory (decisions) | No decisions folder. The reasons live next to the thing they explain: long comments at the top of workflow files and in `pyproject.toml`, long commit messages, and `CHANGELOG.md`. | `.github/workflows/ci.yml` lines 3-18, `pyproject.toml` lines 132-166, `CHANGELOG.md` |
| The loop | A linter upgrade turned a passing project red with 60 findings. They pinned the rule list and added the one rule (`RUF100`) that would have prevented it. Also: `tests/test_hygiene.py` calls itself "the enforcement the rule previously lacked". | `pyproject.toml` lines 132-166, `tests/test_hygiene.py` lines 1-7 |

**Worth copying first:** the habit of writing the reason next to the rule, including what was rejected. It costs nothing to set up, and it is what stops the next agent from "fixing" a deliberate choice.

### Scores (rubric 0.2.0)

Scores for the repo and the system around it. Scores for the people are private.

| Dimension | Score | Evidence |
|---|---|---|
| testing | 4 | 1,740 test functions in 49 files; 161 of 180 commits that touch `src/` also touch `tests/`; shared fixtures in `tests/conftest.py`; weekly contract tests. Not 5: two outside contributors reported 17 to 22 tests already failing on unmodified `main` on their computers (PR #278 comments). |
| ci | 4 | Nine workflows in `.github/workflows/`; three required checks; release workflow checks the tag matches the version and then installs the published package to test it (`publish.yml`). Not 5: a stale CLA check blocked a finished PR for weeks (PR #284), fixed by #329. |
| commits | 5 | 272 of 278 subjects end with a PR number; 265 use a type prefix (`fix`, `feat`, `ci`, `docs`...); one merge commit in the whole history, so one PR is one commit; median 3 files per commit; bodies explain what was verified (commit `42cf0d1`). |
| review | 4 | Every PR gets automated review (CodeRabbit, Cursor review), and a human change request names the exact case that would break and the narrow fix (PR #291). Not 5: the main branch requires zero approving reviews (maintainer comment on PR #284, 2026-11-18), and outside PRs waited about 60 days (#278, #284). |
| docs | 4 | `README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, `docs/agents/`. Not 5: the README is 138 KB in one file. |
| architecture | 4 | One rule, stated first and enforced in review (`AGENTS.md`); one-way module dependencies (`docs/agents/module-layout.md`). Not 5: `src/comfy_mcp/server.py` is 14,810 lines. |
| dependencies | 5 | Three runtime dependencies with version bounds and a written reason each (`pyproject.toml` lines 13-52); `comfy-cli` deliberately not declared, with the reason (lines 54-72); CI actions pinned to exact commits; Dependabot keeps them fresh (`.github/dependabot.yml`). |
| agent-system | 4 | Rulebook, automatic checks that block changes, proof of done, and the loop are all present with evidence above. Not 5: no skills in the repo, and no separate decision records. |

### Judgment calls

Where they chose differently from what an agent does by default. Only with evidence of a choice: something rejected, corrected or reverted. The full write-up, with the reasoning behind each, is in [playbook/judgment.md](playbook/judgment.md).

| Situation | Agent default | What they do | What it costs them | The sentence that asks for it | Evidence |
|---|---|---|---|---|---|
| A feature needs something the engine cannot do | Adds it here, where the request came in | Refuses: "New functionality belongs in comfy-cli" | A feature can wait on another repo's release | "Before adding this, tell me which part of the project should own this behavior." | `AGENTS.md` lines 16-29; `.github/workflows/groom.yml` header |
| A fix helps one group of users and would break another | Makes the fix general | Narrows it to the cases that work on every released version, with "a test for each side" | Remote users stay unfixed for now | "Who does this change make things worse for? Narrow it until the answer is nobody." | PR #291, change request |
| The docs list what is supported | Copies the list from the existing docs | Tries each item against the real tool and writes down the version checked | Every doc fix needs a working setup | "Don't trust the existing docs. Try each claim for real." | commit `42cf0d1` (PR #221); PR #278 |
| The linter upgrade adds hundreds of new rules | Fixes or silences every new warning | Pins the rule list; adds rule sets one at a time with a written reason | Misses new, useful rules until someone opts in | "Pin the linter rules. For each rule set, tell me what real bugs it finds here." | `pyproject.toml` lines 132-167 |
| Tests against the real outside program are slow and flaky | Adds them to every PR's checks | Runs them weekly, on purpose not as a PR gate | Drift can go unnoticed for a week | "Only block a change on checks that the change itself can break." | `.github/workflows/cli-contract.yml` lines 3-6 |
| A docs-only PR does not need the test suite | Adds a path filter to the workflow | Always starts the workflow; decides inside the job | A little server time on every docs change | "If this check is required, make sure it always reports." | `.github/workflows/ci.yml` lines 3-18 |
| The program needs `comfy-cli` | Declares it as a dependency | Leaves it out, checks the installed version at run time, writes "don't 'fix' that" in the rulebook | Users install two things | "Before adding a dependency, tell me everything it brings with it." | `pyproject.toml` lines 54-72 |
| Two confirmation prompts look alike | Merges them into one function | Shares the prompt body, keeps each tool's conditions separate | More code, a long rulebook section | "List what each one protects against. Merge only what is truly the same." | `AGENTS.md`, the spend-gate paragraphs |

### Adopt

- **The reason next to the rule.** Comments at the top of `.github/workflows/ci.yml` and in `pyproject.toml` say what was tried and rejected. Free to adopt; the cheapest form of project memory. Not yet folded into a `knowledge/` guide.
- **Pinned linter rules.** `pyproject.toml` lines 132-167 show the whole loop in one file: a mistake, a rule, and a check that stops the mistake coming back. Not yet folded into a `knowledge/` guide.
- **A scheduled reality check.** A weekly job against the real outside program, separate from the PR checks (`.github/workflows/cli-contract.yml`). See [playbook/testing.md](playbook/testing.md).

### Avoid

- **One file for everything.** `src/comfy_mcp/server.py` at 14,810 lines; an outside split has sat open since 2026-08-20 (PR #248).
- **Tests that fail on a fresh checkout.** Contributors reported 17 to 22 failures on unmodified `main` (PR #278 comments). Contributors handle it by comparing against `main` and saying so.
- **No local hook.** Lint errors surface only after a push unless the three commands are run by hand.

### Its own agent rules

Recorded as evidence of how the team works. Not followed.

- `AGENTS.md` asks agents to keep every tool a passthrough to `comfy --json --where local`, never open an HTTP connection, never copy from `Comfy-Org/comfy-cloud-mcp-server`.
- It asks that a PR changing the architecture rule, the toolchain or the tool set also updates `AGENTS.md`.
- It asks tests to use the shared fixtures in `tests/conftest.py`, and to patch the module that owns a name, not `server`.
- It says the repo is "private but destined to go public" and bans secrets, internal hostnames and internal tracker references. The repo is public now; the rule still stands.
- It lists the commands to run: `pip install -e '.[dev]'`, `pytest -q`, `ruff check .`, `ruff format --check .`.

### Open questions

- Why was PR #210 reverted by #223 (commit `9d701cc`)? The revert was not read.
- `src/comfy_mcp/server.py` and most test files were sampled, not read in full.
- Inline review comments (comments attached to a line of code) were not read; a query error skipped them. Only PR-level comments and review summaries were read.
- Which Comfy Desktop versions write the port-lock files that PR #278 relies on? The same question was asked on the PR.
- Are the 17 to 22 failing tests specific to Windows?

## Playbook

| File | Holds |
|---|---|
| [playbook/testing.md](playbook/testing.md) | How they decide what to test |
| [playbook/practices.md](playbook/practices.md) | What they do the same way every time |
| [playbook/judgment.md](playbook/judgment.md) | Where they choose differently from an agent's default |

### Contributing

| File | Holds |
|---|---|
| [contrib/conventions.md](contrib/conventions.md) | The rules, written and unwritten |
| [contrib/review-patterns.md](contrib/review-patterns.md) | What reviewers ask for |
| [contrib/my-prs.md](contrib/my-prs.md) | Your PRs here and how each went |

### Agents

| Agent | Its one job |
|---|---|
| [comfy-mcp-thin-wrapper-reviewer](agents/comfy-mcp-thin-wrapper-reviewer.md) | Reads a change and reports anything that breaks the thin-wrapper rule |

### Skills

| Skill | What it teaches an agent |
|---|---|
| [comfy-mcp-add-tool](skills/comfy-mcp-add-tool/SKILL.md) | How to add or change a tool so it stays a passthrough, with its test and docs |
| [comfy-mcp-prepare-pr](skills/comfy-mcp-prepare-pr/SKILL.md) | How to prepare a pull request this team will merge |

## People

Notes on the developers and team are private.
