---
title: Testing strategy: comfy-org/comfy-mcp
kind: reference
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - https://github.com/Comfy-Org/comfy-mcp
source_commit: 42cf0d1ccec128c9c4c2056b8efa0317d30dc73e
tags: []
---

# Testing strategy: Comfy-Org/comfy-mcp

How this team decides what to test and how, read from their tests, their CI and their rules. A test is a small script that runs the code and fails when the result is wrong.

## In one paragraph

The server's whole job is to start another program (`comfy-cli`) with the right arguments and read its answer. So the tests fake that program and check two things exactly: the command line the server built, and what the server did with each possible answer. Because the fakes could drift from the real program, a second, small set of tests runs against the real `comfy-cli` once a week. A third set drives a real ComfyUI and only runs when someone asks for it.

## Kinds of tests

| Kind | What it proves | Where | When it runs |
|---|---|---|---|
| Unit tests: fast tests of one piece, with the outside program faked | The server builds the right command and handles every answer, error and timeout | `tests/test_*.py` (1,740 test functions) | Every PR, on Python 3.10 and 3.14 (`.github/workflows/ci.yml`) |
| Contract tests: tests against the real outside program | The fakes still match what the real `comfy-cli` does | `tests/contract/test_cli_contract.py` | Weekly and on demand (`.github/workflows/cli-contract.yml`). Never on PRs. |
| End-to-end smoke test: one run through the whole thing for real | The tools work against a running ComfyUI | `tests/e2e/test_smoke.py`, `scripts/smoke.sh` | By hand only. It skips itself when ComfyUI is absent. |
| Rule tests: tests that enforce a written rule | Docs and code obey the repo's own rules | `tests/test_hygiene.py`, `tests/test_tool_annotations.py`, `tests/test_freshness_docs.py`, `tests/test_packaging.py` | Every PR |

## What must have a test

| Change | Test they expect | Evidence |
|---|---|---|
| A new or changed tool | Its test in the same PR, in the file for its tool group | `CONTRIBUTING.md` "Adding or changing a tool" |
| A new tool | A row in the pinned safety-label table | `AGENTS.md`, `tests/test_tool_annotations.py` |
| A bug fix | A regression test (a test that fails on the old bug). On both ways the CLI is started, when both are affected. | PR #319 review: "The regression tests across both the run and streaming paths are great" |
| A change that behaves differently in two cases | "A test for each side" | PR #291 change request |
| A fix found by a review bot | A test proving it, in the same push | PR #278 comments, rounds 1 and 2 |

## What they choose not to test

- **The real `comfy-cli` on every PR.** A failure there "means comfy-cli drifted, which no PR to this repo can cause or fix", so gating PRs on it would block unrelated work. (`.github/workflows/cli-contract.yml` lines 3-6)
- **A real ComfyUI in CI.** The end-to-end test is opt-in. (`pyproject.toml` line 122: plain `pytest` deselects `e2e` and `cli_contract`)
- **Unused function arguments.** The linter rule for it found 306 sites and no defects, because the test fakes mirror real function signatures on purpose. (`pyproject.toml` lines 163-166)

## How they keep tests trustworthy

- **One set of shared fakes.** Tests must use the fixtures in `tests/conftest.py`, "never a hand-rolled stub", so a change to how the CLI is started is one edit. (`AGENTS.md` "Tests", `docs/agents/testing.md`)
- **Fakes use the real building blocks.** The fake output pipes are real `asyncio.StreamReader` objects, so buffer limits are still exercised. (`docs/agents/testing.md`)
- **Patch the module that owns the name.** Patching the wrong copy now raises an error instead of silently doing nothing. (`AGENTS.md` "Module layout")
- **Many inputs per test.** 233 uses of `pytest.mark.parametrize`, which runs one test over a table of inputs.
- **Known gap:** contributors report 17 to 22 tests failing on unmodified `main` on their own computers. They handle it by comparing against `main` and saying so. (PR #278 comments, 2026-11-17)

## The gate

Three required checks on `main`: `test (py3.10)`, `test (py3.14)` and `cla-assistant`. Each test job runs `ruff check .`, `ruff format --check .` and `pytest -q`. The workflow always starts, even for a docs-only PR, and decides inside the job whether to run the tests. (`.github/workflows/ci.yml`)

## Use it in your own project

At most three, smallest first.

- **Test what leaves your program.** Ask: "For each place we call an outside program or service, write a test that checks the exact request we send."
- **One shared fake.** Ask: "Put the fake for X in one shared fixture and make every test use it."
- **A scheduled reality check.** Ask: "Add a weekly job that runs a few tests against the real X, separate from the PR checks."
