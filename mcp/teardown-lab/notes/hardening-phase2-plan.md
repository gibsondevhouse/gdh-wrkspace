---
title: Teardown-lab Phase 2 hardening plan — evals, dedup, queue, calibration, and CI gates
kind: reference
status: superseded
created: 2026-12-10
updated: 2026-12-10
---

# Teardown-lab Phase 2 hardening plan (Gaps 10–14)

> **Superseded:** Replaced by [ADR 0002](../decisions/0002-extraction-as-the-spine.md) and [Extraction-spine architecture and 4-phase roadmap](extraction-spine-plan.md). Kept for append-only history.

Follow-on specification for the five suite-improvement and automation gaps not included in the Phase 1 "Fix first" implementation (Gaps 1–9).

## Gap 10 — Routing evals across the 21 skills

- **Goal:** Verify that natural-language prompts route to the intended skill and reject near-neighbor triggers (`USE FOR` / `DO NOT USE FOR` collision testing).
- **Artifacts:**
  - `projects/teardown-lab/evals/routing_cases.json` — labeled dataset (`prompt`, `expected_skill`, `negative_skills`, `notes`) with at least 2 positive and 1 negative-boundary case per skill.
  - `projects/teardown-lab/scripts/eval_routing.py` — offline lexical/BM25 + negative-clause scorer (and optional LLM-judge runner) reporting precision/recall and top-3 confusion pairs.
- **Gate:** `eval_routing.py --strict` exits non-zero when any positive prompt scores below a configured margin or hits a `DO NOT USE FOR` collision.

## Gap 11 — Semantic deduplication before extraction

- **Goal:** Prevent `extract-skill-agent` from drafting duplicate skills/agents when names or tags differ.
- **Artifacts:**
  - Extend `catalog.py build` to index each skill/agent's normalized `description`, `USE FOR:` clauses, and body headings into `repos/catalog.json` (`skill_summaries`, `agent_summaries`).
  - Add `catalog.py dedup --description "<text>" [--kind skill|agent] --top 5` using token-overlap + TF-IDF cosine similarity (standard library) over `catalog.json` and `gdh-wrkspace/agentkit/`.
- **Gate:** `extract-skill-agent` requires running `catalog.py dedup` and recording the top-3 nearest existing units in `teardown.md` `## Extraction candidates` before creating a new unit.

## Gap 12 — Queue, intent, priority, and cache retention

- **Goal:** Support 100+ repos with explicit intake intent, priority ordering, resume, and bounded `_sandbox/` disk usage.
- **Artifacts:**
  - `projects/teardown-lab/repos/queue.json` (or `queue` block in `run.json`): `intent` (`learn`, `contrib`, `security-audit`, `lineage`), `priority` (`p0`–`p3`), `queued_at`, `resume_phase`.
  - Extend `lab_clone.py` / `catalog.py` with `queue` subcommands (`add`, `next`, `evict-cache --max-age-days N --keep-evidence`) that prune `_sandbox/scans/` and `_sandbox/baselines/` only when `repos/<slug>/evidence.json` already holds their SHA-256 digests.

## Gap 13 — Token & turn calibration loop

- **Goal:** Replace static heuristic budgets in `teardown-plan/SKILL.md` with empirical medians from real runs.
- **Artifacts:**
  - `run_state.py phase` already accepts `--tokens` and `--turns`.
  - Add `run_state.py calibrate` aggregating actual `tokens` and `turns` per phase (`A`, `B`, `C:<lens>`, `D`) across `repos/*/run.json` into `repos/calibration.json` (median, p75, sample count) and surfacing calibrated estimates in `pre_scan.py` / `teardown-plan`.

## Gap 14 — Automated CI / pre-commit gate & clean `--private` baseline

- **Goal:** Run `tools/check.py` automatically and keep `check.py --private` green by default.
- **Artifacts:**
  - GitHub Actions workflow in `gdh-wrkspace/.github/workflows/check.yml` running `python3 tools/check.py` on PRs and pushes.
  - Optional local git `pre-commit` hook template in `gdh-wrkspace/tools/hooks/` invoking `check.py` (and `check.py --private` when `private_root` is configured).
  - Separate remediation pass on `xp/gdh-dsn/systems/dsn-regxter/*` (`DESIGN.md` frontmatter, `INDEX.md` links, `OFL-plex-mono.txt` LF endings) so `check.py --private` exits `0` without `--only` filtering.
