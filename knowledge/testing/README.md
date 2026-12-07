# knowledge/testing/

What to test, how much, and what to leave alone on purpose.

## Belongs here

- Testing standards by project class.
- Test strategy and coverage reasoning.
- Judgment calls on what not to test, with evidence.

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [Testing standards by project class](testing-standards-by-project-class.md) — Three project classes (static site, data-backed app, local-first tool) and exactly what tests each owes; every repo declares its class in its brief.

## Adding a document

```
python tools/new.py guide testing "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
