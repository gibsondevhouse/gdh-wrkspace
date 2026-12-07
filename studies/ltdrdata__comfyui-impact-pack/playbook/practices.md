---
title: Practices: ltdrdata/comfyui-impact-pack
kind: reference
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - https://github.com/ltdrdata/ComfyUI-Impact-Pack
source_commit: e136e628d0113985afb8cf0a15e53af33e95bf11
tags: []
---

# Best practices: ltdrdata/ComfyUI-Impact-Pack

What Impact Pack does consistently across its codebase and release process, evaluated for what carries over to a small, solo ComfyUI V3 node pack of your own.

| # | Practice | Why they do it | How it is enforced | Evidence | Carries over? |
|---|---|---|---|---|---|
| 1 | Never rename, reorder, or insert widgets on shipped nodes | Saved ComfyUI workflows serialize `widgets_values` by position as well as name; shifting order silently wires saved values to the wrong control | `AGENTS.md` rule + `test_e2e_widget_catalog.py` checking positional & named restore | `AGENTS.md` lines 3-11; commit `31692344` (reverted input rename); `tests/test_e2e_widget_catalog.py` lines 160-162 | yes: any ComfyUI node pack (use `node-manifest.json` + `io.NodeReplace` in V3) |
| 2 | Never mutate cached inputs (`LATENT` dicts, `IMAGE`/`MASK` tensors, input lists) | ComfyUI caches node outputs and hands the exact same object to downstream nodes and later prompts; in-place edits corrupt unrelated branches | Regression tests in `tests/test_node_inputs.py` | Commit `4c878bb8` (`TwoSamplersForMask`, `StringListToString`); `tests/test_node_inputs.py` lines 49-79 | yes: any ComfyUI node pack (`core/` must copy/clone before editing) |
| 3 | Clean up temporary state in `try ... finally` | An interrupted or failed run otherwise leaves stale state on shared objects (e.g., detector `aux` prompt) for subsequent runs | Code pattern + failure-injection test | Commit `4c878bb8` (`FaceDetailer`); `tests/test_node_inputs.py` lines 81-99 | yes: any ComfyUI node pack |
| 4 | Guard optional/heavy dependencies via `importlib.util.find_spec` with an actionable error | Keeps the pack loadable without forcing every user to install optional packages (`sam2`), while telling users how to fix if used | Runtime check before import | `modules/impact/core.py` lines 36-41 | yes: only if an optional dependency is ever added (a small pack can stay free of extra dependencies by default) |
| 5 | Compatibility wrapper when calling ComfyUI core nodes that may be V1 or V3 | Core ComfyUI migrates nodes file-by-file from legacy methods to `execute`; calling one helper handles both old and new ComfyUI builds | Shared helpers (`scheduler_node_sigmas`, `composite_masked`) + contract tests | Commit `4c878bb8`; `tests/test_core_node_calls.py` | yes: only when wrapping core ComfyUI node classes directly in Python |
| 6 | Explicit batch/dtype/device handling and actionable node warnings | Masks may arrive as `uint8`/`float64`, batches may have `B > 1` or mismatched lengths, and silent fallbacks confuse users | `warn_on_node` + batch regression tests | Commits `0982e360`, `e64a14d9`, `5953177f`; `modules/impact/node_base.py` lines 16-21 | yes: any ComfyUI node pack |
| 7 | Exclude `tests/` from published packages via `.comfyignore` | Keeps test suites, large fixture JSONs, and snapshots out of Comfy Registry downloads | `.comfyignore` checked before publish | `.comfyignore` line 1; commit `4c878bb8` | yes: any ComfyUI pack published to the Registry |
| 8 | Pin lint rules minimally (`ruff.toml`) with explicit ignores (`E402`, `E701`) | Avoids linter churn while keeping syntax/import hygiene clean | `ruff.toml` | `ruff.toml` lines 1-3 | yes: any Python project |
| 9 | Keep old V1 `doit` callable via `ImpactNode(io.ComfyNode)` | External packs (`Inspire Pack`) call `Node().doit(...)` directly on Impact Pack classes | `ImpactNode` base class + `test_v3_nodes.py` | `modules/impact/node_base.py` lines 8-13; `tests/test_v3_nodes.py` lines 83-88 | no: V1 legacy bridge for a pack with 197+ old V1 nodes; a born-V3 pack should stay pure `@classmethod` `execute` |
| 10 | Maintain `locales/*/nodeDefs.json` and `node_list.json` rename maps | Needed when supporting 197+ nodes across international user bases and V1 renames | Manual JSON files (`locales/ko`, `locales/zh`, `node_list.json`) | `locales/ko/nodeDefs.json`, `node_list.json`, commit `7ff671ad` | no (for solo V3 pack): premature for 3-10 nodes; V3 uses `io.NodeReplace` instead of `node_list.json` |
| 11 | Start background threads and eager imports in `__init__.py` | Preloads wildcards at ComfyUI startup | `__init__.py` line 106 | `__init__.py` lines 22-38, 106; `tests/pytest.ini` line 2 | no: breaks clean unit-test imports and slows startup; prefer lazy loading |
| 12 | `install.py` auto-downloading 375 MB model weights & deleting folders | Legacy ComfyUI Manager install hook for SAM ViT-B | `install.py` lines 83-108 | `install.py` | no: violates zero-install/explicit-consent safety and is brittle across environments |

## Worth copying first

1. **Workflow-compatibility lockfile (`AGENTS.md` + `test_e2e_widget_catalog.py`):** In a small V3 pack, replace Impact Pack's giant 10,300-line Chrome-exported workflow with a lightweight `node-manifest.json` checked by the pack's own test script. It gives the same guarantee — no shipped `node_id` or input order can silently break saved workflows — in <0.1s.
2. **Input non-mutation & cache safety (`4c878bb8` + `tests/test_node_inputs.py`):** Explicitly test that every `LATENT`, `IMAGE`, `MASK`, and list input is untouched after `execute`, and wrap any temporary state mutations in `try ... finally`.

## Specific to them

- **Born-V1 migration scaffolding (`ImpactNode.doit`, `v1_node_info.json`, `v1_node_runs.json`):** Essential when migrating 70+ already-shipped V1 nodes that third-party packs call directly, unnecessary overhead for a pack built V3-only from day one.
- **Full-browser 197-node Chrome E2E catalog:** Necessary at 197 nodes with heavy custom LiteGraph JS (`js/impact-pack.js` 34 KB); overkill for a small pack whose widgets are primarily V3 native (`io.DynamicCombo`, `io.Combo`, etc.).
