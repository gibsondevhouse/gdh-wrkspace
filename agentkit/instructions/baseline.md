# <Project>: rules for agents

<!--
Template notes. Delete this comment before installing.
- Stored as <private_root>/projects/<project>/instructions.md (the project's suite) and installed as
  the project's AGENTS.md by `python tools/sync.py push <project> --apply`. The gear-up skill starts a
  project's rulebook from this file. <private_root> is machines.<hostname>.private_root in
  config/settings.local.json; when unset, it is this workspace's private/ folder.
- Never paste rules from another repo. At most ten rules to start; add one each time the same
  mistake happens twice.
- It is loaded into every session, so every line costs context on every task. Keep it to facts and
  constraints that are always true. A procedure with steps belongs in a skill.
- Delete any section that has nothing real to say.
- The six parts this file installs the first of are explained in knowledge/ai-agents/the-system.md.
-->

Entry point for any coding agent working in this repository.

## What this is

One paragraph: what the project does, the stack, and the one thing an agent most often gets wrong about it.

## Layout

- `path/`: what lives there.
- `tests/`: where tests are and how they are organised.
- `generated/`: built or generated files that must not be edited by hand, and what regenerates them.

## Run and verify

```
the exact install command
the exact run command
the exact fast test command
```

## Done means checked

- Never say a task is done until the check command passes on the final state of the files. Show its output. Report only checks you ran.
- A failing check is fixed, never skipped, silenced or deleted.
- New behavior gets a test in the same change.
- Review your own change against this file before handing it over.

## Contracts a change must keep

Each one is a rule, then the test or check that enforces it.

1. **Name.** The rule. Enforced by `tests/the_test`.
2. **Name.** The rule. Not enforced by a test: check it by hand.

## Decisions already made

Do not reopen or "improve" these.

- The decision, and the reason if it fits on the line.

## When a mistake repeats

When the user corrects the same mistake twice, add a rule here. When a script can catch it, add a check to the check command.

## Needs my approval first

- Installing or upgrading a dependency.
- Deleting files, rewriting git history, pushing.
- Anything that touches production data or a paid service.

## Secrets

Where they live, and that they are never logged, printed or committed.

## Plans and git

Where plans live. How branches and commits are named. What one commit should contain.

## Docs to update with a change

- `the_doc`: when it must change.

## Skills

| Skill | Use for |
|---|---|
| `skill-name` | The one-line job |
