---
title: Cloudflare Workers endpoint security (contact forms and small APIs)
kind: checklist
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - shinjuterasu/security/cloudflare-workers-endpoint-security.md
tags: [cloudflare, workers, forms, rate-limiting, secrets]
---

# Cloudflare Workers endpoint security (contact forms and small APIs)

Threat checklist for public Workers endpoints (a Worker is a small serverless function running on Cloudflare's edge). Written for a static marketing site's contact form and mailing-list signup; reusable for any small public API.

## Threat list for a contact form

| Threat | Defense |
| --- | --- |
| Bot spam floods | Cloudflare Turnstile (a CAPTCHA alternative) on the form; verify the token server-side (`siteverify`) per request |
| Abuse/DoS of the endpoint | Rate limit per IP (Workers Rate Limiting binding or KV counter); low ceiling: a human sends a handful of messages |
| Email header injection | Never interpolate user input into `To:`/`From:`/`Subject:` raw headers; use the mail API's structured fields; strip newlines from any value that does end up in a header |
| XSS via echoed content | Don't reflect submitted content into HTML responses; if a notification email renders HTML, escape user fields |
| Oversized payloads | Enforce `Content-Length`/body size cap (a few KB) and field length caps before parsing |
| Secrets leakage | Mail-provider API key lives in a Worker secret binding (`wrangler secret put`), never in code, never `PUBLIC_*` |
| Cross-site posts | Check `Origin` against your own domain on POST; return 403 otherwise |
| Enumeration/log injection | Return the same generic success either way; log structured fields, not raw concatenated input |

## Mailing list signup extras

- **Double opt-in:** send a confirmation link rather than subscribing the address directly; otherwise your form is a harassment tool (anyone can subscribe anyone).
- Treat the list provider's API key like the mail key: secret binding, least scope.
- Store nothing yourself if the provider stores it; fewer PII (personal data) obligations.

## Bindings and config rules (`wrangler.jsonc`)

- Secrets via `wrangler secret put NAME` (or dashboard), read as `env.NAME`. Plain `vars` are for non-secret config only; they end up in config files and dashboards.
- Anything prefixed `PUBLIC_` in SvelteKit is compiled into the client bundle. Grep the built output for the first characters of a key if unsure whether it leaked.
- Re-run the Wrangler types generator after `wrangler.jsonc` changes so `worker-configuration.d.ts` matches reality.

## Verification checklist (before marking the endpoint done)

- [ ] Turnstile verified server-side; request without a valid token → 400.
- [ ] Rate limit demonstrated with a loop of curl requests → 429.
- [ ] Newline in the "name" field does not alter email headers (send a test).
- [ ] `curl -X POST` from a foreign `Origin` → 403.
- [ ] Key absent from repo, bundle, and logs (`grep -r` the dist output).
- [ ] Body over the size cap → 413/400 without parsing.

## If something fails

Fix before merge; the endpoint is public from its first deploy. See [Web security baseline](web-security-baseline.md) for the headers the response should also carry.
