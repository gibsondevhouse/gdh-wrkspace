# teardown-lab Plugin

Distributable Claude Code plugin for `teardown-lab`: static repository X-ray, hybrid FTS5 + fastembed pattern search, host-agent card judging, and Gold Shelf harvesting.

## Structure

- `.claude-plugin/` — Plugin manifest (`plugin.json`).
- `skills/` — `teardown-harvester` skill instructions.
- `hooks/` — PreToolUse install-guard hook (`hooks.json`, `guard_install.py`).
- `scripts/` — Cross-platform MCP launcher (`launch_mcp.py`).
- `LICENSE` — MIT License.
