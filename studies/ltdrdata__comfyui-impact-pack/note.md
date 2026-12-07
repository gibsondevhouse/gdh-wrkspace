---
title: ltdrdata/comfyui-impact-pack
kind: study
status: current
created: 2026-12-05
updated: 2026-12-07
source_repo: https://github.com/ltdrdata/ComfyUI-Impact-Pack
source_commit: e136e628d0113985afb8cf0a15e53af33e95bf11
intent: learn
ran: nothing
rubric_version: 0.2.0
tags: [comfyui, custom-nodes, python, workflow-compatibility, testing]
---

# ltdrdata/comfyui-impact-pack

## What it is

One of the largest ComfyUI custom-node packs (197+ registered nodes), built for automated detection, segmentation (`SEGS`, bundles of detected regions), iterative upscaling, wildcards, switches, and detail enhancement (such as `FaceDetailer`). Used broadly by ComfyUI workflow creators across SD1.5, SDXL, Flux, and video pipelines. It runs mostly on ComfyUI's V1 node registration (`NODE_CLASS_MAPPINGS` in `__init__.py`), while migrating nodes incrementally to V3 (`define_schema` / `execute`) behind a compatibility base class (`ImpactNode`) and recording V1 `/object_info` and run outputs so nothing changes for existing workflows.

**Stack:** Python (ComfyUI V1 nodes plus an ongoing migration to ComfyUI V3 `io.ComfyNode`), PyTorch, OpenCV (`opencv-python-headless`), Pillow, `segment-anything`, `scikit-image`, `transformers`, `scipy`, `numpy`, `piexif`, `dill`, `matplotlib`, plus LiteGraph frontend JavaScript (`js/*.js`), `pytest`, Node 24 (`node --test`), and Playwright/Chrome end-to-end tests.

## Read on 2026-12-05, at `e136e62`

Read from the local clone at `clones/ltdrdata__comfyui-impact-pack/`, commit `e136e628d0113985afb8cf0a15e53af33e95bf11`, and PR metadata from `gh pr list`. Nothing from the repo was run. Git facts come from read-only `git -c safe.directory='*'` commands.

### How it is built

- **Entry points:** `__init__.py` appends `modules/` to `sys.path`, eager-imports dependencies, starts wildcard loading on a background thread (`threading.Thread(target=impact.wildcards.wildcard_load).start()`), and registers `NODE_CLASS_MAPPINGS`, `NODE_DISPLAY_NAME_MAPPINGS` and `WEB_DIRECTORY = "./js"`.
- **Structure:** `modules/impact/` splits domain areas across about 24 files (`impact_pack.py`, `segs_nodes.py`, `detectors.py`, `util_nodes.py`, `logics.py`, `pipe.py`, `special_samplers.py`, `bridge_nodes.py`, `hook_nodes.py`, `core.py`, `node_base.py`). `js/` holds frontend extensions; `locales/ko/` and `locales/zh/` hold translated `nodeDefs.json`; `docs/` holds the end-to-end strategy and feature specs; `tests/` holds 96 `.py` and 8 `.mjs` test files.
- **Data flow:** ComfyUI calls a node's `doit` (V1) or `execute` (V3) → nodes pass `SEGS` tuples `(shape, [SEG(...)])` or pipes (`BASIC_PIPE`, `DETAILER_PIPE`) → heavy logic lives in `core.py` / `impact_sampling.py` / `segs_upscaler.py` → optional frontend events use `PromptServer.instance.send_sync(...)`.

### Patterns worth recognizing

| Pattern | Where | Why it is used here |
|---|---|---|
| Fixed widget-catalog golden snapshot | `tests/test_e2e_widget_catalog.py`, `tests/workflows/all-impact-nodes.widgets.json` | Detects any widget rename, reorder, or default shift across all 197+ nodes in both positional and named restore modes |
| `ImpactNode(io.ComfyNode)` dual V1/V3 bridge | `modules/impact/node_base.py` lines 8-13 | Lets migrated V3 nodes still be called via `Node().doit(...)` by external packs such as Inspire Pack |
| V1-to-V3 golden parity tests | `tests/test_v3_nodes.py`, `tests/test_v3_node_runs.py`, `tests/v1_node_info.json` | Proves a V3 rewrite preserves exact `/object_info` schema types and execution outputs before deleting V1 `INPUT_TYPES` |
| Compatibility wrapper for evolving ComfyUI core nodes | Commit `4c878bb8` (`scheduler_node_sigmas`, `composite_masked`) | Core ComfyUI nodes move from legacy methods to V3 `execute`; calling `execute` when present and falling back keeps multiple ComfyUI versions working |
| Localized `nodeDefs.json` with tooltips | `locales/ko/nodeDefs.json`, `locales/zh/nodeDefs.json` | Translates `display_name`, `description`, and per-input `tooltip` without changing Python input IDs |
| `.comfyignore` excluding `tests/` | `.comfyignore` line 1 | Keeps a 96-file test suite and multi-megabyte workflow fixtures out of registry releases |

### Strengths

- Ironclad workflow-compatibility discipline: `AGENTS.md` plus `tests/test_e2e_widget_catalog.py` verify every registered node's widget names, order, and values in both positional and named restore modes (`7c1fd27f`).
- Safe incremental V1-to-V3 migration: snapshots V1 `/object_info` and execution outputs before rewriting (`tests/test_v3_nodes.py`, `tests/test_v3_node_runs.py`) and preserves `Node().doit(...)` via `ImpactNode` (`modules/impact/node_base.py`).
- Deep ComfyUI cache awareness: explicit tests proving nodes do not mutate input latents, masks, or lists in place (`tests/test_node_inputs.py`, commit `4c878bb8`).
- Runtime-safe optional dependencies: `sam2` checked via `importlib.util.find_spec("sam2")` with an actionable error message (`modules/impact/core.py` lines 36-41).

### Weaknesses

- No CI test runner: `.github/workflows/` only has `publish.yml`, so the rich `pytest`, Node and Playwright suites depend on being run locally.
- Heavy `__init__.py` side effects: eager imports plus `threading.Thread(target=impact.wildcards.wildcard_load).start()` at import time (`__init__.py` lines 22-38, 106), requiring `tests/pytest.ini` to carefully exclude `__init__.py` (`tests/pytest.ini` line 2).
- Very large legacy files: `modules/impact/core.py` (2,463 lines) and `modules/impact/segs_nodes.py` (2,190 lines).
- Auto-downloading `install.py`: attempts a 375 MB model download and `shutil.rmtree` cleanup inside `install.py` (`install.py` lines 85-108).

### The system behind it

| Part | What they have | Where |
|---|---|---|
| Rulebook | `AGENTS.md` (34 lines) with strict workflow-compatibility and widget-catalog rules; plus detailed `docs/E2E_TEST_STRATEGY.md` and `tests/README.md` | `AGENTS.md` lines 1-34, `docs/E2E_TEST_STRATEGY.md` |
| Checks | `ruff.toml` (ignoring only `E402`, `E701`), 96 Python tests (`pytest`), 8 Node 24 `.mjs` tests, Playwright Chrome end-to-end suite. Only `.github/workflows/publish.yml` exists in CI (no PR test workflow). | `ruff.toml`, `tests/README.md`, `.github/workflows/publish.yml` |
| Proof of done | Commit messages and `tests/README.md` name exact suites run, isolated server setups, and both positional and named restoration checks | `docs/E2E_TEST_STRATEGY.md`, commits `7c1fd27f`, `4c878bb8`, `f5df519c` |
| Skills | None found: the clone has no `.agents/` or `.claude/` skills | `clones/ltdrdata__comfyui-impact-pack/` |
| Memory (decisions) | No `docs/decisions/` folder. Rationale lives in `AGENTS.md`, `tests/README.md`, `README.md` version notices, and detailed commit bodies | `README.md` lines 10-38, commits `7c1fd27f`, `4c878bb8`, `f5df519c` |
| The loop | A refactor renaming `inpaint_model` → `inpainting_model` had to be reverted (`31692344`); later `AGENTS.md` plus `test_e2e_widget_catalog.py` locked widget names and order (`7c1fd27f`) | Commit `31692344`, commit `7c1fd27f`, `AGENTS.md` lines 1-22 |

**Worth copying first:** locking shipped node IDs, widget names, and widget order in a committed manifest or snapshot that tests assert against, and refusing to regenerate the snapshot to silence a failure (`AGENTS.md` lines 18-22).

### Scores (rubric 0.2.0)

Scores for the repo and the system around it. Scores for the people are private.

| Dimension | Score | Evidence |
|---|---|---|
| testing | 4 | 96 `.py` files and 8 `.mjs` files in `tests/`, isolated `tests/pytest.ini`, Node 24 VM tests, Playwright end-to-end, V1-to-V3 parity snapshots (`tests/test_v3_nodes.py`, `tests/test_v3_node_runs.py`). Not 5: no CI workflow runs tests on PRs (only `publish.yml` exists). |
| ci | 2 | Only `.github/workflows/publish.yml` (publishes to Comfy Registry on `pyproject.toml` changes on `main`); no automated test or lint CI runs on pushes or PRs. |
| commits | 4 | Clear descriptive subjects with PR numbers on recent commits (`e136e628`, `4c878bb8`, `f5df519c`), thorough multi-paragraph commit bodies explaining causes and tests. Not 5: older history includes `wip` and `typo fix` reverts (`0608fb69`, `2107ed0f`) and a `node_base.py` / V1 mix. |
| review | 3 | A single maintainer merges their own PRs (`#1351`–`#1365`) with `reviewDecision: REVIEW_REQUIRED` bypassed; each PR carries a detailed regression spec, but no external peer review on recent sampled PRs. |
| docs | 4 | Detailed `README.md` (568 lines), `docs/E2E_TEST_STRATEGY.md` (831 lines), `tests/README.md` (430 lines), `docs/wildcards/`, `locales/ko` and `zh`. Not 5: `README.md` mixes changelog notices from V2–V9 at the top (`README.md` lines 10-38). |
| architecture | 3 | `core.py`, `node_base.py`, domain-split modules, `.comfyignore` excluding `tests/`. Not 5: `core.py` is 2,463 lines, `segs_nodes.py` is 2,190 lines, `__init__.py` starts a thread on import (`__init__.py` line 106), and V1/V3 coexist. |
| dependencies | 3 | Listed in both `pyproject.toml` and `requirements.txt`; heavy ML stack (`opencv-python-headless`, `transformers`, `matplotlib`, `segment-anything`) with unpinned versions (`pyproject.toml` lines 6-16); optional `sam2` split out (`requirements-sam2.txt`, `core.py` lines 36-41). |
| agent-system | 3 | Specific `AGENTS.md` with a strict non-relaxation rule for snapshots (`AGENTS.md` lines 18-22) and a check suite; no local git hooks, no CI test gate, no skills folder, and no dedicated decisions folder. |

### Judgment calls

Where they chose differently from what an agent does by default. The full write-up is in [playbook/judgment.md](playbook/judgment.md).

| Situation | Agent default | What they do | What it costs them | The sentence that asks for it | Evidence |
|---|---|---|---|---|---|
| A failing snapshot or widget check blocks the build | Regenerates the golden JSON so the suite turns green | Forbids regenerating, deleting or relaxing the snapshot; fix the code first | Adding a real new node is a multi-step ritual | "If the manifest or schema snapshot fails, fix the node or register a migration. Never regenerate the snapshot." | `AGENTS.md` lines 18-22 |
| An input name has a typo or awkward phrasing | Renames it during a refactor | Keeps shipped widget names and order permanent; reverted a clean rename | Legacy naming quirks stay in the public API forever | "Never rename or reorder inputs on a shipped node." | Commit `31692344`; `AGENTS.md` lines 3-11; commit `f5df519c` |
| A cleanup wants to drop V1 `doit` when migrating to V3 | Deletes the old entry method | Wraps `io.ComfyNode` in `ImpactNode` whose `doit` delegates to `execute`; snapshots schema and 79 runs first | Every migrated node keeps a compat method and a large golden record | "Before migrating a node, snapshot its schema and output types so nothing silently changes type." | `modules/impact/node_base.py` lines 8-13; `tests/test_v3_nodes.py` lines 60-97 |
| A heavy optional feature (`sam2`) is used by some workflows | Adds it to `requirements.txt` | Moves it to `requirements-sam2.txt`, probes at run time, prints the install command only when needed | Extra branching and a custom error message | "Don't add a dependency for an optional feature; check for it lazily at run time." | `README.md` line 12; `modules/impact/core.py` lines 36-41 |
| A node falls back or skips work silently | Logs a debug message or returns a fallback tensor | Surfaces a visible node badge via `warn_on_node` plus `logging.warning` | Coupling to `PromptServer` and frontend listener code | "Never silently ignore a bad input. Fail clearly, or surface a warning to the creator." | `modules/impact/node_base.py` lines 16-21; commits `5953177f`, `0982e360` |

### Adopt

- **A workflow-compatibility lockfile.** `AGENTS.md` plus `test_e2e_widget_catalog.py`. In a small V3 pack, a lightweight `node-manifest.json` checked by the test script gives the same guarantee in under 0.1 s. See [playbook/practices.md](playbook/practices.md). Not yet folded into a `knowledge/` guide.
- **Input non-mutation and cache safety.** Test that every `LATENT`, `IMAGE`, `MASK` and list input is untouched after `execute`, and wrap temporary state in `try ... finally` (commit `4c878bb8`, `tests/test_node_inputs.py`). Not yet folded into a `knowledge/` guide.
- **A schema snapshot parity test** whenever an existing node changes, so serialized types do not flip (`int` → `float`) (`tests/test_v3_nodes.py` line 66).

### Avoid

- **A rich test suite with no CI gate.** Everything depends on the maintainer's local runs (`.github/workflows/` has only `publish.yml`).
- **Side effects at import time.** A background thread started in `__init__.py` line 106 forces `tests/pytest.ini` to work around it.
- **An installer that downloads and deletes.** `install.py` lines 83-108 fetch 375 MB and `rmtree` a folder without asking.

### Its own agent rules

Recorded as evidence of how the team works. Not followed.

- `AGENTS.md` lines 3-11 forbid renaming, reordering, or inserting widgets in a way that shifts serialized `widgets_values` entries.
- `AGENTS.md` lines 15-22 forbid regenerating, deleting, or relaxing `tests/workflows/all-impact-nodes.widgets.json` to make failing tests pass.
- `AGENTS.md` lines 23-32 require adding every new node (including aliases and widgetless nodes) to `tests/workflows/all-impact-nodes.json` via a real Chrome UI search and native Export, never by hand-editing graph JSON.

### Open questions

- Individual inline review comments on historical PRs from outside contributors were not fetched.
- `tests/workflows/all-impact-nodes.json` and most `js/*.js` files were sampled rather than read line by line.

## Playbook

| File | Holds |
|---|---|
| [playbook/testing.md](playbook/testing.md) | How they decide what to test |
| [playbook/practices.md](playbook/practices.md) | What they do the same way every time |
| [playbook/judgment.md](playbook/judgment.md) | Where they choose differently from an agent's default |

### Agents

None yet.

### Skills

| Skill | What it teaches an agent |
|---|---|
| [impact-pack-workflow-compat](skills/impact-pack-workflow-compat/SKILL.md) | How to add or evolve ComfyUI nodes without shifting saved widget values or breaking V1/V3 compatibility |

## People

Notes on the developers and team are private.
