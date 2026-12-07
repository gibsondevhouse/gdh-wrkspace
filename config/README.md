# config/

Settings. `settings.example.json` ships. Copy it to `settings.local.json`, which git ignores, and fill it in.

| Field | What to put |
|---|---|
| `me.handle` | Your GitHub handle, or any name you go by. Used to name your own projects' folders. |
| `me.identities` | Every name and email you have committed under, so your own commits are recognized. |
| `machines.<hostname>` | One entry per computer. `hostname` prints the name. |
| `machines.<hostname>.private_root` | Optional: the folder that holds your private `people/`, `projects/`, `xp/`. Defaults to this repo's own `private/`. Set it when your private workspace is its own repo. |
| `machines.<hostname>.skill_targets` | Optional: folders your agents load user-level skills from on that machine; `~` is expanded. Without it, `sync.py` uses its built-in list for the common agents. |
| `machines.<hostname>.agent_targets` | Same, for agent definitions. Optional. |
| `machines.<hostname>.projects` | Your own projects on that machine: short name, then path. Used by `sync.py` to install a project's suite. |
| `machines.<hostname>.docs_export` | Optional: where a skill that exports `.docx` or `.pdf` copies should write. |

Per-machine, because drive letters and home folders differ. One file travels with the drive; each machine reads its own entry. A machine with no entry is skipped, never guessed.

Anything that would differ per machine goes here, never in a document or a skill.
