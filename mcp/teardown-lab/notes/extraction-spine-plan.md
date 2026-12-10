---
title: Extraction-spine architecture and 4-phase roadmap
kind: reference
status: superseded
created: 2026-12-10
updated: 2026-12-10
---

# Extraction-spine architecture and 4-phase roadmap

> [!NOTE]
> **Superseded (2026-12-10):** This roadmap has been superseded by [ADR 0003 — Universal MCP harvester server, two-sided cards, versioned back-archive, and cross-platform wheel stack](../decisions/0003-mcp-harvester-two-sided-cards-and-versioned-archive.md) and [mcp-harvester-build-plan.md](mcp-harvester-build-plan.md).

Master specification for [ADR 0002](../decisions/0002-extraction-as-the-spine.md), replacing [hardening-phase2-plan](hardening-phase2-plan.md).

## Target metrics (goals to measure against baseline)

- `>= 20` grouped candidates per `1,000` readable source files.
- `>= 70%` of drafted units backed by `>= 2` independent ledger citations.
- `3–5` published units per repository at `<= 8k` extraction tokens.
- `< 10%` duplicate rate after cross-repo synthesis.
- `>= 90%` routing accuracy on the skill eval set.

## Phase 1 — Candidate mining, rule miners, funnel telemetry, and Move 2 (Implemented)

- **Modules (`core/`):** `workspace.py`, `schema.py`, `miners_rules.py`, `extractors.py`, `mine.py`, `yield_stats.py`.
- **CLI (`bin/lab`):** `lab mine <target> [--dry-run] [--json] [--write-yield|--sandbox-only]`, `lab stats [<slug>] [--json]`, `lab doctor [--json]`.
- **Ten extractor families:** `rules`, `checks`, `contracts`, `surfaces`, `guards`, `prompts`, `evals`, `scripts`, `decisions`, `absences` -> `_sandbox/mine/<slug>/candidates.jsonl` grouped by `signature_hash`.
- **Two priority miners:**
  1. *Rule Provenance:* batched `git blame --line-porcelain` + bounded `git log -S` linking rule lines to failure/revert commits (`has_failure_story`).
  2. *Rule-to-Check Map:* maps each rule to CI, hooks, linters, tests, or `unenforced` (`_sandbox/mine/<slug>/rule_check_map.json`), emitting `absences` (`unenforced_rule`) for unguarded strong modal rules.
- **Funnel telemetry:** `repos/<slug>/yield.json` (`candidates_raw`, `candidates_found`, `candidates_kept`, `units_drafted`, `units_passed`, `units_published`, `units_reused`, `tokens_spent`, `hubs_covered`, `hubs_total`, `rule_check_summary`, `license`).
- **Move 2 contracts:** all 6 subagents emit `CANDIDATES:` at discovery; `teardown-plan`, `dissect-repo`, and `extract-skill-agent` wire `lab mine` and `lab stats`.

## Phase 2 — Evidence ledger, typed units, and 5-axis scoring

- **Artifacts:** `repos/<slug>/ledger.jsonl` (`id`, `claim`, `citations: [{path, lines, commit}]`, `lens`, `candidate_ids`), `core/ledger.py`, `core/render.py`, `core/score.py`, `templates/<unit_type>.md`.
- **Typed unit manifest (`unit.json`):** `name`, `type` (10 types: `skill`, `agent`, `guard`, `invariant`, `schema`, `eval`, `template`, `playbook`, `memory`, `workflow`), `version`, `source_repo`, `source_commit`, `license`, `evidence`, `score` (`recurrence`, `non_default`, `cost`, `portability`, `testability` each `0–3` minus pool similarity), `verify` (`command`, `cases`).
- **Structural gate:** `check.py` fails any `teardown.md` / `playbook/*.md` section or drafted unit lacking ledger row citations (requiring `>= 2` independent citations per unit) or missing/incompatible license.

## Phase 3 — Cross-repo SQLite FTS5 pool, synthesis, and routing evals

- **Pool:** `_sandbox/pool.sqlite` (rebuildable from `repos/*/ledger.jsonl`, `candidates.jsonl`, and `unit.json`) with SQLite FTS5 + normalized Jaccard token sets.
- **Synthesis:** `lab synthesize` clusters near-duplicates across `>= 2–3` repositories and drafts generalized candidate units for `gdh-wrkspace/agentkit/`.
- **Verification & evals:** `evals/routing_cases.json` (`>= 20` positive + collision-boundary cases) and `lab eval` enforcing `verify` blocks and routing accuracy.

## Phase 4 — Portable `.claude-plugin/` distribution & optional extras

- **Layout:** `.claude-plugin/{plugin.json,marketplace.json}`, `commands/{teardown,mine,extract,publish,doctor,stats}.md`, `hooks/hooks.json`, `pyproject.toml` (optional `[ast]` tree-sitter extra; core remains zero-dep Python).
- **Multi-client adapters:** generate Codex/Gemini `AGENTS.md` + `.agents/skills` from one source with `generated: true` and content hashes via `sync.py`.
