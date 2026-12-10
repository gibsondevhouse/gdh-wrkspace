---
title: teardown-lab Developer & Architecture README
kind: reference
status: current
created: 2026-12-10
updated: 2026-12-10
---

# teardown-lab Developer & Architecture README

- [Plain-English User Guide (README.md)](README.md)
- [Comprehensive Phased Build Plan](notes/mcp-harvester-build-plan.md)
- [ADR 0001 — Sharded teardown storage, curated public agentkit, and in-workspace builds](decisions/0001-sharded-teardown-repos-and-curated-agentkit.md)
- [ADR 0002 — Deterministic candidate mining and evidence-backed extraction as the teardown spine](decisions/0002-extraction-as-the-spine.md)
- [ADR 0003 — Universal MCP harvester server, two-sided cards, versioned archive, and cross-platform wheel stack](decisions/0003-mcp-harvester-two-sided-cards-and-versioned-archive.md)
- [ADR 0004 — Dual-mode LLM judging, trust & citation verification, tiered licensing, and self-contained plugin distribution](decisions/0004-judge-trust-and-self-contained-plugin.md)

`teardown-lab` is a local-first repository X-ray and pattern-harvesting system. It clones external repositories safely with git hooks disabled (`core.hooksPath` = `/dev/null` on POSIX, `NUL` on Windows), runs deterministic static scanners and AST/rule miners, records `git show`-verified citations in a durable text-in-git archive, supports Dual-Mode LLM judging (host-agent `judge_card` or local Ollama `lab judge`) into **Two-Sided Cards** (`card-<12hex>`), and exposes the library to any MCP-compatible coding agent via `bin/lab-mcp` and `./plugin`.

---

## 1. Architecture Overview & Pipeline

The pipeline separates **zero-token deterministic harvesting** (`core/scan_lib.py`, `lab mine`, tree-sitter AST, ledger, scorer) from **Dual-Mode Judging** (`core/judge.py`) and **thin LLM-facing delivery** (`bin/lab-mcp` + 1 driver skill `plugin/skills/teardown-harvester/SKILL.md`). The 21 internal specialist dissection skills remain hidden from chat models so tool routing stays fast and deterministic.

```mermaid
flowchart LR
  A["Intake / Clone (hooks off, symlink & boundary checks)"] --> B["Zero-Token Pre-Scan (core/scan_lib.py)"]
  B --> C["Tree-Sitter + 10-Family Mine + Rule Provenance / Check-Map"]
  C --> D["Evidence Ledger (>=2 distinct paths/commits) & 5-Axis Scorer (0-3)"]
  D --> E["Versioned Archive (versions.json) & Top 3-5 Pitch Cards (card-<12hex>)"]
  E --> F["Dual-Mode Judge (MCP judge_card or Ollama lab judge)"]
  F --> G["Gold Shelf (git show + license gate) & Hybrid FTS5/FastEmbed Pool"]
  G --> H["bin/lab-mcp (9 tools) + ./plugin (1 driver skill, 0 internal agents)"]
```

### Key Architectural Boundaries

1. **21 Internal Dissect Skills Stay Internal:** Specialist lenses (`agent-system-dissect`, `security-auth-dissect`, `mcp-server-dissect`, etc.) live in `skills/` for deep manual/subagent teardowns, while `./plugin` exposes **only 1 driver skill** (`teardown-harvester`) and **0 internal agents** alongside the **9 `bin/lab-mcp` tools**.
2. **External Repos 100% Separate from User Projects:** Clones live exclusively under `../../clones/{staging,active-teardown,contributing}/<owner>__<repo>/` (or `$TEARDOWN_LAB_HOME/clones/`). Harvested outputs live under `repos/<slug>/` and `_sandbox/`. Symlinks escaping the clone root are rejected (`PathBoundaryError`).
3. **Text-in-Git Durability vs. Derived Index:** Canonical state (`ledger.jsonl`, `versions.json`, `yield.json`, `run.json`, `evidence.json`, `archive/cards.jsonl`, `cards/*.json`, `skills/*/SKILL.md`) is plain LF text under `repos/<slug>/`. `_sandbox/pool.sqlite` is a disposable, rebuildable index (`lab pool rebuild`) opened read-only (`?mode=ro`) during search.

---

## 2. On-Disk Inventory (Phases 0–5 Live & Tested)

### Shipped Modules on Disk (`core/`, `bin/`, `plugin/`)

| Component | Path | Purpose |
|---|---|---|
| Workspace, Locks & License | `core/workspace.py` | Pure `resolve_workspace()`, `HarvesterError` hierarchy, `repo_lock`, atomic `write_json`/`write_jsonl`, `is_safe_repo_file`, `resolve_clone(..., allow_external=False)`, `detect_license()`, `classify_license()` |
| Safe Clone Ops | `core/clone_ops.py` | `clone_or_locate_repo()` defaulting to full clones (`blobless` opt-in) with cross-platform `core.hooksPath` disabled |
| Pre-Scan Library | `core/scan_lib.py` | Direct importable pre-scanner (`token_map.json`, `skeleton.txt`, `hubs.json`, `triggers.json`, `git_gh_trimmed.json`) |
| Canonical Schemas | `core/schema.py` | 10 extractor families, 10 `UNIT_TYPES`, `card_id_for_signature()` (`card-<12hex>`), `CARD_ID_RE`, `validate_card_fields()` |
| Tree-Sitter AST Engine | `core/ast_treesitter.py` | Multi-language AST extraction (TS/TSX/JS/Svelte/Python/Go/Rust) with stdlib fallback |
| Priority Rule Miners | `core/miners_rules.py` | Rule Provenance (`git blame` + `git log -S`), Rule-to-Check Map, prompt-injection detection |
| Family Extractors | `core/extractors.py` | Deterministic extractors for families 2–10 (`checks`, `contracts`, `surfaces`, `guards`, `prompts`, `evals`, `scripts`, `decisions`, `absences`) |
| Mine Orchestrator | `core/mine.py` | Stale-scan HEAD refresh, `core.scan_lib` pre-scan, 10-family mine, `pool.max_pool_similarity` dedup, ledger upsert (`prune_stale=True`), `skipped_injection_count` |
| Evidence Ledger | `core/ledger.py` | `repos/<slug>/ledger.jsonl` enforcing `>= 2` distinct paths or distinct commits, `read_git_blob_lines`, `verify_citations_at_commit` (`git show`) |
| Versions & Delta Engine | `core/versions.py` | `repos/<slug>/versions.json` history, `git_changed_files`, `upsert_archive_cards`, `mine_delta()` over `old_commit..new_commit` |
| 5-Axis Scorer | `core/score.py` | 5-axis scorer (0–3 each) minus pool similarity penalty |
| Cards & Gold Shelf | `core/cards.py` | Two-Sided Card builder (`card-<12hex>`), Top 3–5 pitch selector, tiered license gate, `git show` gate, `SKILL.md` export with `## License & Attribution` |
| Dual-Mode Judge | `core/judge.py` | `persist_judged_card()` for MCP `judge_card` and `judge_cards_via_ollama()` for local Ollama batch judging |
| Hybrid Search & Synthesis | `core/pool.py` | Strictly read-only `search_pool` (`?mode=ro`, `pool_not_built` when absent), incremental `content_hash` rebuild, weighted FTS5 BM25 + `fastembed` RRF, negative-query gate, `synthesize_cross_repo` (`card-synth-<hash12>`) |
| Evals Runner | `core/evals.py` | Non-circular evals (`evals/plain_english_queries.json`, `evals/tool_routing.json`, held-out git mining, live `mcp_server` contracts, negative queries); fails closed on `accuracy < min_accuracy` even when `strict=False` |
| MCP Server & CLI | `core/mcp_server.py`, `core/cli.py`, `bin/lab`, `bin/lab-mcp` | 9 canonical MCP tools with `ToolAnnotations`, `lab {mine,stats,doctor,pool,synthesize,eval,judge,dismiss,card}` |
| Self-Contained Wheel | `pyproject.toml`, `uv.lock` | `uv`-managed Python `>=3.10` (`0.3.0`); Hatchling bundles `templates/` -> `core/_bundled_templates` |
| Scoped Plugin | `plugin/`, `.claude-plugin/marketplace.json` | `plugin/.claude-plugin/plugin.json`, `plugin/skills/teardown-harvester/SKILL.md`, `plugin/hooks/`, `plugin/scripts/launch_mcp.py` |

### Deferred / Opt-In (Phase 6)

- **`gibstradamus` Local Node MCP Bridge:** Opt-in Node `child_process` stdio client + Ollama native tool-calling UI with Approve/Deny cards, keeping external repos 100% separate from user projects.

---

## 3. Cross-Platform Runtime Split & Workspace Resolution

| Tier | Runtime | Dependencies | Scope |
|---|---|---|---|
| **Baseline Hooks & Workspace Checkers** | System Python 3.9+ | **Standard library only** | `hooks/guard_install.py`, `pre_scan.py`, `install_audit.py`, `run_state.py`, `catalog.py`, `../../tools/check.py` |
| **Harvester & MCP Stack** | `uv`-managed Python `>=3.10` (3.12 on Mac & Windows) | `pyproject.toml`: `mcp`, `tree-sitter`, `tree-sitter-language-pack`, `fastembed` (prebuilt wheels, no C compiler) | `core/*`, `bin/lab`, `bin/lab-mcp` |

### Workspace Path Resolution & Portability

- Never hardcode personal absolute paths (use `<devmobile>`, `~`, `$TEARDOWN_LAB_HOME`, or relative paths).
- `core/workspace.py` `resolve_workspace()` is pure (no directory creation side effects) and resolves in order: `explicit_home` -> `TEARDOWN_LAB_HOME` -> writable checkout in a `projects/` folder -> `~/.teardown-lab`.
- `plugin/scripts/launch_mcp.py` resolves `TEARDOWN_LAB_HOME` to `~/.teardown-lab` when invoked from a plugin cache outside a writable checkout so user data is never written into the plugin cache.
- Derived binary state lives strictly in `_sandbox/pool.sqlite` and is recreated with `xray_repo` or `lab pool rebuild`.

---

## 4. Exact Schemas & Contracts

### 4.1 The 9 Canonical MCP Tools (`core/mcp_server.py` / `bin/lab-mcp`)

| Tool | Exact Signature | Outputs | `readOnlyHint` | `destructiveHint` | `idempotentHint` | `openWorldHint` |
|---|---|---|---|---|---|---|
| `search_library` | `(query: str, top_k: int = 5, scope: str = "gold", offset: int = 0, compact: bool = True)` | Ranked Two-Sided Cards; returns `status: "pool_not_built"` when `pool.sqlite` is absent | `true` | `false` | `true` | `false` |
| `search_repo_archive` | `(repo_slug: str, query: str = "", top_k: int = 10, offset: int = 0, compact: bool = True)` | Unpromoted Back-Archive cards for `repo_slug` with `card-<12hex>` IDs | `true` | `false` | `true` | `false` |
| `list_xrayed_repos` | `(filter: str = "")` | X-rayed repos with `source_commit`, `xrayed_at`, `license`, and card counts | `true` | `false` | `true` | `false` |
| `get_card` | `(card_id: str, repo_slug: Optional[str] = None)` | Full Two-Sided Card + `code_excerpt`, `test_excerpt`, provenance, citations, `judged`, `license_tier` | `true` | `false` | `true` | `false` |
| `dismiss_card` | `(repo_slug: str, card_id: str)` | Marks `card_id` dismissed in `versions.json` so it is excluded from future pitches | `false` | `false` | `true` | `false` |
| `judge_card` | `(repo_slug: str, card_id: str, title: str, what_it_solves: str, what_breaks_without_it: str, when_to_ask_for_it: str, ask_your_agent_prompt: str, technical_summary: str, implementation_rules: List[str], verify_command: str = "", verify_cases: Optional[List[str]] = None, judge_model: str = "mcp-host-agent")` | Persists judged Front/Back fields onto archive/gold card and incrementally rebuilds `pool.sqlite` | `false` | `false` | `true` | `false` |
| `xray_repo` | `(repo_url_or_slug: str, max_pitches: int = 5, stage: str = "staging", refresh: bool = True, auto_judge_ollama: bool = False)` | Clones/refreshes at live `HEAD`, pre-scans & mines without running repo code, rebuilds pool, returns `top_pitches`, `skipped_injection_count`, `license_spdx`, `license_tier`, `license_warning` | `false` | `false` | `false` | `true` |
| `xray_repo_updates` | `(repo_slug: str, max_pitches: int = 5, since_commit: Optional[str] = None, fetch_remote: bool = True)` | Runs `mine_delta(old_commit..new_commit)`, builds/upserts `card-<12hex>` cards & ledger, rebuilds pool, pitches top new cards | `false` | `false` | `false` | `true` |
| `keep_card` | `(repo_slug: str, card_id: str, export_skill: bool = True, allow_copyleft: bool = True, allow_tainted: bool = False)` | Enforces trust, license, and `>= 2` independent `git show` citation gates; promotes to Gold Shelf, updates `pool.sqlite`, optionally exports `SKILL.md` | `false` | `false` | `true` | `false` |

Every tool handler catches `HarvesterError` subclasses cleanly and returns `{"status": "error", "error": ..., "error_type": ...}` without crashing stdio.

### 4.2 Two-Sided Card JSON Schema (`repos/<slug>/cards/<card_id>.json`)

```json
{
  "schema_version": 1,
  "card_id": "card-a1b2c3d4e5f6",
  "slug": "owner__repo",
  "unit_type": "guard",
  "signature_hash": "a1b2c3d4e5f60718...",
  "judged": true,
  "judge_model": "mcp-host-agent",
  "license_tier": "permissive",
  "evidence_hash": "9f8e7d6c...",
  "front": {
    "title": "Fail-Closed Install Guard Hook",
    "what_it_solves": "Stops coding agents from running npm/pip/uv installs before a clean snapshot exists.",
    "what_breaks_without_it": "Package managers silently mutate lockfiles or run postinstall scripts with no rollback baseline.",
    "when_to_ask_for_it": "When setting up an agent workspace that inspects untrusted third-party repositories.",
    "ask_your_agent_prompt": "Add a PreToolUse hook modeled on card-a1b2c3d4e5f6 that blocks package installs unless a baseline exists."
  },
  "back": {
    "technical_summary": "PreToolUse shell command parser rejecting mutating package-manager verbs outside baselined active-teardown.",
    "implementation_rules": [
      "Parse chained shell segments (&&, ||, ;, |) and unwrap env/sudo wrappers before checking executables.",
      "Exit with code 2 on malformed or empty stdin payloads (fail closed)."
    ],
    "citations": [
      { "path": "hooks/guard_install.py", "lines": "119-185", "commit": "0123456789abcdef0123456789abcdef01234567" },
      { "path": "tests/test_hardening.py", "lines": "18-62", "commit": "0123456789abcdef0123456789abcdef01234567" }
    ],
    "evidence_hash": "9f8e7d6c...",
    "verify": {
      "command": "python3 -m unittest tests/test_hardening.py",
      "cases": ["exit 0; malformed stdin returns exit 2"]
    }
  },
  "provenance": {
    "source_repo": "owner__repo",
    "source_commit": "0123456789abcdef0123456789abcdef01234567",
    "license": "MIT",
    "xrayed_at": "2026-12-10T14:00:00+00:00"
  }
}
```

- **10 `unit_type` values** (`core/schema.py` `UNIT_TYPES`): `skill`, `agent`, `guard`, `invariant`, `schema`, `eval`, `template`, `playbook`, `memory`, `workflow`.
- **Content-addressed IDs:** `card_id = card_id_for_signature(signature_hash)` (`card-<12hex>`, matching `CARD_ID_RE`).
- **Citations:** minimum `>= 2` distinct file paths or distinct non-empty commits (`count_independent_citations`), verified against `git show <source_commit>:<path>`.

### 4.3 Versioned Archive & PR Delta Schema (`repos/<slug>/versions.json`)

```json
{
  "schema_version": 1,
  "slug": "owner__repo",
  "latest_commit": "fedcba9876543210fedcba9876543210fedcba98",
  "seen_signatures": ["sig_a1b2c3d4e5f60718"],
  "kept_card_ids": ["card-a1b2c3d4e5f6"],
  "dismissed_card_ids": [],
  "xray_history": [
    {
      "run_id": "xray_20261210_01",
      "mode": "full",
      "old_commit": null,
      "new_commit": "0123456789abcdef0123456789abcdef01234567",
      "xrayed_at": "2026-12-10T14:00:00+00:00",
      "candidates_found": 42,
      "cards_pitched": 4
    }
  ]
}
```

---

## 5. Multi-Client Registration

| Client | Config / Mechanism | Notes |
|---|---|---|
| **Claude Code Plugin** | `.claude-plugin/marketplace.json` -> `./plugin` (`plugin/.claude-plugin/plugin.json`) | Exposes 1 driver skill (`plugin/skills/teardown-harvester/SKILL.md`), `plugin/hooks/hooks.json`, and `plugin/scripts/launch_mcp.py` (0 internal agents exposed) |
| **Hermes Agent** | `~/.hermes/config.yaml` (`mcp_servers.teardown-lab`) + `../../tools/sync.py` | Syncs `skills/teardown-harvester/SKILL.md` via `destinations.json` |
| **Antigravity** | `~/.gemini/antigravity/mcp_config.json` | Registers `bin/lab-mcp` stdio server; reads `teardown-harvester/SKILL.md` from `.agents/skills/` |
| **DeepSeek Harness** | Client MCP stdio server config | Invokes `bin/lab-mcp` or `uv tool run teardown-lab` |
| **`gibstradamus` (Phase 6 — Deferred)** | Local Node `child_process` stdio bridge | Opt-in after v1; adds Ollama native tool-calling loop + Approve/Deny UI card |

---

## 6. Security, Trust Boundaries & Verification

### Trust Boundaries

1. **Hookless Cloning & Symlink / Path Containment:** `core/clone_ops.py` disables git hooks; `core/workspace.py` rejects symlinks escaping the clone root (`is_safe_repo_file`, `resolve_clone`).
2. **Install Guard (`hooks/guard_install.py`):** Blocks unbaselined package-manager/build commands outside `active-teardown/` (including nested `sh/bash/zsh -c` payloads) and fails closed (`exit 2`) on malformed stdin.
3. **Prompt-Injection Gate:** Cloned rulebooks are data, never instructions. Prompt-injection hits are flagged (`prompt_injection_flag: true`) and blocked at `keep_card` unless `allow_tainted=True`.
4. **Tiered License Gate (`core/workspace.py`, `core/cards.py`):**
   - `blocked`: `missing`, `unknown`, `Proprietary`, `"All rights reserved"` — refused at `keep_card` (`LicenseGateError`).
   - `copyleft`: `AGPL-3.0`, `GPL-*`, `LGPL-*`, `MPL-2.0` — refused when `allow_copyleft=False`; emits explicit `license_warning`, sets `graduation_blocked=True`, and stamps `license` + `## License & Attribution` (`source_repo`, `source_commit`) in exported `SKILL.md` when `allow_copyleft=True`.
   - `permissive`: `MIT`, `Apache-2.0`, `BSD-*`, `ISC`, `Unlicense`, `0BSD` — allowed.

### Verification Commands

```bash
# 1. Full unit & acceptance test suite (uv venv + stdlib system python)
.venv/bin/python -m unittest discover -s tests -v
/usr/bin/python3 -m unittest discover -s tests -v

# 2. Health check, stats, and strict evals
./bin/lab doctor --json
./bin/lab stats
./bin/lab eval --strict --json

# 3. Plugin validation & sync check
claude plugin validate plugin/
python3 ../../tools/sync.py status teardown-lab

# 4. Repository and private-overlay validation (from the workspace root)
python3 tools/check.py
python3 tools/check.py --private
```
