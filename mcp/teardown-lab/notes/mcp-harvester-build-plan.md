---
title: Comprehensive phased build plan — MCP codebase harvester, two-sided cards, and hybrid pool
kind: reference
status: current
created: 2026-12-10
updated: 2026-12-10
---

# Comprehensive phased build plan — MCP codebase harvester, two-sided cards, and hybrid pool

Engineer-ready implementation specification for evolving `teardown-lab` from its deterministic Python 3.9+ extraction spine (Phase 0) into a cross-platform (`macOS` + `Windows`) MCP codebase harvester (`lab-mcp`), Two-Sided Card generator, versioned repo back-archive, and hybrid SQLite FTS5 + FastEmbed pool.

- **User Guide:** [README.md](../README.md)
- **Developer & Architecture README:** [DEV_README.md](../DEV_README.md)
- **Prior Baseline:** [ADR 0002](../decisions/0002-extraction-as-the-spine.md), [extraction-spine-plan.md](extraction-spine-plan.md)

---

## 1. Executive Summary & Phase 0 Baseline Inventory

### 1.1 Architecture Shift

`teardown-lab` already mines repositories deterministically without executing untrusted cloned code. This build plan adds five production layers (Phases 1–5) plus one deferred opt-in integration (Phase 6):

```text
clone-intake (staging/) ──► pre_scan.py ──► core/ast_treesitter.py + core/mine.py (10 families)
                                                        │
                                                        ▼
                                            core/ledger.py (>=2 citations) + core/versions.py (old..new delta)
                                                        │
                                                        ▼
                                            core/score.py (5-axis 0-3x5 - similarity) + core/cards.py (Two-Sided + License Gate)
                                                        │
                                  ┌─────────────────────┴─────────────────────┐
                                  ▼                                           ▼
                     repos/<slug>/archive/cards.jsonl            repos/<slug>/cards/*.json + skills/*/SKILL.md
                         (Versioned Back-Archive)                             (Gold Shelf)
                                  └─────────────────────┬─────────────────────┘
                                                        ▼
                                            core/pool.py (_sandbox/pool.sqlite: FTS5 + fastembed RRF)
                                                        │
                                                        ▼
                                            core/mcp_server.py + bin/lab-mcp (6 canonical tools)
                                            + 1 thin driver skill (skills/teardown-harvester/SKILL.md)
```

### 1.2 Runtime & Storage Invariants

1. **Dual-Runtime Split:**
   - **Stdlib Baseline (`Python >= 3.9`):** Workspace hooks (`hooks/guard_install.py`), `pre_scan.py`, `install_audit.py`, `run_state.py`, `catalog.py`, `lab_clone.py`, and `bin/lab` core commands MUST remain runnable with zero third-party packages.
   - **`uv`-Managed Harvester Stack (`Python >= 3.10`, `3.12` target):** `pyproject.toml` + `uv.lock` manage `mcp`, `tree-sitter`, `tree-sitter-language-pack`, and `fastembed` using prebuilt binary wheels on `macOS` (`arm64`/`x86_64`) and `Windows` (`amd64`) — zero C compiler required.
2. **Text-in-Git Durability vs. Derived Index:**
   - Source of truth lives as LF-normalized JSON/JSONL/Markdown under `repos/<slug>/` (`yield.json`, `run.json`, `evidence.json`, `ledger.jsonl`, `versions.json`, `archive/cards.jsonl`, `cards/<card_id>.json`, `skills/<name>/SKILL.md`).
   - `_sandbox/pool.sqlite` is strictly derived and rebuildable at any time via `lab pool rebuild`.
3. **Never Execute Untrusted Clones:**
   - `guard_install.py` blocks unbaselined package-manager execution; `pre_scan.py` and `core/mine.py` read files statically and flag `prompt_injection_flag` on adversarial rulebook lines.
4. **100% Separation of External Repos:**
   - Cloned third-party repos live in `clones/{staging,active-teardown,contributing}/<owner>__<repo>/` and never mix with personal project workspaces.

### 1.3 Phase 0 Baseline Inventory (Shipped & Passing on Disk)

All Phase 0 modules are implemented under `projects/teardown-lab/` and verified by `python3 -m unittest discover -s tests -v` (6 tests passing):

| Component | Path | Current Responsibility |
|---|---|---|
| Workspace & License | `core/workspace.py` | `resolve_workspace()`, `resolve_clone()`, `run_git()`, `detect_license()`, JSON/JSONL LF helpers |
| Canonical Schemas | `core/schema.py` | `EXTRACTOR_FAMILIES` (10), `UNIT_TYPES` (10), `FAMILY_DEFAULT_UNIT`, `compute_signature_hash()`, `group_and_assign_ids()` |
| Priority Rule Miners | `core/miners_rules.py` | `extract_rule_statements()`, `attach_rule_provenance()` (`git blame` + `git log -S`), `attach_rule_enforcement()` |
| Family 2–10 Extractors | `core/extractors.py` | `extract_all_other_families()` (Python `ast` + regex for TS/JS/Go/YAML/TOML/MD) |
| Mine Orchestrator | `core/mine.py` | `mine_repository()` writing `_sandbox/mine/<slug>/` + `repos/<slug>/{yield.json,evidence.json}` |
| Funnel Telemetry | `core/yield_stats.py` | `build_yield_payload()`, `collect_lab_stats()`, `format_stats_table()` |
| CLI Entrypoint | `bin/lab` | `lab mine`, `lab stats`, `lab doctor` |
| Install Guard Hook | `hooks/guard_install.py` | Fail-closed `PreToolUse` hook blocking unbaselined installs |
| Pre-Scan & Run State | `skills/*/scripts/` | `pre_scan.py`, `install_audit.py`, `run_state.py`, `catalog.py`, `lab_clone.py` |
| Existing Tests | `tests/test_hardening.py`, `tests/test_mine_and_stats.py` | 6 unit/integration tests covering install audit, guard hook, pre-scan, 10-family mining, `stats`, `doctor` |

---

## 2. Phase 1 — Cross-Platform Packaging (`pyproject.toml` / `uv`) & `tree-sitter` Multi-Language AST Engine

### 2.1 Deliverables

- `pyproject.toml` and `uv.lock` at `projects/teardown-lab/`
- `core/ast_treesitter.py`
- Integration hook in `core/extractors.py` (prefer `ast_treesitter` when available; fall back cleanly to regex/stdlib `ast`)
- `tests/test_ast_treesitter.py`

### 2.2 `pyproject.toml` Specification

```toml
[project]
name = "teardown-lab"
version = "0.2.0"
description = "Deterministic codebase harvester, two-sided cards, and hybrid MCP trick library"
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
  "mcp>=1.6.0,<2.0.0",
  "tree-sitter>=0.24.0,<0.26.0",
  "tree-sitter-language-pack>=0.7.0,<1.0.0",
  "fastembed>=0.6.0,<1.0.0",
]

[project.optional-dependencies]
dev = [
  "pytest>=8.0.0",
  "ruff>=0.9.0",
]

[project.scripts]
lab = "bin.lab:main"
lab-mcp = "core.mcp_server:main"

[tool.uv]
package = true

[tool.hatch.build.targets.wheel]
packages = ["core", "bin"]
```

Cross-platform bootstrap commands (Mac `arm64`/`x86_64` and Windows `amd64`, zero C compiler):

```bash
uv python install 3.12
uv sync
uv run python -m unittest discover -s tests -v
```

Update `bin/lab doctor` to report `uv`, `tree_sitter`, `fastembed`, and `mcp` availability as optional-when-stdlib or required-when-venv checks.

### 2.3 `core/ast_treesitter.py` Specification

Supported extensions & language IDs via `tree-sitter-language-pack`:

| Extension(s) | Language ID | Target Constructs Extracted |
|---|---|---|
| `.ts` | `typescript` | `z.object` / `v.object` schemas, exported `interface`/`type` contracts, Express/Fastify/Hono routes, `mcp.tool()`, `@ts-expect-error` |
| `.tsx` | `tsx` | React ErrorBoundary / Suspense / hooks / form validation schemas + TSX contracts/surfaces |
| `.js`, `.mjs`, `.cjs` | `javascript` | Route handlers, `mcp.tool()`, guard functions (`timingSafeEqual`, `rateLimit`) |
| `.svelte` | `svelte` | `<script>` blocks (`$props`, `$derived`, `$effect`), `+page.server.ts` / `+server.ts` `load`/`actions` |
| `.py` | `python` | `BaseModel`/`TypedDict` contracts, `@mcp.tool`/`@app.get`/`@router.*` surfaces, `compare_digest`/approval guards, `# noqa`/`# type: ignore` |
| `.go` | `go` | `type ... struct` contracts, `HandleFunc`/`Handle` surfaces, `t.Skip` / table-driven tests (`[]struct`) |
| `.rs` | `rust` | `#[derive(...)]` structs/enums, `#[allow(...)]` suppressions, `axum`/`actix` route attributes, `unwrap()`/`expect()` density |

Public module API:

```python
def is_treesitter_available() -> bool: ...
def supported_languages() -> tuple[str, ...]: ...
def language_for_path(rel_path: str) -> Optional[str]: ...
def parse_source(rel_path: str, source: bytes) -> Optional[object]: ...
def extract_ast_candidates(rel_path: str, text: str) -> List[dict]: ...
```

Key design constraints:
- **Graceful Fallback:** If `tree_sitter` or `tree_sitter_language_pack` is not installed (e.g., stdlib `python3` outside `.venv`), `is_treesitter_available()` returns `False` and `extract_ast_candidates()` returns `[]`, allowing `core/extractors.py` to run its existing Python `ast` + regex extractors unchanged.
- **Line-Accurate Spans:** Every candidate emitted via `make_raw_candidate()` uses `node.start_point[0] + 1` and `node.end_point[0] + 1` (1-indexed), plus `ast_parser: "tree-sitter"` in metadata/tokens so downstream tests can verify AST provenance.
- **Size & Timeout Guard:** Skip files `> 512_000` bytes; parse synchronously in-memory (no subprocesses, no code execution).

### 2.4 Phase 1 Exit Tests (`tests/test_ast_treesitter.py`)

1. `test_multilang_ast_extraction`: Parse synthetic `.ts`, `.tsx`, `.js`, `.svelte`, `.py`, `.go`, `.rs` fixtures; assert `contracts`, `surfaces`, `guards`, and `absences` emit with accurate 1-based line numbers.
2. `test_stdlib_fallback_when_treesitter_missing`: Monkeypatch `is_treesitter_available()` to `False`; verify `lab mine` still passes all 10 families via `core/extractors.py` fallback.
3. `test_uv_sync_cross_platform`: `uv sync --locked` resolves prebuilt wheels on Mac and Windows without invoking a C compiler; `uv run lab doctor --json` reports `tree_sitter: ok`.

---

## 3. Phase 2 — Evidence Ledger, Versioned Repo Archive & PR Delta Engine

### 3.1 Deliverables

- `core/ledger.py` (`repos/<slug>/ledger.jsonl`)
- `core/versions.py` (`repos/<slug>/versions.json` + `mine_delta()`)
- `bin/lab mine <target> --delta [--since <commit>]`
- `tests/test_ledger_and_versions.py`

### 3.2 `core/ledger.py` & `repos/<slug>/ledger.jsonl`

Every durable claim or kept/drafted unit must trace back to verifiable citations in `repos/<slug>/ledger.jsonl` (LF-terminated JSONL, sorted deterministically by `id`).

Record schema:

```json
{
  "schema_version": 1,
  "id": "L-0001",
  "slug": "owner__repo",
  "claim": "All MCP tools declare ToolAnnotations and require approval before destructive writes.",
  "lens": "mcp-server-dissect",
  "candidate_ids": ["c-0003", "c-0011"],
  "signature_hashes": ["sig_a1b2c3d4e5f60718", "sig_9988776655443322"],
  "citations": [
    {"path": "src/server.py", "lines": "61-63", "commit": "abc123def456"},
    {"path": "tests/test_server.py", "lines": "12-18", "commit": "abc123def456"}
  ],
  "created_at": "2026-12-10T14:00:00+00:00"
}
```

Public API & Gate:

```python
def load_ledger(repo_dir: Path) -> List[dict]: ...
def append_or_upsert_ledger(repo_dir: Path, entries: List[dict]) -> Path: ...
def build_ledger_from_candidates(slug: str, source_commit: str, candidates: List[dict]) -> List[dict]: ...
def count_independent_citations(citations: List[dict]) -> int: ...
def verify_ledger_citations(citations: List[dict], min_citations: int = 2) -> Tuple[bool, str]: ...
```

**Independence rule (unified across ledger & Gold Shelf):** Two citations count as independent only when they reference distinct file paths OR distinct non-empty commits (multiple spans in the same file at the same commit count as `1`). `verify_ledger_citations(..., min_citations=2)` fails any unit or card with `< 2` independent citations, and `verify_citations_at_commit()` verifies every path/line range via `git show <source_commit>:<path>`.

### 3.3 `core/versions.py` & `repos/<slug>/versions.json`

Tracks every X-ray snapshot for a repository so users can query historical findings, avoid re-pitching dismissed tricks, and run incremental PR diffs (`old_commit..new_commit`).

`repos/<slug>/versions.json` schema:

```json
{
  "schema_version": 1,
  "slug": "owner__repo",
  "latest_commit": "new_sha_40_hex",
  "latest_xrayed_at": "2026-12-10T14:30:00+00:00",
  "xray_history": [
    {
      "xray_id": "xray-0001",
      "source_commit": "old_sha_40_hex",
      "xrayed_at": "2026-11-01T10:00:00+00:00",
      "mode": "full",
      "candidates_found": 114,
      "new_candidates": 114,
      "kept_count": 3,
      "dismissed_count": 2
    },
    {
      "xray_id": "xray-0002",
      "source_commit": "new_sha_40_hex",
      "base_commit": "old_sha_40_hex",
      "xrayed_at": "2026-12-10T14:30:00+00:00",
      "mode": "delta",
      "changed_files": 12,
      "candidates_found": 9,
      "new_candidates": 4,
      "kept_count": 1,
      "dismissed_count": 0
    }
  ],
  "seen_signatures": ["sig_..."],
  "kept_card_ids": ["card-owner__repo-0001"],
  "dismissed_card_ids": ["card-owner__repo-0004"]
}
```

PR Delta Engine (`mine_delta`):

```python
def mine_delta(
    ws: Workspace,
    target: str,
    *,
    old_commit: Optional[str] = None,
    new_commit: str = "HEAD",
    dry_run: bool = False,
) -> dict: ...
```

Execution flow:
1. Resolve `old_commit` from `versions.json["latest_commit"]` if omitted; resolve `new_commit` via `git rev-parse <new_commit>`.
2. If `old_commit == new_commit`, return `{status: "up_to_date", new_candidates: 0, changed_files: 0}` without mutating state.
3. Run `git diff --name-only --diff-filter=ACMR <old_commit>..<new_commit>` to collect changed relative paths.
4. Run `pre_scan` + `core/mine` scoped to changed files (plus rulebook/CI files if any rulebook changed, so Rule-to-Check Map stays accurate).
5. Filter grouped candidates against `seen_signatures` (and `dismissed_card_ids` when scoring pitches) to isolate genuinely **new** patterns.
6. Write `_sandbox/mine/<slug>/delta_<old8>..<new8>.jsonl` and append a `mode: "delta"` record to `repos/<slug>/versions.json` (`xray_history`, `seen_signatures`, `latest_commit`, `latest_xrayed_at`).

### 3.4 Phase 2 Exit Tests (`tests/test_ledger_and_versions.py`)

1. `test_ledger_requires_two_independent_citations`: Verify `verify_ledger_citations` rejects 0 or 1 citation, rejects duplicate identical `(path, lines)` pairs, and accepts 2 distinct file or non-overlapping span citations.
2. `test_versions_history_and_delta_engine`: Create git repo at `commit_1`, run full X-ray -> `versions.json` has `xray-0001`; add `commit_2` modifying 1 file with a new guard and 1 untouched file; run `mine_delta()` -> only `commit_2` new signatures appear in `new_candidates`, `seen_signatures` is unioned, and `xray-0002` records `base_commit == commit_1`.
3. `test_delta_noop_when_same_commit`: Running `mine_delta()` when `HEAD == latest_commit` returns `up_to_date` and does not duplicate `xray_history`.

---

## 4. Phase 3 — 5-Axis Candidate Scorer, Two-Sided Card Generator & License Gate

### 4.1 Deliverables

- `core/score.py`
- `core/cards.py`
- `templates/<unit_type>.md` for all 10 unit types (`skill`, `agent`, `guard`, `invariant`, `schema`, `eval`, `template`, `playbook`, `memory`, `workflow`)
- `tests/test_score_and_cards.py`

### 4.2 `core/score.py` — 5-Axis Rubric (`0–3` × 5 minus Pool Similarity)

Each candidate/card is scored on 5 orthogonal axes (`0` = absent, `1` = weak, `2` = solid, `3` = exemplary; raw max `15.0`), minus a pool similarity penalty (`0.0–3.0`):

| Axis | Deterministic Signal Inputs |
|---|---|
| `recurrence` (0–3) | `occurrence_count`, number of peer locations, multi-file spread |
| `non_default` (0–3) | `provenance.has_failure_story`, `WHY:`/`SECURITY:`/`TRADEOFF:` comment, non-boilerplate guard/invariant |
| `cost` (0–3) | Hub coverage (`hubs.json`), CI/hook enforcement preventing expensive regressions (`enforcement.status == "enforced"`) |
| `portability` (0–3) | Parameterized/generic pattern vs repo-specific path/brand coupling; clean `unit_type` mapping |
| `testability` (0–3) | Presence of `verify` command/test evidence, `evals` / parametrized tests / `Fake*` harness |

`pool_similarity_penalty` (`0.0–3.0`): computed from max similarity against existing Gold Shelf cards in `_sandbox/pool.sqlite` (or `0.0` if pool is empty/unbuilt):
- `sim >= 0.90` -> penalty `3.0` (near-duplicate)
- `0.75 <= sim < 0.90` -> penalty `1.5`
- `< 0.75` -> penalty `0.0`

`net_score = round(sum(axes.values()) - pool_similarity_penalty, 2)`

### 4.3 `core/cards.py` — Two-Sided Card Schema, Top 3–5 Pitch & License Gate

Every mined finding can be rendered into a **Two-Sided Card** stored in the versioned back-archive (`repos/<slug>/archive/cards.jsonl`, ~100+ cards per repo). The top 3–5 highest-scoring, diverse, non-dismissed cards are pitched to the user; keeping a card promotes it to the Gold Shelf (`repos/<slug>/cards/<card_id>.json` + optional `repos/<slug>/skills/<name>/SKILL.md`).

Two-Sided Card JSON Schema:

```json
{
  "schema_version": 1,
  "card_id": "card-a1b2c3d4e5f6",
  "slug": "acme__spine",
  "unit_type": "guard",
  "signature_hash": "sig_a1b2c3d4e5f60718",
  "front": {
    "title": "Require explicit approval before destructive tool calls",
    "what_it_solves": "Prevents an AI agent from running file-deleting or state-mutating tools without asking you first.",
    "what_breaks_without_it": "A single misunderstood prompt can overwrite files or push changes before you notice.",
    "when_to_ask_for_it": "When your app gives an AI assistant tools that write files, run shell commands, or call paid APIs.",
    "ask_your_agent_prompt": "Add an explicit approval check before any destructive tool call, following the pattern in card-a1b2c3d4e5f6."
  },
  "back": {
    "technical_summary": "Elicitation guard `_elicit_approval()` paired with `ToolAnnotations` and `test_tool_annotations` CI check.",
    "implementation_rules": [
      "Declare readOnlyHint/destructiveHint on every tool.",
      "Gate destructive execution behind explicit user elicitation."
    ],
    "citations": [
      {"path": "src/server.py", "lines": "58-63", "commit": "abc123def456"},
      {"path": "tests/test_server.py", "lines": "85-87", "commit": "abc123def456"}
    ],
    "verify": {
      "command": "pytest -q -k test_tool_annotations",
      "cases": ["destructive tool requires approval", "read-only tool skips prompt"]
    }
  },
  "provenance": {
    "source_repo": "acme__spine",
    "source_commit": "abc123def456",
    "license": "MIT",
    "xrayed_at": "2026-12-10T14:30:00+00:00"
  },
  "score": {
    "recurrence": 2,
    "non_default": 3,
    "cost": 3,
    "portability": 3,
    "testability": 2,
    "pool_similarity_penalty": 0.0,
    "net_score": 13.0
  }
}
```

Key functions in `core/cards.py`:

```python
BLOCKED_LICENSES = frozenset({"missing"})

def check_license_gate(license_id: str) -> Tuple[bool, str]: ...
def build_card_from_candidate(candidate: dict, ledger_citations: List[dict], score_dict: dict, xrayed_at: str) -> dict: ...
def select_top_pitches(cards: List[dict], *, k: int = 5, dismissed_ids: Set[str] = frozenset()) -> List[dict]: ...
def keep_card_to_gold_shelf(ws: Workspace, slug: str, card_id: str, *, export_skill: bool = True) -> dict: ...
def render_unit_markdown(card: dict, templates_dir: Path) -> str: ...
```

**Hard Gates enforced by `keep_card_to_gold_shelf()`:**
1. **Tiered License Gate:** `missing`, `unknown`, `Proprietary`, and `"All rights reserved"` are **blocked** (`LicenseGateError`). Copyleft licenses (`AGPL-3.0`, `GPL-*`, `LGPL-*`, `MPL-2.0`) are blocked when `allow_copyleft=False`, and when `allow_copyleft=True` emit an explicit `license_warning`, set `graduation_blocked=True`, and stamp `license` + `## License & Attribution` (`source_repo`, `source_commit`) in exported `SKILL.md`.
2. **Unified Citation & `git show` Gate:** Requires `>= 2` independent citations (distinct paths or distinct commits) via `count_independent_citations()`, plus `verify_citations_at_commit()` against `git show <source_commit>:<path>`.
3. **Prompt-Injection Gate:** Cards with `prompt_injection_flag=True` are blocked (`TaintedCardError`) unless `allow_tainted=True`.
4. **Top 3–5 Pitch Diversity:** `select_top_pitches()` caps at `k=5` (minimum `3` when available), enforces at most `2` cards per `unit_type` until diversity is exhausted, and excludes `dismissed_card_ids`.
5. **Template Rendering:** `templates/<unit_type>.md` (bundled into `core/_bundled_templates` in the wheel) provides one clean Markdown template per `UNIT_TYPES` value (`skill`, `agent`, `guard`, `invariant`, `schema`, `eval`, `template`, `playbook`, `memory`, `workflow`), with `skill`/`workflow` exporting directly to `repos/<slug>/skills/<kebab-name>/SKILL.md`.

### 4.4 Phase 3 Exit Tests (`tests/test_score_and_cards.py`)

1. `test_five_axis_scoring_and_similarity_penalty`: Verify deterministic `0–3` × 5 scoring and deduction when `pool_similarity_penalty > 0`.
2. `test_license_gate_blocks_missing_license`: Repo with `license == "missing"` can be inspected in `_sandbox/mine/` but `keep_card_to_gold_shelf()` raises `LicenseGateError` and writes nothing to `cards/` or `skills/`.
3. `test_top_pitch_selection_diversity_and_skill_export`: Given 20 archive cards across 6 `unit_type`s and 2 dismissed IDs, `select_top_pitches(k=5)` returns 5 diverse non-dismissed cards; `keep_card_to_gold_shelf()` writes `repos/<slug>/cards/<id>.json`, `repos/<slug>/skills/<name>/SKILL.md`, and updates `versions.json["kept_card_ids"]`.
4. `test_all_10_unit_templates_render`: Render one card of each of the 10 `UNIT_TYPES` through `templates/<unit_type>.md` without missing placeholders.

---

## 5. Phase 4 — Hybrid Search Pool (SQLite FTS5 + `fastembed`) & Cross-Repo Synthesis

### 5.1 Deliverables

- `core/pool.py`
- Derived database `_sandbox/pool.sqlite`
- `bin/lab pool rebuild|search` and `bin/lab synthesize`
- `tests/test_pool_and_synthesize.py`

### 5.2 `_sandbox/pool.sqlite` Schema

```sql
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

-- Gold Shelf kept cards
CREATE VIRTUAL TABLE IF NOT EXISTS cards_fts USING fts5(
  card_id UNINDEXED,
  slug UNINDEXED,
  unit_type,
  title,
  front_text,
  back_text,
  tags,
  tokenize = 'porter unicode61'
);

-- Versioned Back-Archive cards (all ~100+ findings per repo)
CREATE VIRTUAL TABLE IF NOT EXISTS archive_fts USING fts5(
  card_id UNINDEXED,
  slug UNINDEXED,
  source_commit UNINDEXED,
  xrayed_at UNINDEXED,
  unit_type,
  title,
  front_text,
  back_text,
  tokenize = 'porter unicode61'
);

-- Dense embeddings (BAAI/bge-small-en-v1.5, 384-dim float32)
CREATE TABLE IF NOT EXISTS embeddings (
  card_id TEXT NOT NULL,
  scope TEXT NOT NULL,          -- 'gold' | 'archive'
  slug TEXT NOT NULL,
  model TEXT NOT NULL,          -- 'BAAI/bge-small-en-v1.5'
  dim INTEGER NOT NULL,         -- 384
  vector BLOB NOT NULL,
  PRIMARY KEY (card_id, scope)
);

CREATE INDEX IF NOT EXISTS idx_embeddings_scope_slug ON embeddings(scope, slug);
```

### 5.3 Hybrid Retrieval & Reciprocal Rank Fusion (RRF)

`core/pool.py` combines lexical BM25 (`cards_fts` / `archive_fts`) with semantic cosine similarity over `fastembed` `TextEmbedding(model_name="BAAI/bge-small-en-v1.5")`:

0. **Strictly Read-Only Cold Search:** `search_pool()` opens `_sandbox/pool.sqlite` in `?mode=ro` URI mode, never auto-rebuilds, never downloads embedding models on search, and returns `status: "pool_not_built"` when `pool.sqlite` is absent.
1. **FTS5 Pass:** Query `MATCH` using sanitized tokens (`OR`-joined or phrase-aware) with weighted `bm25(cards_fts, 0.0, 0.0, 1.5, 5.0, 2.5, 1.0, 2.0)` ordering -> top `N=25` lexical ranks.
2. **Vector Pass:** Embed query with `BAAI/bge-small-en-v1.5` (cached local model only when `embeddings` has rows), compute cosine similarity (`>= 0.62` gate + lexical overlap gate so out-of-domain queries return `results: []`). `rebuild_pool()` is incremental via `content_hash`.
3. **Reciprocal Rank Fusion (RRF):**
   $$\text{RRF}(d) = \frac{1}{k + r_{\text{fts}}(d)} + \frac{1}{k + r_{\text{vec}}(d)}, \quad k = 60$$
   If `fastembed` is disabled (`--no-embed`) or model cache is unavailable offline, `search_pool()` degrades cleanly to FTS5 BM25 ranking and reports `mode: "fts5_only"` in metadata.

### 5.4 CLI & Cross-Repo Synthesis (`lab pool` & `lab synthesize`)

- `lab pool rebuild [--no-embed] [--json]`: Scans `repos/*/cards/*.json` (Gold Shelf) and `repos/*/archive/cards.jsonl` (Back-Archive), rebuilds `_sandbox/pool.sqlite` atomically via temp file + rename.
- `lab pool search "<query>" [--scope gold|archive|all] [--repo <slug>] [--top 5] [--json]`: Runs hybrid RRF search and prints ranked Two-Sided Cards with `source_commit` and `xrayed_at`.
- `lab synthesize [--min-repos 2] [--min-sim 0.75] [--write] [--json]`:
  - Clusters near-duplicate cards across `>= 2–3` distinct repositories using embedding cosine similarity (`>= 0.75`) + Jaccard token overlap.
  - Emits generalized synthesis proposals (cross-repo pattern, participating `slug`s, combined citations, suggested `gdh-wrkspace/agentkit/` target path) into `repos/_synthesis/proposals.json` when `--write` is passed.

### 5.5 Phase 4 Exit Tests (`tests/test_pool_and_synthesize.py`)

1. `test_pool_rebuild_and_fts5_search`: Populate 2 synthetic repos with Gold Shelf + Back-Archive cards, run `lab pool rebuild --no-embed`, query `search_pool()` -> Gold vs Archive scopes return expected cards.
2. `test_rrf_fusion_with_mock_or_fastembed`: Verify RRF merges lexical + vector rankings deterministically (`k=60`) and matches plain-English queries (e.g., `"stop chat text from flickering"` matching streaming/debounce card).
3. `test_synthesize_clusters_across_two_plus_repos`: Seed identical/near-identical guard pattern in 2 distinct repos; `lab synthesize` emits 1 cross-repo cluster referencing both slugs.

---

## 6. Phase 5 — `lab-mcp` Server, Single `teardown-harvester` Driver Skill, Multi-Client Rollout & Evals

### 6.1 Deliverables

- `core/mcp_server.py` + `bin/lab-mcp`
- `skills/teardown-harvester/SKILL.md`
- `.claude-plugin/plugin.json` (plus `marketplace.json`, `hooks/hooks.json`)
- Multi-client configuration snippets/adapters (Hermes Agent, Claude Code, Antigravity, DeepSeek Harness)
- `evals/plain_english_queries.json`, `evals/tool_routing.json`, and `lab eval` command
- `tests/test_mcp_server.py`

### 6.2 `core/mcp_server.py` & `bin/lab-mcp` — 9 Canonical Tools & Dual-Mode Judge

Transport: `stdio` via `mcp.server.fastmcp.FastMCP("teardown-lab")`, invoked via `bin/lab-mcp` or `plugin/scripts/launch_mcp.py`.

| # | Tool Name | `readOnlyHint` | `destructiveHint` | `idempotentHint` | `openWorldHint` | Key Inputs | Key Outputs |
|---|---|---|---|---|---|---|---|
| 1 | `search_library` | `true` | `false` | `true` | `false` | `query`, `top_k=5`, `scope="gold"`, `offset=0`, `compact=True` | Ranked Two-Sided Cards; `status: "pool_not_built"` when absent |
| 2 | `search_repo_archive` | `true` | `false` | `true` | `false` | `repo_slug`, `query=""`, `top_k=10`, `offset=0`, `compact=True` | Ranked Back-Archive cards (`card-<12hex>`) |
| 3 | `list_xrayed_repos` | `true` | `false` | `true` | `false` | `filter=""` | X-rayed repos with `source_commit`, `xrayed_at`, `license`, counts |
| 4 | `get_card` | `true` | `false` | `true` | `false` | `card_id`, `repo_slug=None` | Full Two-Sided Card + `code_excerpt`, `test_excerpt`, citations, `judged`, `license_tier` |
| 5 | `dismiss_card` | `false` | `false` | `true` | `false` | `repo_slug`, `card_id` | Marks `card_id` dismissed in `versions.json` |
| 6 | `judge_card` | `false` | `false` | `true` | `false` | `repo_slug`, `card_id`, Front/Back fields, `judge_model="mcp-host-agent"` | Persists judged Front/Back & incrementally rebuilds `pool.sqlite` |
| 7 | `xray_repo` | `false` | `false` | `false` | `true` | `repo_url_or_slug`, `max_pitches=5`, `stage="staging"`, `refresh=True`, `auto_judge_ollama=False` | Clones/refreshes at live `HEAD`, pre-scans/mines, rebuilds pool, pitches top cards |
| 8 | `xray_repo_updates` | `false` | `false` | `false` | `true` | `repo_slug`, `max_pitches=5`, `since_commit=None`, `fetch_remote=True` | Runs `mine_delta(old..HEAD)`, upserts cards & ledger, rebuilds pool |
| 9 | `keep_card` | `false` | `false` | `true` | `false` | `repo_slug`, `card_id`, `export_skill=True`, `allow_copyleft=True`, `allow_tainted=False` | Enforces license + `>=2` `git show` citations, promotes to Gold Shelf & exports `SKILL.md` |

Design rules:
- Every tool handler catches `HarvesterError` subclasses cleanly and returns structured `{"status": "error", "error": ..., "error_type": ...}`.
- `xray_repo` and `xray_repo_updates` never execute cloned repo code (`guard_install.py` + `core/scan_lib.py` + `core/mine.py` only) and return `skipped_injection_count` alongside `license_spdx`, `license_tier`, and `license_warning`.
- **Dual-Mode Judge (`core/judge.py`):** Host agents call `get_card` -> `judge_card` with zero extra API keys, or headless users run `lab judge` / `xray_repo(..., auto_judge_ollama=True)` via local Ollama.

### 6.3 Single User-Facing Driver Skill (`skills/teardown-harvester/SKILL.md`)

- **Why 1 skill instead of 21:** Exposing all 21 internal `dissect-*` skills to chat models causes severe tool/skill routing confusion. Only `skills/teardown-harvester/SKILL.md` is registered for general chat clients; the 21 `*-dissect` skills remain internal to `clones/` deep teardowns.
- **Role of `teardown-harvester`:**
  - Maps plain-English user requests ("find a trick for X", "X-ray this repo", "what's new in repo Y?", "keep card #2") directly to the 9 `lab-mcp` tools.
  - Enforces the hybrid autonomy contract: auto-run `search_library`, `search_repo_archive`, `list_xrayed_repos`, `get_card`; ask confirmation before `xray_repo`, `xray_repo_updates`, `judge_card`, `dismiss_card`, `keep_card`.
  - Instructs the host agent to inspect `get_card` excerpts and call `judge_card` before presenting or keeping cards.

### 6.4 Scoped `./plugin` Distribution & Multi-Client Rollout

1. **`plugin/.claude-plugin/plugin.json` & `.claude-plugin/marketplace.json`:** Declares plugin metadata (`0.3.0`), `mcpServers.teardown-lab` (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/launch_mcp.py"`), `skills: "./skills/"` (1 driver skill, 0 internal agents), and `hooks: "./hooks/hooks.json"`. `launch_mcp.py` resolves `TEARDOWN_LAB_HOME` to `~/.teardown-lab` when outside a writable checkout so plugin caches never store user data.
2. **Claude Code (`.mcp.json`):** Registers `teardown-lab` stdio server pointing to `uv --directory <teardown-lab> run lab-mcp`.
3. **Hermes Agent (`~/.hermes/config.yaml` + `sync.py`):** Adds `mcp_servers.teardown_lab` stdio entry and syncs `skills/teardown-harvester/SKILL.md` to Hermes skills dir.
4. **Antigravity (`~/.gemini/antigravity/mcp_config.json`):** Registers `teardown-lab` stdio server under `mcpServers`.
5. **DeepSeek Harness:** Registers `teardown-lab` stdio server in harness MCP config and loads `teardown-harvester/SKILL.md` as the single harvesting skill.

### 6.5 Evals (`evals/plain_english_queries.json` & `evals/tool_routing.json`)

- **`evals/plain_english_queries.json` (`>= 10` cases):** Maps everyday non-developer queries (e.g., *"stop streaming chat text from flickering"*, *"make sure my AI asks before deleting files"*) to expected Gold/Archive card IDs or tags; measures Recall@5 (`>= 90%`).
- **`evals/tool_routing.json` (`>= 20` cases):** Positive + negative-boundary cases testing all 6 `lab-mcp` tools (e.g., *"check what we already saved for rate limiting"* -> `search_library`, *"search the old auth repo we scanned last month"* -> `search_repo_archive`, *"any new PRs in comfy-mcp since last time?"* -> `xray_repo_updates`, *"save card 2"* -> `keep_card`).
- **CLI Gate:** `lab eval [--strict] [--json]` enforces `min_accuracy = 0.90 if strict else 0.80` and always exits non-zero when accuracy is `0%` or below threshold.

### 6.6 Phase 5 & Acceptance Exit Tests (`tests/test_mcp_server.py`, `tests/test_review_acceptance.py`)

1. `test_nine_canonical_tools_and_annotations`: Initialize `lab-mcp` server in-process; assert all 9 tools exist with exact `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`).
2. `test_mcp_search_and_keep_flow`: Call `list_xrayed_repos`, `search_library`, `search_repo_archive`, and `keep_card` end-to-end against a temp workspace; verify `keep_card` refuses `license == "missing"`.
3. `test_eval_suites_pass_threshold`: Run `lab eval --strict --json` on `evals/plain_english_queries.json` + `evals/tool_routing.json` and assert `accuracy >= 0.90`.
4. `tests/test_review_acceptance.py`: 10 dedicated Acceptance Checks (`test_acceptance_01_...` through `test_acceptance_10_...`) plus regression tests.

---

## 7. Phase 6 (Deferred / Opt-In) — `gibstradamus` Local MCP Integration

> **Status:** Deferred / Opt-In. Do **not** begin Phase 6 until Phases 1–5 are complete, tested, and `gibstradamus` is explicitly opted in.

### 7.1 Scope & Isolation Guarantees

- `gibstradamus` remains pure local chat until Phase 6 is enabled.
- External cloned repos in `teardown-lab` stay **100% separate** from user projects in `gibstradamus`.
- All **21 existing `gibstradamus` contracts** and its `pnpm` verification gate must remain green.

### 7.2 Architecture

1. **Node Stdio MCP Client (`child_process.spawn`):**
   - Spawns `uv --directory $TEARDOWN_LAB_HOME run lab-mcp` over stdio JSON-RPC when `ENABLE_TEARDOWN_MCP=true`.
   - Fetches the 6 tool definitions from `tools/list` and caches `ToolAnnotations`.
2. **Ollama `gemma4:e4b-it-qat` Native `tools` Loop in `/api/chat`:**
   - Passes the 6 MCP tools in Ollama's native `tools` parameter.
   - Read-only tools (`readOnlyHint === true`: `search_library`, `search_repo_archive`, `list_xrayed_repos`) execute automatically and feed tool results back into the `/api/chat` loop (bounded by `MAX_TOOL_STEPS = 6`).
   - Mutating/ask-first tools (`xray_repo`, `xray_repo_updates`, `keep_card`) pause the loop and stream an `approval_required` SSE event to the UI.
3. **UI Components:**
   - **Collapsible Tool Steps:** Shows tool name, plain-English status, and timing collapsed by default.
   - **Approve / Deny Card:** Displays plain-English action summary (e.g., *"X-ray owner/repo safely without running its code"* or *"Save card to Gold Shelf"*) with `Approve` / `Deny` buttons before resuming `/api/chat`.

### 7.3 Phase 6 Exit Tests

1. `gibstradamus` `pnpm` gate passes with all 21 contracts intact when `ENABLE_TEARDOWN_MCP=false` (default) and `true`.
2. Integration test with mock/live `lab-mcp` stdio process verifies auto-run of `search_library` and `approval_required` pause + resume on `keep_card`.

---

## 8. Dependency Matrix, Risk Register & Global Definition of Done

### 8.1 Phase Dependency Matrix

| Phase | Depends On | Unlocks |
|---|---|---|
| **Phase 0** (Shipped) | — | Phase 1, Phase 2 |
| **Phase 1** (`uv` + `tree-sitter`) | Phase 0 | Higher-recall AST mining in Phase 2/3; `mcp` + `fastembed` runtime for Phase 4/5 |
| **Phase 2** (`ledger.py` + `versions.py`) | Phase 0 | Citation-verified cards (Phase 3); PR delta updates (`xray_repo_updates`) |
| **Phase 3** (`score.py` + `cards.py`) | Phase 2 (and optional Phase 4 pool penalty) | Two-Sided Cards, Gold Shelf, `SKILL.md` export, License Gate |
| **Phase 4** (`pool.py` + `synthesize`) | Phase 3 | Hybrid FTS5 + FastEmbed search, `search_library`, `search_repo_archive` |
| **Phase 5** (`lab-mcp` + `teardown-harvester` + Evals) | Phase 1, Phase 3, Phase 4 | Multi-client MCP rollout (Hermes, Claude Code, Antigravity, DeepSeek Harness) |
| **Phase 6** (`gibstradamus` Opt-In) | Phase 5 | Local Ollama `gemma4:e4b-it-qat` MCP chat integration |

### 8.2 Risk Register

| Risk | Impact | Mitigation |
|---|---|---|
| Prompt injection inside cloned `AGENTS.md`/`README.md` | High | `pre_scan.py` + `core/miners_rules.py` flag `prompt_injection_flag`; never obey cloned rules; surface hit count in `xray_repo` |
| Unlicensed repo (`license == "missing"`) promoted to Gold Shelf | High | Hard `LicenseGateError` in `core/cards.py` + `keep_card` MCP tool; blocks Gold Shelf & `SKILL.md` export |
| `fastembed` model download fails offline or in CI | Medium | `lab pool rebuild --no-embed` & `FTS5`-only graceful fallback in `core/pool.py`; pre-cache `BAAI/bge-small-en-v1.5` during setup |
| Windows/Mac `tree-sitter` build failure | Medium | Pin `tree-sitter` + `tree-sitter-language-pack` prebuilt wheels in `pyproject.toml` + `uv.lock`; keep stdlib fallback |
| Small chat models confused by 21 internal skills | Medium | Expose **only** `skills/teardown-harvester/SKILL.md` + 6 `lab-mcp` tools; enforce `>= 90%` on `evals/tool_routing.json` |
| `gibstradamus` contract regression in Phase 6 | Medium | Keep Phase 6 deferred behind `ENABLE_TEARDOWN_MCP` flag; require all 21 contracts + `pnpm` gate green |

### 8.3 Global Definition of Done Checklist

- [ ] `uv sync` succeeds cleanly on both `macOS` and `Windows` with prebuilt wheels (`tree-sitter`, `tree-sitter-language-pack`, `fastembed`, `mcp`).
- [ ] `python3 -m unittest discover -s tests -v` and `uv run python -m unittest discover -s tests -v` pass 100% across all Phases 0–5 test suites.
- [ ] `uv run lab doctor --json` reports `ok: true` (Python, SQLite FTS5, `git`, workspace, `sync_status`, `tree_sitter`, `fastembed`, `mcp`).
- [ ] `uv run lab pool rebuild` builds `_sandbox/pool.sqlite` from `repos/*/` text artifacts cleanly.
- [ ] `uv run lab eval --strict --json` passes `>= 90%` across `evals/plain_english_queries.json` and `evals/tool_routing.json` (`>= 20` cases).
- [ ] `python3 ../../gdh-wrkspace/tools/sync.py status teardown-lab` shows zero drift.
- [ ] `python3 ../../gdh-wrkspace/tools/check.py --private` passes with zero errors, valid YAML frontmatter, LF line endings, and zero personal absolute paths.
