# knowledge/ai-agents/

Working with coding agents: how to make a casual request produce careful work.

## Belongs here

- The system around agents: rulebooks, checks, proof of done, skills, memory, the loop.
- Rubrics for scoring repos, developers and yourself on the same dimensions (with a version and a changelog).
- The shape of a tool inventory: which agents, where each loads skills, agents and hooks. The per-machine contents are private.
- Patterns for writing skills, agent definitions and instruction files.

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [The system](the-system.md) — The six parts (rulebook, checks, proof of done, skills, memory, the loop) that make a casual request to a coding agent produce careful work, and the judgment no system holds.
- [Rubric](rubric/rubric.md) — The versioned 1-to-5 yardstick with eight dimensions for scoring repos, developers, teams and yourself; every score cites evidence or is `n/a`.
- [Rubric changelog](rubric/CHANGELOG.md) — What changed in each rubric version and which versions' scores stay comparable.

## Adding a document

```
python tools/new.py guide ai-agents "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
