---
title: ADR 0001 — Sharded teardown storage, curated public agentkit, and in-workspace builds
kind: decision
status: accepted
created: 2026-12-10
updated: 2026-12-10
---

# ADR 0001 — Sharded teardown storage, curated public agentkit, and in-workspace builds

- **Status:** Accepted
- **Date:** 2026-12-10
- **Scope:** `teardown-lab` (with upstream boundary to `gdh-wrkspace`)

## Context

`teardown-lab` must scale to hundreds of repository teardowns without bloating `projects/INDEX.md`, flooding coding agents' user-level skill loaders, or introducing cross-filesystem complexity on the 1 TB portable dev drive.

## Decision

1. **Sharded per-repo storage in `teardown-lab`:** Store all per-repo artifacts (pre-teardown plans, install logs, teardown dossiers, playbooks, and repo-bound extracted skills/agents) under `projects/teardown-lab/repos/<owner>__<repo>/`, indexed via an auto-generated `repos/INDEX.md` and a queryable `catalog.json` rather than flat `notes/` and `projects/INDEX.md` entries.
2. **Curated `gdh-wrkspace/agentkit/`:** When graduating work upstream to `gdh-wrkspace`, keep `agentkit/` strictly curated to universal teardown/engineering skills and agents for vibe coders. Repo-specific skills and agents remain scoped inside `studies/<owner>__<repo>/` (or `teardown-lab/repos/<owner>__<repo>/` privately) and are never bulk-installed into user-level skill folders.
3. **In-workspace clones and installs:** Keep `clones/staging/`, `clones/active-teardown/`, and `clones/contributing/` directly inside the workspace on the 1 TB flash drive—no `/tmp` or external APFS build indirection. Reclaim space when needed via explicit post-audit pruning (`lab_clone.py prune`) after `install-audit` records mutations and `HEAD`.

## Consequences

- `gdh-wrkspace/tools/wscommon.py` and `check.py` need sharded `repos/` index and nested `skills/`/`agents/` support so `check.py --private` validates `teardown-lab/repos/<owner>__<repo>/` cleanly without forcing hundreds of links into `projects/INDEX.md`.
- `pre_scan.py` and `catalog.py` become the primary zero-token entrypoints before running Phase 1/2 teardown lenses across large collections.
- Portable clones stay self-contained inside the 1 TB workspace drive; other users of `gdh-wrkspace` can clone anywhere they choose.
