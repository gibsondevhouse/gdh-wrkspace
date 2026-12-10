# Install Guard Hook (`guard_install.py`)

Claude Code `PreToolUse` hook (and standalone CLI guard) that prevents unbaselined or out-of-stage package installations and build executions inside `clones/`.

## What it enforces

When a shell command invokes a package manager or build/execution runner (`npm`, `pnpm`, `yarn`, `bun`, `npx`, `pnpx`, `bunx`, `uv`, `uvx`, `pip`, `pip3`, `pipx`, `poetry`, `pipenv`, `pdm`, `cargo`, `go`, `make`, `gmake`, `cmake`, `ninja`, `just`, or `python -m pip` / `setup.py` / `./configure` / install scripts) with a mutating or executing verb (including `npm i`, bare `yarn`, `npx`, `uvx`, `go get`, `make`, `cargo build`) inside `clones/`:

1. **`clones/staging/`:** Blocked (`exit 2`). Staging clones must stay clean at pinned `HEAD`.
2. **Root clones (`clones/<owner>__<repo>/`):** Blocked (`exit 2`). Move the clone into `active-teardown/` first.
3. **`clones/active-teardown/<slug>/` without a baseline:** Blocked (`exit 2`) unless `clones/_sandbox/baselines/active-teardown--<slug>.json` exists.
4. **Malformed or empty hook stdin payload:** Blocked (`exit 2`, fail-closed).
5. **Baselined `active-teardown/<slug>/` or `contributing/`:** Allowed (`exit 0`).

## Input / output contract

- **Stdin:** Claude Code `PreToolUse` JSON payload:
  ```json
  {
    "tool_name": "Bash",
    "tool_input": {
      "command": "pnpm install"
    }
  }
  ```
- **CLI check mode:** `python3 .claude/hooks/guard_install.py --check "npm i" --cwd clones/staging/foo__bar`
- **Exit `0`:** Command is allowed.
- **Exit `2`:** Command is blocked (or payload is invalid/fail-closed); reason is written to `stderr`.

## Synced installation in `clones/.claude/`

`hooks/guard_install.py` and `settings/settings.json` are managed by `tools/sync.py` via `destinations.json`:
- `hooks` -> `.claude/hooks` (syncs `guard_install.py`; keeps `guard-install.md` in the suite)
- `settings` -> `.claude` (syncs `settings.json` using portable `${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/guard_install.py`, ignoring `settings.local.json`)
