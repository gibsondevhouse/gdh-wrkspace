---
title: Build plan — teardown-lab full suite and scale foundation
kind: reference
status: superseded
created: 2026-12-10
updated: 2026-12-10
tags: [teardown, build-plan, roadmap, architecture]
---

> [!NOTE]
> Superseded by [ADR 0003](../decisions/0003-mcp-harvester-two-sided-cards-and-versioned-archive.md), [ADR 0004](../decisions/0004-judge-trust-and-self-contained-plugin.md), and [mcp-harvester-build-plan.md](mcp-harvester-build-plan.md).

# Plan: teardown-lab full suite and scale foundation

- **Status:** Completed
- **Created:** 2026-12-10
- **Context:** Implements [ADR 0001](../decisions/0001-sharded-teardown-repos-and-curated-agentkit.md) and [teardown-suite-roadmap.md](teardown-suite-roadmap.md) so `teardown-lab` can handle hundreds of forks on the 1 TB drive with zero-token pre-scanning, selectable phased teardowns, and clean graduation to `gdh-wrkspace`.

---

## 1. Problem statement and scope

- **Core problem:** Currently `teardown-lab` has only the 4 core skills (`clone-intake`, `install-audit`, `dissect-repo`, `extract-skill-agent`) and 4 subagents. It still lacks the Phase 0.5 zero-token pre-scanner/planner, sharded `repos/` validation in `check.py`, a queryable `catalog.json`, agent validation, clone pruning, and the conditional Phase 2/3 domain lenses.
- **In scope:**
  - `check.py` / `wscommon.py` support for sharded `projects/*/repos/<owner>__<repo>/`
  - `catalog.py`, `validate_agent.py`, and `lab_clone.py prune`
  - Phase 0.5 `pre_scan.py` + `teardown-plan` (selectable phased plans + token-saving caches)
  - Phase 2 domain dissection skills + specialist subagents
  - Phase 3 scale/graduation skills (`lineage-compare`, `contrib-onboard-dissect`, `graduate-upstream`)
- **Out of scope (for this build):**
  - Bulk-publishing experimental skills directly into `gdh-wrkspace/agentkit/` (skills prove themselves in `teardown-lab` first, then graduate selectively per ADR 0001)
  - Moving or deleting the 5 legacy clones at `clones/` root without explicit request

---

## 2. Architecture and component flow

```text
clone-intake (staging/)
   │
   ▼  [0 LLM tokens]
pre_scan.py  ──►  _sandbox/scans/<repo>/{token_map.json, skeleton.txt, hubs.json, triggers.json, git_gh_trimmed.json}
   │                   ▲ checks catalog.json for prior studies / shared lineage
   ▼
teardown-plan  ──►  repos/<repo>/plan.md  (user selects phases A / B / C1..Cn / D)
   │
   ├──► [if selected] install-audit (active-teardown/)  ──►  repos/<repo>/install.md  ──►  lab_clone.py prune
   ├──► dissect-repo + selected Phase 2 skills (parallel read-only subagents over cached slices)  ──►  repos/<repo>/teardown.md + playbook/
   └──► extract-skill-agent (dedup vs catalog.json)  ──►  repos/<repo>/{skills/, agents/}  ──►  extraction-reviewer + validate.py + validate_agent.py
                                                                                                   │
                                                                                                   ▼ [when proven]
                                                                                         graduate-upstream ──► gdh-wrkspace
```

---

## 3. Phased implementation roadmap

### Phase 1: Scale foundation, sharded validation, and catalog

- [x] **Task 1.1 — Sharded `repos/` support in `gdh-wrkspace/tools/`:** Update `wscommon.py` (`is_agent_file` for `projects/*/repos/<repo>/{skills,agents,hooks,workflows}/`), `check.py` (`check_private_indexed` recognizing `projects/*/repos/INDEX.md`), and `tests/test_check.py`.
- [x] **Task 1.2 — `catalog.py` (`skills/dissect-repo/scripts/catalog.py`):** Scan `projects/teardown-lab/repos/<owner>__<repo>/` frontmatter and `triggers.json` to regenerate `repos/catalog.json` and `repos/INDEX.md`, plus `catalog.py query` for 0-token stack/pattern/skill lookup.
- [x] **Task 1.3 — `lab_clone.py prune`:** Extend `skills/clone-intake/scripts/lab_clone.py` with `prune <slug> [--stage active-teardown] [--dry-run]` to remove heavy untracked build/dep trees (`node_modules/`, `.venv/`, `.next/`, `dist/`, `target/`) after `install-audit` while keeping `.git` and pinned `HEAD`.
- [x] **Task 1.4 — `validate_agent.py`:** Add stdlib Python 3.9 validator checking `agents/*.md` frontmatter (`name`, `description`, `tools`, `model`, `source_repo`/`source_commit`), least-privilege `tools` rules (reviewers/auditors cannot hold `Edit`/`Write`), and required output sections.
- **Exit criteria:** `python3 ../../../tools/check.py` (including new `test_check.py` cases) and `check.py --private` pass; `catalog.py`, `validate_agent.py`, and `lab_clone.py prune --dry-run` pass smoke tests.

### Phase 2: Pre-teardown scan and selectable planner (Phase 0.5)

- [x] **Task 2.1 — `pre_scan.py` (`skills/teardown-plan/scripts/pre_scan.py`):** Deterministic Python 3.9+ stdlib scanner generating into `clones/_sandbox/scans/<owner>__<repo>/`:
  - `token_map.json` (per-folder/workspace file counts, `bytes/4` token estimates, auto-generated Skip List)
  - `skeleton.txt` (`ast` outline for `.py` + regex outliner for `.ts`/`.tsx`/`.js`/`.svelte`/`.go`: exports, classes, functions, routes, schemas, `@mcp.tool` decorators—no bodies)
  - `hubs.json` (import fan-in ranking for top 15–20 files + entrypoints)
  - `triggers.json` (detected stack flags mapped to Phase 2 skills + early-exit flags like `zero_tests`, `no_rulebook`, `high_install_risk`)
  - `git_gh_trimmed.json` (bot commits stripped; reverts, large deletions, closed-unmerged PRs, and multi-comment threads ranked by signal density)
- [x] **Task 2.2 — `skills/teardown-plan/SKILL.md`:** Reads cached scan summaries (`~2k–5k` tokens) + `catalog.json`, writes `repos/<owner>__<repo>/plan.md` with selectable phases (`A`, `B`, `C1..Cn`, `D`), per-slice token/turn estimates, and Skip List.
- [x] **Task 2.3 — Rewire core skills to `repos/` and cached scans:** Update `install-audit/SKILL.md`, `dissect-repo/SKILL.md`, and `extract-skill-agent/SKILL.md` to read from `_sandbox/scans/` and write into `repos/<owner>__<repo>/` (instead of flat `notes/` + `archive/`), then sync via `sync.py push teardown-lab --apply`.
- **Exit criteria:** Run `pre_scan.py` + `teardown-plan` on one existing clone (e.g., `kanakkholwal__baby-ui`), producing a valid, selectable `repos/kanakkholwal__baby-ui/plan.md` with `check.py --private` and `validate.py` passing.

### Phase 3: High-leverage domain lenses (Batch A — Core, MCP/AI, Security, Testing)

- [x] **Task 3.1:** Author `skills/agent-system-dissect/SKILL.md` (6-part system + historical loop tracer).
- [x] **Task 3.2:** Author `skills/mcp-server-dissect/SKILL.md` + `agents/mcp-protocol-auditor.md` (transports, schemas, thin-wrapper boundary, `ToolAnnotations`, approval gates, test fakes).
- [x] **Task 3.3:** Author `skills/ai-runtime-dissect/SKILL.md` (prompt assembly, injection boundaries, structured output, tool loops, streaming parsers, evals).
- [x] **Task 3.4:** Author `skills/security-auth-dissect/SKILL.md` + `agents/security-boundary-auditor.md` (AuthN/Z, sessions, OAuth linking, redirect/header trust, SQLi/XSS sinks, CSP/CORS).
- [x] **Task 3.5:** Author `skills/testing-qa-dissect/SKILL.md` (test pyramid, fixtures/fakes, contract/parity tests, `continue-on-error` CI traps, intentional omissions).
- **Exit criteria:** All 5 skills pass `validate.py` (0 errors, 0 warnings); both agents pass `validate_agent.py`; `sync.py push teardown-lab --apply` installs cleanly.

### Phase 4: Full-stack, design system, native, and infra lenses (Batch B)

- [x] **Task 4.1 — Frontend:** Author `skills/frontend-arch-dissect/SKILL.md` and `skills/design-system-dissect/SKILL.md`.
- [x] **Task 4.2 — Native shells & Plugins:** Author `skills/desktop-mobile-shell-dissect/SKILL.md` and `skills/plugin-node-dissect/SKILL.md`.
- [x] **Task 4.3 — Backend & Data:** Author `skills/backend-api-dissect/SKILL.md` and `skills/data-storage-dissect/SKILL.md`.
- [x] **Task 4.4 — Supply Chain & Infra:** Author `skills/supply-chain-safety-dissect/SKILL.md` (including `--ignore-scripts` pre-check and optional container/isolated `HOME` wrapper for untrusted installs) and `skills/infra-deploy-dissect/SKILL.md`.
- **Exit criteria:** All 8 skills pass `validate.py` (0 errors, 0 warnings); every trigger in `triggers.json` maps 1-to-1 to a Phase 2 skill; `sync.py push teardown-lab --apply` succeeds.

### Phase 5: Multi-repo scale, dedup, and upstream graduation (Batch C)

- [x] **Task 5.1:** Author `skills/lineage-compare/SKILL.md` (cross-repo diffing across shared lineages via `catalog.json`).
- [x] **Task 5.2:** Author `skills/contrib-onboard-dissect/SKILL.md` (PR/branch conventions, reviewer habits, `prepare-pr` skill in `contributing/`).
- [x] **Task 5.3:** Author `skills/graduate-upstream/SKILL.md` + dedup check in `extract-skill-agent/SKILL.md` (query `catalog.json` + `gdh-wrkspace/agentkit/` before creating overlapping skills, scrub private paths/people, copy to `gdh-wrkspace/studies/` or `agentkit/`, run `gdh-wrkspace/tools/check.py`).
- [x] **Task 5.4 — End-to-end validation run:** Run full flow (`teardown-plan` → selected lenses → `extract-skill-agent` → `catalog.py`) on two real clones (`kanakkholwal__baby-ui` and an MCP/backend repo).
- **Exit criteria:** Two complete sharded dossiers in `repos/`, `repos/catalog.json` populated, all `validate.py` / `validate_agent.py` / `check.py --private` / `check.py` checks green.

### Phase 6: Enforcement hardening, unified 3-memory catalog, and E2E remediation

- [x] **Task 6.1 — Enforcement & runtime hook:** Added `check_agents`, `check_private_agents`, and `check_private_teardown_lab` + unit tests in `gdh-wrkspace/tools/check.py`; installed `hooks/guard_install.py` and `.claude/settings.json` `PreToolUse` `Bash` guard in `clones/.claude/`.
- [x] **Task 6.2 — 3-memory catalog & doc hygiene:** Upgraded `catalog.py` to merge `teardown-lab/repos/`, `gdh-wrkspace/studies/`, and `clones/_sandbox/scans/`; removed `clones/_MANIFEST.md`, rewrote `clones/README.md` and `_sandbox/README.md`, and added per-phase token/turn estimates to `plan.md`.
- [x] **Task 6.3 — Stage migrations & forensic `college-ecosystem` cleanup:** Moved all 5 legacy root clones into `staging/` and `active-teardown/`, captured `bun.lock` + `3,379.64 MB` prune dry-run, wrote `install.md`/`plan.md`/`teardown.md`, restored `bun.lock`, snapshotted baseline, and pruned artifacts.
- [x] **Task 6.4 — `comfy-org__comfy-mcp` E2E verification:** Cloned into `staging/`, ran `pre_scan.py`, moved to `active-teardown/`, executed `install_audit.py run` (`uv venv .venv` + `uv pip install -e .`), wrote `install.md`/`plan.md`/`teardown.md`, and pruned `.venv/` (`24.97 MB`, `1,057` files).
- **Exit criteria:** `catalog.json` indexes all 7 repos across the three memories, `sync.py push teardown-lab --apply` is clean, and `check.py` / `check.py --private` / `validate.py` / `validate_agent.py` pass.

---

## 4. Risks and mitigations

- **Risk:** `gdh-wrkspace` currently has uncommitted in-progress edits (`check.py`, `wscommon.py`, `test_check.py`), so Phase 1 changes there must merge cleanly without breaking those WIP changes.
  - *Mitigation:* Inspect the current diff in `gdh-wrkspace/tools/` before editing Task 1.1 and keep the sharded `repos/` addition minimal and covered by `unittest`.
- **Risk:** Skill trigger collision as the suite grows past 15–20 skills.
  - *Mitigation:* Enforce sharp `USE FOR:` / `DO NOT USE FOR:` boundaries in every `SKILL.md` and route Phase 2 strictly from `triggers.json` + `plan.md` rather than relying on free-form prompt matching.
- **Risk:** exFAT USB drive slowness during large `node_modules` installs or `pre_scan.py` walks.
  - *Mitigation:* `pre_scan.py` prunes `IGNORE_DIRS` during `os.walk` so it never descends into `node_modules`/`.git`, and `lab_clone.py prune` cleans build artifacts post-audit.

---

## 5. Definition of done

- `python3 ../../../tools/check.py` passes (all unit tests green).
- `python3 ../../../tools/check.py --private` passes on `teardown-lab`.
- `validate.py` and `validate_agent.py` report 0 errors across every skill and agent in `teardown-lab`.
- `sync.py push teardown-lab --apply` installs the full suite cleanly into `clones/`.
- Two real clones complete the `teardown-plan` → selective teardown → extraction → `catalog.py` loop cleanly.
