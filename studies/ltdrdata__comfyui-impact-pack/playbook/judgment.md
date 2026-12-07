---
title: Judgment calls: ltdrdata/comfyui-impact-pack
kind: reference
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - https://github.com/ltdrdata/ComfyUI-Impact-Pack
source_commit: e136e628d0113985afb8cf0a15e53af33e95bf11
tags: []
---

# Judgment calls: ltdrdata/ComfyUI-Impact-Pack

The places where Impact Pack chose differently from what a coding agent does by default, backed by evidence from commits, rules, and tests.

## A failing snapshot or widget check blocks the build. Regenerate the snapshot?

- **What an agent does by default:** Updates the golden JSON snapshot (`widgets.json` or `v1_node_info.json`) so the test suite turns green.
- **What this team does:** Strictly forbids regenerating, deleting, or relaxing the reference snapshot when a check fails. Fix the code first; restore missing fixtures from git instead of rebuilding them from broken runtime output.
- **Why:** A workflow loaded by broken code is not a source of truth; regenerating the snapshot permanently bakes the regression into future tests and breaks users' saved workflows.
- **What it costs them:** Adding a real new node requires a multi-step ritual (pass baseline in both restore modes first, add node via real Chrome UI Export, re-verify both modes) instead of editing JSON or regenerating a snapshot.
- **Evidence:** `AGENTS.md` lines 18-22 ("A workflow loaded by modified or broken code is not a new source of truth. If existing checks fail, fix the code first; never regenerate, delete, or relax the snapshot to make them pass.").
- **How to ask for it:** "If the node manifest or schema snapshot fails, fix the node or register an io.NodeReplace migration — never regenerate the snapshot to silence the failure."

## An input name has a typo or awkward phrasing (`inpaint_model` vs `inpainting_model`). Rename it?

- **What an agent does by default:** Renames the input ID cleanly during a refactor so the code looks consistent.
- **What this team does:** Keeps existing widget/input names and order permanent once shipped, even reverting a clean refactor (`inpaint_model` -> `inpainting_model`) rather than breaking existing workflows.
- **Why:** ComfyUI serializes `widgets_values` positionally and by name in saved JSON/PNG workflows; renaming or reordering an input silently breaks or mis-wires every saved workflow in the wild.
- **What it costs them:** Legacy naming quirks and parameter orders stay in the public API forever (or require explicit deprecation/replacement mappings in V3).
- **Evidence:** Commit `31692344` (`Revert "refactor: inpaint_model -> inpainting_model"`); `AGENTS.md` lines 3-11; commit `f5df519c` ("Node IDs, display names, categories, descriptions, inputs with their order, types, options and tooltips, and outputs are as they were.").
- **How to ask for it:** "Never rename or reorder inputs on a shipped node. If it must change, keep the old schema deprecated and wire io.NodeReplace."

## An automated cleanup or feature wants to merge/refactor V1 nodes into pure V3 `execute` only. Drop `doit`?

- **What an agent does by default:** Deletes the old V1 entry method (`doit`) when converting a node to V3 `define_schema` + `execute`.
- **What this team does:** Wraps `io.ComfyNode` in `ImpactNode` whose `@classmethod def doit(cls, *args, **kwargs)` delegates to `cls.execute(*args, **kwargs).result`, and snapshots V1 `/object_info` + 79 execution runs before touching the node.
- **Why:** External packs (like Inspire Pack) call `Node().doit(...)` directly, and ComfyUI's JSON schema serialization requires exact type parity (e.g. `int` `7` not turning into `float` `7.0`).
- **What it costs them:** Every migrated node retains a V1-compat method and a large golden test record (`tests/v1_node_info.json`, `tests/v1_node_runs.json`). (For a pack born on V3 with no V1 callers, keeping `doit` is unnecessary, though schema/type stability still applies.)
- **Evidence:** `modules/impact/node_base.py` lines 8-13; `tests/test_v3_nodes.py` lines 60-97; commit `f5df519c`.
- **How to ask for it:** "Before refactoring or migrating a node, snapshot its current schema and output types so nothing silently changes type (`int` vs `float`) or return shape."

## A heavy optional feature (`sam2`) is only used by some workflows. Put it in `requirements.txt`?

- **What an agent does by default:** Adds the package to `requirements.txt` and `pyproject.toml` so imports never fail.
- **What this team does:** Removes `sam2` from `requirements.txt` into an optional `requirements-sam2.txt`, probes availability at runtime via `importlib.util.find_spec("sam2")`, and prints the exact install command only when the user actually runs a SAM2 workflow.
- **Why:** Forcing heavy or platform-fragile packages into `requirements.txt` breaks installs for users who never use that feature.
- **What it costs them:** Extra runtime branching and a custom error message; users who want SAM2 must run a separate install step.
- **Evidence:** `README.md` line 12; `modules/impact/core.py` lines 36-41; `requirements.txt` vs `pyproject.toml`.
- **How to ask for it:** "Don't add a new dependency to requirements.txt for an optional feature; check for it lazily at runtime or use what ComfyUI already ships."

## A node falls back or skips work silently (e.g., an empty batch, missing link, or oversized resize). Stay quiet?

- **What an agent does by default:** Logs a debug message or quietly returns a fallback tensor.
- **What this team does:** Surfaces a visible node badge/warning via `warn_on_node` (`PromptServer.instance.send_sync("impact-node-warning", ...)`) alongside `logging.warning`, explaining what the node did differently from what the inputs asked.
- **Why:** ComfyUI runs long graphs asynchronously; silent fallbacks make creators think a setting worked when it was actually ignored or skipped.
- **What it costs them:** Coupling to `PromptServer` / `comfy_execution` (which must be stubbed in unit tests) and frontend listener code (`js/`).
- **Evidence:** `modules/impact/node_base.py` lines 16-21; commit `5953177f` ("Use the first image of a batch in MediaPipe FaceMesh to SEGS and mark the node"); commit `0982e360`.
- **How to ask for it:** "Never silently ignore a bad or mismatched input. Either fail clearly in `validate_inputs`/`execute` naming the input and fix, or surface a clear warning to the creator."

## What they say no to

| Idea | Why not | Evidence |
|---|---|---|
| Renaming shipped input widgets (`inpaint_model` -> `inpainting_model`) | Breaks saved workflows' `widgets_values` | Commit `31692344`; `AGENTS.md` lines 3-11 |
| Regenerating `all-impact-nodes.widgets.json` on failure | Hides real compatibility regressions in the test suite | `AGENTS.md` lines 18-22 |
| Hand-editing `all-impact-nodes.json` or calling `app.graph.add` in E2E tests | Bypasses real node search, rendering, and native Export paths | `AGENTS.md` lines 26-29; `docs/E2E_TEST_STRATEGY.md` lines 92-97 |
| Keeping `sam2` in default `requirements.txt` | Breaks installs for users who don't need SAM2 | `README.md` line 12; `modules/impact/core.py` lines 36-41 |
| Shipping `tests/` to Comfy Registry | Bloats user downloads with 96 test files and multi-MB fixtures | `.comfyignore` line 1; commit `4c878bb8` |
| API-format import guarantees for UI-created nodes | Native JSON/PNG workflows are the supported contract | `docs/E2E_TEST_STRATEGY.md` lines 5-8 |

## Patterns in the calls

Impact Pack treats **saved user workflows as an unbreakable contract**: they revert clean renames, refuse to touch golden snapshots on failure, and verify V1/V3 migrations against exact serialized JSON. At the same time, they isolate ComfyUI's mutable cache and optional runtime dependencies so one node's failure or missing extra never poisons the rest of a creator's graph.
