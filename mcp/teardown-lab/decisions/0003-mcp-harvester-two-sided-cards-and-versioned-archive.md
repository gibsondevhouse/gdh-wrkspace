---
title: ADR 0003 — Universal MCP harvester server, two-sided cards, versioned back-archive, and cross-platform wheel stack
kind: decision
status: accepted
created: 2026-12-10
updated: 2026-12-10
---

# ADR 0003 — Universal MCP harvester server, two-sided cards, versioned back-archive, and cross-platform wheel stack

- **Status:** Accepted
- **Date:** 2026-12-10
- **Scope:** `teardown-lab` (evolving [ADR 0002](0002-extraction-as-the-spine.md) and superseding [extraction-spine-plan](../notes/extraction-spine-plan.md) with [mcp-harvester-build-plan](../notes/mcp-harvester-build-plan.md))

## Context

[ADR 0002](0002-extraction-as-the-spine.md) established deterministic candidate mining (`mine -> ledger -> score -> pool -> synthesize`) as the teardown spine. However, two practical gaps remained:

1. **Client & model portability:** Exposing 21 specialist teardown skills directly into chat contexts overwhelms smaller local or mid-tier models and ties workflows to a single harness.
2. **Non-engineer usability & longitudinal tracking:** Extracted units need to be actionable for non-developer builders without losing technical rigor for coding agents, and repeated X-rays of evolving open-source repositories need commit-pinned versioning and PR delta diffs rather than re-mining from scratch.

## Decision

1. **Universal MCP stdio server + 1 thin driver skill:**
   - Expose a single MCP stdio server (`bin/lab-mcp` backed by `core/mcp_server.py`) with 6 canonical tools (`search_library`, `search_repo_archive`, `list_xrayed_repos`, `xray_repo`, `xray_repo_updates`, `keep_card`) and 1 thin driver skill (`skills/teardown-harvester/SKILL.md`).
   - Keep the 21 specialist dissect skills internal to the pipeline so small chat models never have to route across 21 lenses.

2. **Hybrid autonomy split:**
   - **Auto-allowed (read-only):** `search_library`, `search_repo_archive`, and `list_xrayed_repos` carry `readOnlyHint: true` and execute without confirmation.
   - **Ask-first (mutating):** `xray_repo`, `xray_repo_updates`, and `keep_card` require explicit user confirmation; `keep_card` refuses repositories with `license == "missing"`.

3. **Two-Sided Cards across 10 unit types:**
   - Every harvested card carries a **Plain-English Front** (`title`, `what_it_solves`, `what_breaks_without_it`, `when_to_ask_for_it`, `ask_your_agent_prompt`) for non-engineers and a **Technical Agent Back** across the 10 unit types (`skill`, `agent`, `guard`, `invariant`, `schema`, `eval`, `template`, `playbook`, `memory`, `workflow`) with `>= 2` independent ledger citations, `source_repo`, `source_commit`, `license`, `xrayed_at`, a 5-axis `0–3` score, and a `verify` block.

4. **Gold Shelf + Versioned Back-Archive + PR Delta X-Rays:**
   - Present the Top 3–5 pitch cards per repository; confirmed picks are saved to the **Gold Shelf**.
   - Retain all mined findings in a commit-pinned **Versioned Back-Archive** (`repos/<slug>/versions.json` recording `xray_history`, `source_commit`, `xrayed_at`, `seen_signatures`, `kept_card_ids`, and `dismissed_card_ids`) so older repositories can be queried months later.
   - Support **PR Delta X-Rays** (`old_commit..new_commit` via `mine_delta()`) to inspect only newly added or changed patterns since the last X-ray.

5. **Cross-platform `uv` Python `>=3.10` wheel stack alongside Python 3.9+ stdlib baseline:**
   - Manage the harvester runtime with `uv` and `pyproject.toml` on Python `>=3.10`, bundling `mcp`, `tree-sitter`, `tree-sitter-language-pack`, and `fastembed` (`BAAI/bge-small-en-v1.5`) as prebuilt wheels requiring no C compiler on macOS or Windows.
   - Keep workspace hooks and checkers (`guard_install.py`, `check.py`, `bin/lab`) on Python 3.9+ stdlib so zero-dependency guards remain fast and portable.
   - Preserve text-in-git durability under `repos/<slug>/` while deriving `_sandbox/pool.sqlite` (SQLite FTS5 + `fastembed` vectors with Reciprocal Rank Fusion) via `lab pool rebuild`.

6. **Strict separation of external repos from personal projects:**
   - External repositories live exclusively under `clones/{staging,active-teardown,contributing}/`, and harvested library artifacts live under `projects/teardown-lab/repos/<slug>/`. They are never mixed into the owner's personal project directories.

7. **Deferred Phase 6 integration for `gibstradamus`:**
   - Keep `gibstradamus` untouched as pure chat until v1 of `bin/lab-mcp` is proven across Hermes Agent, Claude Code, Antigravity, and DeepSeek Harness. Phase 6 will wire `gibstradamus` to the same `bin/lab-mcp` stdio server.

## Consequences

- Any MCP-capable client (Hermes Agent, Claude Code, Antigravity, DeepSeek Harness, and later `gibstradamus`) shares one tool surface and one hybrid safety boundary.
- `notes/extraction-spine-plan.md` is superseded by [notes/mcp-harvester-build-plan.md](../notes/mcp-harvester-build-plan.md).
- Repository X-rays become incremental and auditable across commits without inflating context windows or coupling to a single IDE.
