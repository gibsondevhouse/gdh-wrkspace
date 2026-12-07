---
title: Hook: <hook-name>
kind: reference
status: draft
created: YYYY-MM-DD
updated: YYYY-MM-DD
---

# Hook: <hook-name>

A hook runs a command at a fixed point in every session, whether or not the agent remembers the rule.

- **Enforces:** <the rule, in one sentence>
- **Replaces:** <the line in the instructions file this makes unnecessary, or "nothing">. Remove that line once the hook is installed.
- **Runs:** <after a file edit | when the agent finishes a turn | at session start>
- **Command:** `<the exact command>`, run from the project root. Standard library only.
- **On failure:** <what the agent is told, and what it should do next>
- **Cost:** <how long it takes>. It runs every time, so it must be fast and print nothing when it passes.
- **Never:** <network calls, deletes, edits outside its scope>

## Install

Hooks are installed by hand. Ask before editing a settings file: it also holds other tools' hooks and permissions.

### Claude Code

Project file `.claude/settings.json`. Merge into the existing `hooks` object.

```json
{
  "hooks": {
    "Stop": [
      { "hooks": [{ "type": "command", "command": "<the exact command>", "timeout": 60 }] }
    ]
  }
}
```

For "after a file edit", use `PostToolUse` and add `"matcher": "Edit|Write"` beside `"hooks"`. Exit code 2 sends the command's stderr back to the agent; any other non-zero code is shown to you only.

### Other agents

| Tool | File | Notes |
|---|---|---|
| Antigravity | project `.agents/hooks.json` | Each top-level key is a hook name; same event shape as Claude Code; replies with JSON on stdout |
| Codex | user `~/.codex/hooks.json` | Applies to every project, so the command must do nothing outside this one; edit matcher is `Edit|Write|apply_patch` |

## Test

- **It fires:** <the action that should trigger it, and what you see>
- **It blocks:** <how to make the check fail on purpose, and what the agent does in response>

## Installed

| Date | Tool | File edited |
|---|---|---|
| | | |
