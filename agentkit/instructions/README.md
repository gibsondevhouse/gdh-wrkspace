# agentkit/instructions/

Starting points for a project's own rulebook, the file its agents read at the start of every session (usually installed as `AGENTS.md`, with `CLAUDE.md` importing it).

Files here are named by what they are for, never `AGENTS.md`: tools load that name automatically, and a template is not a rulebook.

| File | For |
|---|---|
| `baseline.md` | Any new repo. The six parts of the system, as the first rules a project needs. The `gear-up` skill starts a project's rulebook from it. |

A project's filled-in copy lives in `<private_root>/projects/<project>/instructions.md` (`private_root` from `config/settings.local.json`, defaulting to `private/`) and is installed into that project as `AGENTS.md` by `python tools/sync.py push <project> --apply`.
