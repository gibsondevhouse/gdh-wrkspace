# agentkit/

Everything a coding agent loads, in one place. This is the **source**. `python tools/sync.py push --apply` installs it into each agent's user-level folder on this machine, as listed under `machines.<hostname>.skill_targets` in `config/settings.local.json`. Never edit an installed copy; `sync.py pull` brings accidental edits back.

| Folder | Holds | One file looks like |
|---|---|---|
| [`skills/`](skills/README.md) | Skills per the Agent Skills specification | `skills/<name>/SKILL.md` |
| [`agents/`](agents/README.md) | Agent definitions: a helper with one job | `agents/<name>.md` |
| [`hooks/`](hooks/README.md) | Hook definitions: a script a tool runs by itself | `hooks/<name>.md` |
| [`workflows/`](workflows/README.md) | Multi-step orchestrations | `workflows/<name>.*` |
| [`instructions/`](instructions/README.md) | Starting points for a project's `AGENTS.md` | `instructions/<name>.md` |

## Rules

- General only. A skill that is meaningless outside one project lives with that project (source in `private/projects/<project>/skills/`).
- Third-party skills are listed in [`skills/SOURCES.md`](skills/SOURCES.md), never copied here.
- No file here is named `AGENTS.md`, `CLAUDE.md` or `GEMINI.md`. Tools load those names automatically.
- Paths inside a skill come from `config/settings.local.json`, never from a hardcoded drive or home folder.
- `python tools/check.py` validates every skill's `name` and `description`.
