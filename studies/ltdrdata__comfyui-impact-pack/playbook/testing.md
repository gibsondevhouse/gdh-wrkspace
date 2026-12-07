---
title: Testing strategy: ltdrdata/comfyui-impact-pack
kind: reference
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - https://github.com/ltdrdata/ComfyUI-Impact-Pack
source_commit: e136e628d0113985afb8cf0a15e53af33e95bf11
tags: []
---

# Testing strategy: ltdrdata/ComfyUI-Impact-Pack

How this pack tests nodes without tripping over ComfyUI's server startup, and how it catches silent workflow breakage across nearly 200 nodes.

## In one paragraph

They split tests into four decoupled layers so fast logic checks never wait on ComfyUI startup, and real browser checks catch frontend/serialization bugs that pure Python tests miss. Pure helpers and wildcards run via `tests/pytest.ini` below `__init__.py`; backend node/tensor tests run against ComfyUI's Python with only `PromptServer.instance` stubbed; frontend JS runs in Node 24 VM tests; and Chrome E2E tests verify native JSON/PNG workflow export and reload in both positional and named widget-restore modes.

## Kinds of tests

| Kind | What it proves | Where | When it runs |
|---|---|---|---|
| Pure unit tests (wildcards, config) | Logic without ComfyUI or server startup | `tests/wildcards/` (`tests/pytest.ini`) | Local pytest run |
| ComfyUI-backed node/tensor tests | Node execution, non-mutation of cached inputs, mask/batch shapes without GPU or models | `tests/test_node_inputs.py`, `tests/test_core_node_calls.py`, `tests/test_mask_to_segs.py` | Local pytest with `IMPACT_COMFY_ROOT` |
| V1-to-V3 migration parity tests | Rewritten V3 nodes emit identical `/object_info` schemas and return identical outputs as V1 | `tests/test_v3_nodes.py`, `tests/test_v3_node_runs.py` | Local pytest during V3 migration |
| Frontend JS unit tests | LiteGraph widget/UI extension logic works with controlled mock bindings | `tests/*.test.mjs` (Node 24 `--experimental-vm-modules`) | Local Node 24 test run |
| Widget catalog & E2E browser tests | Every node loads, renders widgets, and survives Export/reload in positional + named modes | `tests/test_e2e_widget_catalog.py`, `docs/E2E_TEST_STRATEGY.md` | Local Chrome against isolated `--cpu` server |

## What must have a test

| Change | Test they expect | Evidence |
|---|---|---|
| Adding a new node | Added once to `tests/workflows/all-impact-nodes.json` + `all-impact-nodes.widgets.json` | `AGENTS.md` lines 23-29 |
| Migrating a V1 node to V3 | Recorded `/object_info` in `tests/v1_node_info.json` and run outputs in `tests/v1_node_runs.json` | `tests/test_v3_nodes.py`, commit `f5df519c` |
| Bugfix to cached inputs / core calls / wildcards | Regression test reproducing the exact broken state (e.g., failed detection, batch mismatch) | `tests/test_node_inputs.py`, commit `4c878bb8` |
| Frontend widget behavior change | `.test.mjs` unit test + Playwright E2E check | `tests/README.md` lines 5-47, commit `c4539f99` |

## What they choose not to test

- **API-format import compatibility** for UI-focused fixes: tests explicitly scope compatibility to native ComfyUI JSON/PNG workflows (`docs/E2E_TEST_STRATEGY.md` lines 5-8).
- **GPU model inference in routine tests:** SAM/VAE weights are isolated to GPU-marked E2E cases (`IMPACT_E2E_SAM_IMAGE`), while backend tensor and catalog tests run on CPU without weights (`docs/E2E_TEST_STRATEGY.md` lines 34-53, `tests/README.md` lines 70-76).

## How they keep tests trustworthy

- **Keep pytest below `__init__.py`:** `tests/pytest.ini` sets `pythonpath = .. ../modules` and explicit `testpaths` so pure unit tests do not trigger `__init__.py`'s eager imports and background wildcard thread (`tests/pytest.ini` lines 1-14).
- **Never regenerate a failing baseline:** `AGENTS.md` lines 18-22 forbid regenerating `all-impact-nodes.widgets.json` when a check fails.
- **Test non-mutation explicitly:** `tests/test_node_inputs.py` asserts `latent[key] is before[key]` and checks `finally:` cleanup on failure.
- **Pin Node runtime version:** `tests/README.md` lines 7-10 document Node 24.12.0 because Node 20 intermittently segfaulted.

## The gate

No automated GitHub Actions test gate runs on PRs (`.github/workflows/publish.yml` only publishes releases). Enforcement relies on the maintainer running local `pytest`, Node 24, and isolated Chrome E2E suites per `AGENTS.md` and `docs/E2E_TEST_STRATEGY.md`.

## Use it in your own project

At most three, smallest first.

- **Lock shipped node and input IDs in a committed manifest**, and fail tests whenever a shipped ID or input order changes without `io.NodeReplace`. Ask: *"Create a node-manifest.json lockfile from our live V3 schemas and fail our test script if any shipped node ID or input order shifts."*
- **Test input non-mutation and failure cleanup** for every `LATENT` / `IMAGE` / `MASK` node (`torch.equal` before/after, `latent` dict identity). Ask: *"Add a test proving this node never mutates the cached input dict or tensors it receives."*
- **Add a V3 schema snapshot parity test** whenever modifying or migrating an existing node so `/object_info` / `get_v1_info` types don't accidentally flip (e.g. `int` -> `float`). Ask: *"Verify our node's serialized schema types haven't drifted."*
