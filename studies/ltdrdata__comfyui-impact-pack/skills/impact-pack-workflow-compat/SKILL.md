---
name: impact-pack-workflow-compat
description: "Protects saved ComfyUI workflows when adding, editing, or migrating nodes to V3 in Impact Pack. USE FOR: adding a new node, changing inputs/widgets, or migrating a V1 node to V3 in ComfyUI-Impact-Pack. DO NOT USE FOR: pure wildcard unit tests under tests/wildcards/ (run pytest with tests/pytest.ini instead)."
metadata:
  source_repo: "ltdrdata/ComfyUI-Impact-Pack"
  source_commit: "e136e628d0113985afb8cf0a15e53af33e95bf11"
  generated: "2026-12-05"
  created: "2026-12-05"
  updated: "2026-12-07"
---

# Protect saved workflows when changing Impact Pack nodes

Prevents silently shifting serialized `widgets_values`, breaking downstream packs that call `Node().doit(...)`, or corrupting ComfyUI's cached tensors/latents.

## Before you start

- Read `AGENTS.md` (workflow compatibility + validation catalog rules).
- Run `tests/test_e2e_widget_catalog.py` against the unchanged `tests/workflows/all-impact-nodes.widgets.json` baseline before adding a node (`AGENTS.md` lines 15-17).

## Steps

1. **Preserve widget names and order:** Never rename, reorder, or insert widgets on shipped nodes (`AGENTS.md` lines 3-11; commit `31692344`).
2. **Keep V1/V3 parity when migrating:** Subclass `ImpactNode(io.ComfyNode)` (`modules/impact/node_base.py`) so `Node().doit(...)` keeps working, and record `/object_info` + run outputs in `tests/v1_node_info.json` and `tests/v1_node_runs.json` (`tests/test_v3_nodes.py`, commit `f5df519c`).
3. **Never mutate cached inputs:** Copy `latent` dicts and clone tensors/lists before modifying them, and clear temporary state in `finally:` (`tests/test_node_inputs.py`, commit `4c878bb8`).
4. **Update the catalog via real Chrome Export (not hand-edited JSON):** Add new nodes once via UI search and native Export, verifying both positional and named widget restoration (`AGENTS.md` lines 23-32).

## Gotchas

- Never regenerate `tests/workflows/all-impact-nodes.widgets.json` when a test fails; fix the node first (`AGENTS.md` lines 18-22).
- Never let `pytest` collect `__init__.py` when running standalone wildcard unit tests — `__init__.py` starts a background thread and requires ComfyUI (`tests/pytest.ini` line 2).
- JSON serialization distinguishes `int` from `float` (`7` vs `7.0`); `test_v3_nodes.py` line 66 fails if a V3 schema changes a default's numeric type.

## Verify

```powershell
# Pure unit tests (no ComfyUI needed)
pytest -c tests/pytest.ini

# V3 parity + input non-mutation tests (requires IMPACT_COMFY_ROOT)
pytest tests/test_v3_nodes.py tests/test_v3_node_runs.py tests/test_node_inputs.py -v
```
