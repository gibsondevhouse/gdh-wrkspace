# templates/

One starting point per kind of file. Nothing in this workspace is written from a blank page: `python tools/new.py` copies the template, fills the frontmatter and adds the index line.

| Template | Creates | Lands in |
|---|---|---|
| `guide.md` | A guide: how something works and how to do it well | `knowledge/<topic>/` |
| `standard.md` | A standard: numbered requirements, each checkable | `knowledge/<topic>/` |
| `checklist.md` | A checklist: one line per item | `knowledge/<topic>/` |
| `runbook.md` | A runbook: exact steps under time pressure | `knowledge/<topic>/` |
| `reference.md` | A reference: facts, tables, no argument | `knowledge/<topic>/` |
| `study.md` | A study of someone else's repo | `studies/<owner>__<repo>/note.md` |
| `playbook/testing.md`, `practices.md`, `judgment.md` | The reusable part of a study | `studies/<owner>__<repo>/playbook/` |
| `skill/SKILL.md` | A skill (same as `agentkit/skills/_template/`) | `agentkit/skills/<name>/` |
| `agent.md` | An agent definition | `agentkit/agents/` |
| `hook.md` | A hook definition | `agentkit/hooks/` |
| `workflow.md` | A workflow's description | `agentkit/workflows/` |
| `project-brief.md` | One of your own projects, for agents building its suite | `private/projects/<project>/brief.md` |
| `friction.md` | What agents keep getting wrong on a project | `private/projects/<project>/friction.md` |
| `changelog.md`, `progress.md` | A project's shipped work and its current state | `private/projects/<project>/` |
| `profile.md` | A developer or team, on the rubric, with evidence | `private/people/<handle>/profile.md` |
| `dossier.md` | A developer by discipline, with evidence | `private/people/<handle>/disciplines/<discipline>.md` |
| `xp-profile.md`, `inventory.md`, `backlog.md`, `growth-note.md` | You | `private/xp/` |
| `tool-inventory.md` | Which agents are on a machine and where each loads files | `private/config/` |

Decisions start from `decisions/TEMPLATE.md`. A project's own `AGENTS.md` starts from `agentkit/instructions/baseline.md`.

## Rules

- A template carries the same frontmatter the finished file will, with placeholder values. `new.py` fills `title`, `created`, `updated`.
- Change a template and every future file changes. That is the point. Changing a template is not a decision; changing what *kinds* exist is.
- Keep placeholders in angle brackets: `<what goes here>`.
