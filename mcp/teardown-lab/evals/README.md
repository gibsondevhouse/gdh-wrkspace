# teardown-lab Evals

Deterministic evaluation suites for plain-English search recall and MCP tool routing.

## Suites

- `plain_english_queries.json` (>=12 cases): Evaluates `core.pool.search_pool` (FTS5 + `SYNONYM_MAP` + optional `fastembed` RRF) on plain-English developer problem statements against a deterministic fixture corpus.
- `tool_routing.json` (>=24 cases): Evaluates `core.evals.route_user_prompt` across all 6 canonical MCP tools (`search_library`, `search_repo_archive`, `list_xrayed_repos`, `xray_repo`, `xray_repo_updates`, `keep_card`).

## Running

```bash
lab eval --strict --json
```

Pass threshold under `--strict`: `>= 0.90` overall accuracy (and `>= 0.90` on each suite).
