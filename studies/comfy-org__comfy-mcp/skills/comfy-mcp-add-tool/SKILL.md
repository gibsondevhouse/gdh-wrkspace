---
name: comfy-mcp-add-tool
description: "Adds or changes a tool in the comfy-mcp server so it stays a thin passthrough to comfy-cli, with its test, safety labels and docs in the same change. USE FOR: adding a tool to comfy-mcp, changing what a comfy-mcp tool sends to or returns from comfy-cli, fixing a tool bug, 'expose this comfy command over MCP', any edit to src/comfy_mcp/server.py that touches an @mcp.tool function. DO NOT USE FOR: preparing and opening the pull request (use comfy-mcp-prepare-pr), behavior that comfy-cli itself lacks (that is a change to Comfy-Org/comfy-cli, not this repo)."
metadata:
  source_repo: "Comfy-Org/comfy-mcp"
  source_commit: "42cf0d1ccec128c9c4c2056b8efa0317d30dc73e"
  generated: "2026-12-05"
  created: "2026-12-05"
  updated: "2026-12-07"
---

# Add or change a comfy-mcp tool

Produces a tool change the maintainers will not send back for breaking the thin-wrapper rule, and prevents the most natural mistake: building the behavior here instead of asking `comfy-cli` for it.

## Before you start

- Read `AGENTS.md` lines 9-29, the architecture rule and its three guardrails.
- Confirm `comfy-cli` already has a command that does the work. If it does not, stop: the change belongs in `Comfy-Org/comfy-cli`. Tell the user.
- Run `pytest -q` on unmodified `main` and keep the list of tests that already fail on this computer.

## Steps

1. Write the tool in `src/comfy_mcp/server.py` as a call to `_run_comfy(...)`. Global flags go before the subcommand. Return the `data` from the answer. Do not parse, rank or correct what `comfy-cli` returned.
2. If the value is in a sequence of commands, compose several `_run_comfy` calls. The verdict must still be `comfy-cli`'s own. `fetch_template` and `download_model` are the examples named in `AGENTS.md`.
3. Give the tool its safety labels (`types.ToolAnnotations`). Label for its worst action. A tool that can replace a file at a path the caller chooses is destructive. Add the tool's row to the pinned table in `tests/test_tool_annotations.py`.
4. If the tool can spend money, destroy local state, run third-party code, kill a process or expose the machine, it needs a confirmation prompt through `_elicit_approval`, with its own `_ApprovalWording`. Do not copy another tool's conditions: each gate mirrors what `comfy-cli` does for that command.
5. Write the test in the file for the tool's group under `tests/`. Fake `comfy-cli` with the shared fixtures in `tests/conftest.py` (`patched_run`, `patched_stream`, `patched_async_run`, `envelope`). Check the exact command line. For a bug fix, add a test that fails on the old behavior, on both the plain and the streaming path when both are affected.
6. To change a value in a test, patch the module that owns it (`monkeypatch.setattr(failure_log, ...)`), never `server`.
7. Update `README.md` and `AGENTS.md` if the tool set changed. Add a line under "Unreleased" in `CHANGELOG.md` if users will notice.
8. Run the three checks.

## Gotchas

- No HTTP library, ever: no `httpx`, `requests`, `aiohttp` or `urllib` calls to a server. Reaching a local process means running `comfy`.
- Do not add `comfy-cli` to the dependencies in `pyproject.toml`. It is left out on purpose (`pyproject.toml` lines 54-72).
- Two tools that look duplicated are usually duplicated on purpose. Merging them moves behavior out of `comfy-cli` (`.github/workflows/groom.yml` header).
- Nothing blocking may run inside an `async def`. The linter's `ASYNC` rules enforce it.
- A blind `except Exception` needs `# noqa: BLE001 - <reason>` with a real reason, or it fails lint.
- Fake credentials in test data must be written `https://<user>:<pass>@host`, or the secret scan fails the PR.
- No ticket numbers in code, comments or docs. `tests/test_hygiene.py` fails on them.

## Verify

```
ruff check .
ruff format --check .
pytest -q
```

All three pass, apart from tests that already failed on unmodified `main`. The diff contains no import of an HTTP library and no new entry in `dependencies`.
