---
title: ADR 0004 — Dual-mode LLM judging, trust & citation verification, tiered licensing, and self-contained plugin distribution
kind: decision
status: accepted
created: 2026-12-10
updated: 2026-12-10
---

# ADR 0004 — Dual-mode LLM judging, trust & citation verification, tiered licensing, and self-contained plugin distribution

- **Status:** Accepted
- **Date:** 2026-12-10
- **Scope:** `teardown-lab` (hardening and extending [ADR 0003](0003-mcp-harvester-two-sided-cards-and-versioned-archive.md))

## Context

Initial Phase 1–5 implementation of the MCP harvester exposed several structural gaps between deterministic pattern mining and real-world agent workflows:

1. **Finding vs. Judging:** Deterministic AST/regex miners excel at locating candidate code spans (`file:lines`, signatures, `git` history) without hallucination, but template-filled cards lack human-clear explanations and actionable engineering rules.
2. **Identity stability across commits:** Sequential IDs (`card-<slug>-0001`) shifted whenever earlier candidates changed across commits, breaking Gold Shelf references and delta tracking.
3. **Citation & trust rigor:** Counting multiple line ranges in the same file at the same commit as "independent" citations allowed single-file noise onto the Gold Shelf, and unverified citations risked LLM hallucination.
4. **Read-only search safety:** Auto-rebuilding `_sandbox/pool.sqlite` inside `search_pool` violated `readOnlyHint: true` and triggered unexpected writes or model downloads on cold queries.
5. **License nuances:** Binary `missing` vs. non-missing licensing failed to block `"All rights reserved"` / proprietary notices or distinguish permissive licenses from copyleft (`AGPL-3.0`, `GPL-*`, `LGPL-*`, `MPL-2.0`).
6. **Distribution & plugin scoping:** Root-level `.claude-plugin/` risked exposing internal dissect skills and writing user data into read-only plugin caches; wheel builds needed bundled templates (`core/_bundled_templates`).

## Decision

1. **Dual-Mode LLM Judge (`core/judge.py`):**
   - **Host-Agent MCP Mode:** The MCP server exposes `get_card` (returning `code_excerpt`, `test_excerpt`, provenance, and citations) and `judge_card`, allowing the already-connected host agent to author the Two-Sided Card without extra API keys.
   - **Local Batch Mode (Ollama):** `lab judge` and `xray_repo(..., auto_judge_ollama=True)` support offline judging via a local Ollama server (`http://127.0.0.1:11434`).
   - Deterministic `git show <commit>:<path>` verification remains mandatory regardless of judge mode.

2. **Content-Addressed Card IDs (`card-<12hex>`):**
   - Every candidate and card uses `card_id_for_signature(signature_hash)` (`card-<12hex>`), keeping IDs stable across commits and unifying IDs across `ledger.jsonl`, `archive/cards.jsonl`, `cards/*.json`, `versions.json`, and `pool.sqlite`.

3. **Unified Citation & `git show` Gate (`core/ledger.py`, `core/cards.py`):**
   - `count_independent_citations` requires `>= 2` distinct file paths or distinct non-empty commits (multiple spans in the same file at the same commit count as `1`).
   - `keep_card_to_gold_shelf` verifies every cited path and line range against `git show <source_commit>:<path>` when a git checkout is present, and records `evidence_hash`.

4. **Strictly Read-Only Cold Search (`core/pool.py`, `core/mcp_server.py`):**
   - `search_pool` opens `pool.sqlite` in `?mode=ro` URI mode, never auto-rebuilds, never downloads embedding models on search, and returns `status: "pool_not_built"` when `pool.sqlite` is absent.
   - `search_pool` enforces lexical overlap or cosine `>= 0.62` so out-of-domain queries return `results: []`.

5. **Tiered License Policy (`core/workspace.py`, `core/cards.py`):**
   - **Blocked:** `missing`, `unknown`, `Proprietary`, `"All rights reserved"` — refused at `keep_card`.
   - **Copyleft:** `AGPL-3.0`, `GPL-*`, `LGPL-*`, `MPL-2.0` — blocked when `allow_copyleft=False`, emits explicit `license_warning` + sets `graduation_blocked=True` when `allow_copyleft=True`, and stamps `license` + `## License & Attribution` (`source_repo`, `source_commit`) in exported `SKILL.md`.
   - **Permissive:** `MIT`, `Apache-2.0`, `BSD-*`, `ISC`, `Unlicense`, `0BSD` — allowed with attribution metadata.

6. **9 Canonical MCP Tools (`core/mcp_server.py`):**
   - Read-only (`readOnlyHint: true`): `search_library`, `search_repo_archive`, `list_xrayed_repos`, `get_card`.
   - Mutating (`readOnlyHint: false`): `dismiss_card`, `judge_card`, `xray_repo`, `xray_repo_updates`, `keep_card`.
   - Every handler catches `HarvesterError` subclasses cleanly and returns structured `{"status": "error", "error": ..., "error_type": ...}`.

7. **Self-Contained Wheel & Scoped `./plugin` Distribution:**
   - `pyproject.toml` bundles `templates/` into `core/_bundled_templates` so `uv tool install` / `pip install` works outside any checkout.
   - Distributable plugin assets live in `plugin/` (`.claude-plugin/plugin.json`, `skills/teardown-harvester/SKILL.md` — 1 driver skill, 0 internal agents, `hooks/`, `scripts/launch_mcp.py`).
   - `plugin/scripts/launch_mcp.py` resolves `TEARDOWN_LAB_HOME` to `~/.teardown-lab` when outside a writable checkout so plugin caches remain clean.

## Consequences

- Existing callers and docs must use `card-<12hex>` IDs, the 9-tool MCP surface, and explicit `xray_repo` / `lab pool rebuild` before `search_library`.
- `run_evals` and `lab eval` fail closed (`ok: false`, non-zero exit) whenever accuracy is below threshold (including `0%`), even without `--strict`.
- Legacy dossiers in `repos/` without `versions.json` remain untouched and backward-compatible.
