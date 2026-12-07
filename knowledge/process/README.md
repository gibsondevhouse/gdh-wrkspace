# knowledge/process/

How work moves from idea to done, especially when you are the only engineer.

## Belongs here

- Definition of done.
- Review gates for solo work.
- The baseline every repo must have.
- Cadences: weekly, monthly, quarterly.

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [Definition of done](definition-of-done.md) — The six conditions a ticket must meet before it is Done, so every review skill references one definition.
- [Solo review gate](solo-review-gate.md) — What "In Review" means on a one-person team: six steps, two exits (promote or park), stale after 3 days.
- [Repo baseline](repo-baseline.md) — The eight things every repo you own must have: conventions pair, declared test class, README, branch flow, media policy, secrets hygiene, formatter, project log.
- [Cadence](cadence.md) — The weekly, monthly, per-incident and quarterly rhythm that keeps a solo practice honest, and what each moment produces.

## Adding a document

```
python tools/new.py guide process "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
