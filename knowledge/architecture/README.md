# knowledge/architecture/

How systems are shaped, and the trade-offs between shapes.

## Belongs here

- Repo structures: polyrepo, monorepo, hybrid, monolith.
- Service and module boundaries, request identity across boundaries.
- Branching and promotion models.
- Data modeling and search design at the architecture level.

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [Repo structures for multi-domain apps](repo-structures-multi-domain-apps.md) — Polyrepo, monorepo, hybrid and monolith compared for apps served across subdomains.
- [Git branching and Cloudflare Pages promotion](git-branching-and-cloudflare-promotion.md) — The `main -> dev -> stable` model, its hosting mapping, and the promotion commands.

## Adding a document

```
python tools/new.py guide architecture "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
