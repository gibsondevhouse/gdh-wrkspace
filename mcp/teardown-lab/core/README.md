# `teardown-lab/core/`

Portable Python 3.9+ standard-library core powering `bin/lab` (`mine`, `stats`, `doctor`):

- `workspace.py`: workspace root resolution (`--home`, `TEARDOWN_LAB_HOME`, or relative ancestry), clone resolution, and license detection.
- `schema.py`: canonical extractor families, unit types, `signature_hash` grouping, and deterministic `c-XXXX` ID assignment.
- `miners_rules.py`: Priority Miner 1 (Rule Provenance via batched `git blame` + `git log -S`) and Priority Miner 2 (Rule-to-Check Map across CI, hooks, linters, and tests).
- `extractors.py`: deterministic extractors for `checks`, `contracts`, `surfaces`, `guards`, `prompts`, `evals`, `scripts`, `decisions`, and `absences`.
- `mine.py`: orchestrates pre-scan hydration, all 10 extractor families, hub coverage, and `_sandbox/mine/<slug>/` + `repos/<slug>/yield.json` output.
- `yield_stats.py`: builds `yield.json` and aggregates funnel metrics across repositories for `lab stats`.
