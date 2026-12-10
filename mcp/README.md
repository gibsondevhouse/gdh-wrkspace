# mcp/

The public MCP server. `teardown-lab/` is a local-first repository X-ray and card library that any MCP client can call: Claude Code, Claude Desktop, Antigravity, or any other stdio client.

- [teardown-lab](teardown-lab/README.md) — what it does, how to run it, and the 9 tools.
- [Developer and architecture README](teardown-lab/DEV_README.md) — modules, schemas and internals.

It is not in `tools/` because `tools/` is standard-library Python only, and this server has real dependencies (`mcp`, `tree-sitter`, `fastembed`). The package builds its own `.venv` with `uv`. See [decision 0014](../decisions/0014-the-public-mcp-lives-in-mcp.md).

## Quick start

```bash
cd mcp/teardown-lab
uv sync
./bin/lab doctor --json
claude mcp add --scope user teardown-lab -- "$PWD/bin/lab-mcp"
```

The server keeps its data in `~/.teardown-lab` unless `TEARDOWN_LAB_HOME` points at a workspace root. On a fresh clone, `doctor` reports `workspace: false` until a library exists. See the [user guide](teardown-lab/README.md).
