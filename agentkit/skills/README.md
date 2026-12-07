# agentkit/skills/

Skills you maintain. One folder per skill, following the [Agent Skills specification](https://agentskills.io).

```
skills/
  _template/            copy this to start a new skill
  <name>/
    SKILL.md            frontmatter (name, description) + instructions, under 500 lines
    references/         long material the skill points to, loaded only when needed
    scripts/            helper scripts the skill runs; stdlib Python preferred
    evals/              test prompts and expected outcomes, if you have them
  SOURCES.md            skills someone else maintains, and how to install them
```

## House rules on top of the specification

- `name`: 1 to 64 characters, lowercase letters, digits and hyphens, identical to the folder name.
- `description`: what the skill does, then `USE FOR:` the situations that should trigger it, then `DO NOT USE FOR:` naming the skill to use instead. At most 1024 characters.
- Keep `SKILL.md` under 500 lines. End with `## Gotchas` and `## Verify`.
- A skill generated from a study records `source_repo`, `source_commit` and `generated` under `metadata`.
- No absolute paths. A skill that needs a path reads it from `config/settings.local.json`.

## Skills

Grouped by the moment they are used. Each skill's `description` names its neighbours, so an agent picks the right one.

### The workspace loop (study, grow, install)

| Skill | Job |
|---|---|
| `setup-brain` | First run on a machine or drive: settings, the private overlay, a self-assessment, the first XP profile. |
| `teardown` | Study someone else's repo into `studies/<owner>__<repo>/` with a playbook; people go to the private overlay. |
| `onboard-dev` | Teardown plus how the team takes contributions, and a skill for PRs that get merged. |
| `grow-my-brain` | Study the owner's own projects: skills from what repeats, backlog checked, profile updated from commits. |
| `gear-up` | Install the next missing part of the working system into one of the owner's projects. One part per run. |
| `my-dev-xp` | Growth note, backlog, inventory and scores; and, on request, the guide or skill that closes a backlog item. |
| `tell-me-about` | Write an educational guide into `knowledge/<topic>/`, indexed, with an optional `.docx` copy. |

### Working on a project (review, promote, audit)

| Skill | Job |
|---|---|
| `scope-recalibration` | Compare a branch against its ticket; decide what to keep, split or revert. |
| `security-gate` | Pre-merge security checklist, pass / fail / n/a per item. |
| `self-review` | The solo review gate: criteria, cold read, security gate, adversarial pass, checks run, promote or park. |
| `branch-promotion` | The `main -> dev -> stable` flow and its rules. |
| `code-reality` | Reconcile tracker, written state, GitHub and disk; fix the progress log. |
| `tech-debt-audit` | Find and rank debt; write a phased plan into the project's private audits. |
| `security-skill-gap` | Turn security findings into preventative skills, guides and an audit closure. |

Every path a skill writes to is relative to this repo, or comes from `config/settings.local.json` (`private_root`, `docs_export`, `projects`). Tracker-specific tool names appear only inside an "If you use Linear" line.

## Install

```
python tools/sync.py status          # compare, change nothing
python tools/sync.py push --apply    # copy out to every agent folder for this machine
python tools/sync.py pull --apply    # bring back edits made in an installed copy
```
