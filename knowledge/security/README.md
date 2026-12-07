# knowledge/security/

Baselines, threat models and the pitfalls that keep recurring.

## Belongs here

- Web security baselines: headers, CSP, cookies, CORS.
- Trust boundaries and request identity.
- Endpoint checklists for serverless and edge functions.
- Client-side crypto essentials.
- Auth and session pitfalls.
- Safe rendering and safe SQL.
- A threat model template (filled examples are private).

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [Web security baseline](web-security-baseline.md) — The five headers, two CSP levels, cookie flags and CORS rules every deployed property ships with, plus a pre-merge quick reference.
- [Auth and sessions pitfalls](auth-and-sessions-pitfalls.md) — The edge cases an auth library leaves to you: redirect URIs, account linking, trust flags in creation hooks, OTP rate limits, session rotation, and a verification checklist.
- [Client-side crypto essentials](client-side-crypto-essentials.md) — What browser-side encryption actually protects, the WebCrypto parameters that matter, and how to keep keys in the browser.
- [Cloudflare Workers endpoint security](cloudflare-workers-endpoint-security.md) — Threat table and verification checklist for a public Worker endpoint: Turnstile, rate limits, header injection, origin checks, secret bindings.
- [Safe rendering and safe SQL](safe-rendering-and-sql.md) — The discipline that makes `innerHTML` templating and string-assembled SQL tolerable, the review greps, and when to refactor instead.
- [Threat model one-pager template](threat-model-template.md) — Seven headings to fill in one sitting: assets, actors, entry points, trust boundaries, top five risks, accepted risks, review triggers.
- [Trust boundaries and request identity](trust-boundaries-and-request-identity.md) — Why a header is a claim, not a credential: a worked forged-header example and three questions to ask before trusting any request value for identity.

## Adding a document

```
python tools/new.py guide security "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
