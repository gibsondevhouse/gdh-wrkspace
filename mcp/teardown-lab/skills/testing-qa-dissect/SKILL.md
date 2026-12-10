---
name: testing-qa-dissect
description: "Deep teardown of a repository's verification strategy covering the unit/integration/E2E pyramid, shared fixtures vs brittle mocks, contract and parity lockfiles, CI continue-on-error traps, 0-test risk classification, and intentional test omissions documented into playbook/testing.md. USE FOR: dissecting how a repo tests and gates quality, auditing CI test reliability, classifying untested modules. DO NOT USE FOR: auditing rulebooks/CLAUDE.md prose (use agent-system-dissect) or running install-time checks (use install-audit)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Testing QA dissect

Reverse-engineers how a repository verifies correctness—mapping what its tests actually prove, where mocks or CI flags hide failures, and which untested areas are intentional tradeoffs vs high-risk gaps.

## When to use

- When dissecting any repository to understand its testing architecture, fixture design, CI gates, and coverage blind spots.
- After cached scan artifacts exist in `_sandbox/scans/<owner>__<repo>/`.

## Inputs and cached scan bootstrap

Before reading source files, load the cached scan outputs from `_sandbox/scans/<owner>__<repo>/`:

1. Read `_sandbox/scans/<owner>__<repo>/skeleton.txt` to locate test directories, fixture/factory helpers, CI workflows, and source modules lacking tests.
2. Read `_sandbox/scans/<owner>__<repo>/hubs.json` to identify high-fan-in core modules and verify whether they have corresponding test suites.
3. Read `_sandbox/scans/<owner>__<repo>/token_map.json` and honor its skip list so snapshot/fixture blobs do not crowd out test logic.
4. Pin `source_commit` via `git -C <stage>/<owner>__<repo> rev-parse HEAD`.

## Steps

### 1. Map the test pyramid and execution tiers

Inventory all test layers and how they run:

- Classify suites by **unit**, **integration** (real DB/filesystem/local server), **E2E/browser**, and **static/property/fuzz** tests.
- Record runner commands, parallelism, environment isolation (ephemeral DBs, temp dirs, testcontainers), and approximate suite boundaries (fast pre-commit vs slow CI-only).

### 2. Audit shared fixtures vs brittle mocks

Inspect how test dependencies and state are constructed:

- **Shared fixtures / builders**: look for deterministic factories, in-memory fakes, and contract-checked test doubles that stay faithful to production types.
- **Brittle mocks**: flag over-mocked tests that stub the unit under test, assert internal call counts instead of observable behavior, or drift from real API/DB shapes.
- Check test cleanup and determinism: global state mutation, fixed ports, wall-clock `sleep()` waits, or network calls in unit tests.

### 3. Check contract, snapshot, and parity lockfiles

Look for cross-boundary verification mechanisms:

- Schema/OpenAPI/GraphQL/CLI parity lockfiles, golden snapshots, and migration round-trip tests.
- Verify whether lockfiles are regenerated deterministically and checked for drift in CI (`--check` / `git diff --exit-code`).

### 4. Hunt CI `continue-on-error` and silent-pass traps

Audit `.github/workflows/` and test runner configs for false green signals:

- Search for `continue-on-error: true`, `|| true`, `allow_failure`, `--passWithNoTests`, `pytest` exit-code `5` ignored, or matrix jobs not marked required.
- Check path-filter triggers (`paths:` / `paths-ignore:`) that skip tests when shared config, schemas, or dependencies change.
- Flag skipped/xfail/disabled tests (`@skip`, `test.skip`, `xit`, `#[ignore]`) without linked issue IDs.

### 5. Classify 0-test modules and intentional omissions

Cross-reference `hubs.json` and `skeleton.txt` against test files to list modules with zero test coverage:

- **High-risk 0-test**: auth, billing, migrations, parsers, concurrency, or high-fan-in hubs with no tests.
- **Low-risk / intentional omissions**: thin UI glue, generated code, or one-off scripts where the team documented or clearly chose another verification path (e.g., typechecker + E2E).

### 6. Record findings and extraction candidates

Write the Testing & QA summary into `repos/<owner>__<repo>/teardown.md` and the full verification analysis into `repos/<owner>__<repo>/playbook/testing.md`:

- Cite `source_commit`, test config paths, CI workflow lines, and 0-test modules.
- Include a test pyramid table (`Tier`, `Runner/Command`, `Isolation Mechanism`, `CI Gate Status`, `Path:Line`).
- Include a CI trap & skip inventory (`Workflow/Test`, `Trap Type: continue-on-error|path-filter|skip`, `Impact`, `Path:Line`).
- Include a 0-test risk table (`Module/Hub`, `Risk: high|medium|low`, `Intentional Omission?`, `Alternative Verification`, `Path`).
- List concrete **skill extraction candidates** and **agent extraction candidates**:
  - Skill candidates: e.g., fixture-factory builder, CI-trap scanner, parity-lockfile verifier.
  - Agent candidates: e.g., 0-test risk classifier, mock-brittleness reviewer.
  - For each candidate, record trigger, scope, and source `file:line` evidence.

## Output structure

Organize `repos/<owner>__<repo>/playbook/testing.md` with these sections:

- `## Test pyramid and execution`: unit, integration, E2E, and static/property tiers with isolation notes.
- `## Fixtures vs mocks`: deterministic builders/fakes vs brittle over-mocked assertions.
- `## Parity lockfiles and CI traps`: schema/snapshot checks, `continue-on-error`, path filters, and unlinked skips.
- `## Zero-test risk classification`: high-risk untested hubs vs intentional omissions with alternative verification.
- `## Extraction candidates`: ranked skills and agents with trigger, scope, and `file:line` citations.

## Gotchas

- High line-coverage percentages can mask brittle mocks that never touch real serialization, SQL, or error paths; always inspect *what* assertions check.
- Do not run untrusted test suites inside `staging/`; if dynamic test execution is needed later, follow `install-audit` in `active-teardown/`.
- Never write teardown notes inside the clone directory.

## Verify

1. `repos/<owner>__<repo>/teardown.md` and `playbook/testing.md` exist, record `source_commit`, and cover the pyramid, fixtures/mocks, parity lockfiles, CI traps, 0-test risk classification, and intentional omissions.
2. Concrete skill and agent extraction candidates are listed with `file:line` citations.
3. Zero personal absolute paths appear in the generated notes.
