# knowledge/backend/

Servers, APIs, workers and the code that runs them.

## Belongs here

- API design and envelopes.
- Auth and session implementation (the pitfalls are in `security/`; the build is here).
- Background jobs, queues, rate limits.
- Key-less and embed-first integration patterns.

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [YouTube embed-first viewer without an API key](youtube-embed-first-viewer-without-api-key.md) — A shelf service that plays through YouTube's embed and syndicates via oEmbed and RSS, with no key, no quota and no scraping.

## Adding a document

```
python tools/new.py guide backend "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
