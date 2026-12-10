---
title: The public MCP server lives in mcp/, not in tools/
kind: decision
status: accepted
created: 2026-12-10
updated: 2026-12-10
scope: this workspace
---

# The public MCP server lives in `mcp/`, not in `tools/`

## Context

`teardown-lab` is a repository X-ray tool with a stdio MCP server, a CLI, a Claude Code plugin and its own tests. It grew inside the private workspace. Its code and studies are safe to publish, and the public workspace is the one place that should hold them.

Two rules shaped the placement. `tools/` is standard-library Python only, so the workspace still runs from a USB drive on a fresh machine. And a new top-level folder needs a decision record.

## Decision

The runnable server lives in `mcp/teardown-lab/`. It holds `core/`, `bin/`, `plugin/`, `tests/`, `templates/`, `evals/` and its own `pyproject.toml` and `uv.lock`. `uv sync` builds a local `.venv` with Python 3.12 and the four dependencies (`mcp`, `tree-sitter`, `tree-sitter-language-pack`, `fastembed`).

`tools/` keeps its standard-library rule. `check.py` scans `mcp/` for personal absolute paths, secrets, line endings and reserved file names, but does not require frontmatter or an index line there: the package has its own README and test suite.

The 21-lens dissection suite and the 6 read-only agents ship inside the package, in `mcp/teardown-lab/skills/` and `mcp/teardown-lab/agents/`. They are the tool's own working payload, not the workspace's general agent kit, so `agentkit/` stays the one source for skills that are installed for every project.

## Rejected

- **A separate `teardown-lab` repository:** splits the public material across two places and gives the workspace a second toolchain to maintain.
- **`tools/teardown-lab/`:** needs `pip install` or `uv sync`, which breaks the one-command, stdlib-only rule that decision 0007 protects.
- **`agentkit/teardown-lab/`:** that folder is for skills, agents, hooks and workflows, not a server package.
- **A package at the repo root:** a second `pyproject.toml` at the top level would compete with the workspace's own entry points and clutter the shell.

## Consequences

Easier: one public clone gives a reader the server, the studies and the method. The private lab keeps the harvested data and the deep suite. `check.py` covers the new folder for leaks without forcing workspace frontmatter onto the package.

Harder: the package is copied from the private source, so a fix must be applied in both places until a sync target exists. `uv sync` is a second toolchain next to the stdlib `tools/`, and a stale `.venv` is possible because it is gitignored.
