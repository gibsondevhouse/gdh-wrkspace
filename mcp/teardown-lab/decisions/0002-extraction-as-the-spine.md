---
title: ADR 0002 — Deterministic candidate mining and evidence-backed extraction as the teardown spine
kind: decision
status: accepted
created: 2026-12-10
updated: 2026-12-10
---

# ADR 0002 — Deterministic candidate mining and evidence-backed extraction as the teardown spine

- **Status:** Accepted
- **Date:** 2026-12-10
- **Scope:** `teardown-lab` (superseding the ad-hoc Phase D extraction flow and [hardening-phase2-plan](../notes/hardening-phase2-plan.md))

## Context

Previously, `pre_scan.py` summarized a repository's structure, hubs, triggers, and git signals, while unit extraction was deferred to Phase D as open-ended LLM search. That forced the model to both *find* and *judge* patterns, making recall depend on which files happened to be opened and losing context from Phases B and C.

## Decision

1. **Make extraction the spine (`mine -> ledger -> score -> pool -> synthesize`):**
   - Add a deterministic `mine` step between `pre_scan.py` and `teardown-plan` across ten extractor families (`rules`, `checks`, `contracts`, `surfaces`, `guards`, `prompts`, `evals`, `scripts`, `decisions`, `absences`), grouping duplicates by `signature_hash`.
   - Prioritize two high-leverage rule miners first: **Rule Provenance** (batched `git blame` + `git log -S` linking failure -> rule -> check) and **Rule-to-Check Map** (mapping each rule to CI, hooks, linters, tests, or `unenforced`).
2. **Capture at point of discovery:** Every read-only subagent and lens returns `CANDIDATES:` rows inline during Phases B and C rather than deferring discovery to Phase D.
3. **Text-in-git durability with derived SQLite FTS5 indexing:**
   - Raw mined rows live in `_sandbox/mine/<slug>/candidates.jsonl` and `rule_check_map.json`.
   - Durable `yield.json`, `run.json`, `evidence.json`, `ledger.jsonl`, and unit manifests live as LF text under `projects/teardown-lab/repos/<slug>/`.
   - Cross-repo synthesis indexes into a rebuildable SQLite + FTS5 pool at `_sandbox/pool.sqlite`.
4. **Ten typed units and a 5-axis scoring gate:** Support `skill`, `agent`, `guard`, `invariant`, `schema`, `eval`, `template`, `playbook`, `memory`, and `workflow` units with explicit `verify` blocks, license/commit pinning, and 0–3 scoring across recurrence, non-defaultness, cost, portability, and testability.
5. **In-place evolution to a portable plugin:** Evolve `projects/teardown-lab/` in place (`core/`, `bin/lab`, `templates/`, `commands/`, `.claude-plugin/`) using Python 3.9+ stdlib only, resolving workspace roots from `--home` or `TEARDOWN_LAB_HOME` rather than hardcoded paths.

## Consequences

- LLM turns shift from open-ended file hunting to judging deterministic candidate inventories and ledger claims.
- `check.py` and `lab stats` can measure candidate yield, citation coverage, and token efficiency across repositories.
- `notes/hardening-phase2-plan.md` is superseded by `notes/extraction-spine-plan.md`.
