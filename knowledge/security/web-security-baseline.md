---
title: Web security baseline (headers, CSP, cookies, CORS)
kind: standard
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - shinjuterasu/security/web-security-baseline.md
tags: [headers, csp, cookies, cors, cloudflare]
---

# Web security baseline (headers, CSP, cookies, CORS)

The minimum every web property you deploy ships with, and why each piece exists. The quick reference at the end doubles as a pre-merge checklist.

## What it is / core concepts

- **Security headers** tell the browser to refuse classes of attack (framing, MIME sniffing, leaky referrers) regardless of bugs in your markup.
- **CSP (Content-Security-Policy)** is an allowlist of where scripts, styles, and connections may come from. It is the backstop that turns an injected `<script>` from a compromise into a console error.
- **Cookie flags** control who can read and send a cookie. On a multi-subdomain apex like `*.example.com` (one domain hosting several apps on subdomains) the `Domain` attribute is the sharpest knife.
- **CORS (Cross-Origin Resource Sharing)** controls which *other origins'* JavaScript may read your responses. It is not an authentication mechanism.

## The baseline (every deployed property)

On Cloudflare Pages, ship a `_headers` file in the build output (`static/_headers` in SvelteKit). For a Python API (FastAPI or similar), a small security-headers middleware that sets the same five headers on every response is the equivalent.

```
/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  Content-Security-Policy: default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'
```

Tune CSP per site, never delete it. Two working levels:

| Level | Fits | Example |
| --- | --- | --- |
| Static allowlist CSP | Static sites, mostly-static Pages apps (a marketing site, a coming-soon page) | The `_headers` block above |
| Nonce-based strict CSP | Apps rendering user-influenced content or inline scripts | `script-src 'nonce-…' 'strict-dynamic'` (a nonce is a random value generated per response; only scripts carrying it run) |

`'unsafe-inline'` for styles is a pragmatic trade on Tailwind sites; `'unsafe-inline'` for **scripts** is never acceptable on a new property.

## Cookies on `*.example.com`: the Domain trap

- A cookie set with `Domain=example.com` is sent to **every subdomain**: one app's session cookie would reach `other-app.example.com` and anything else you later host. One XSS (cross-site scripting, injected script running in the page) on any subdomain can then exfiltrate it.
- Default (host-only, no `Domain` attribute) is correct unless you are deliberately building cross-subdomain SSO (single sign-on). Decide per cookie, in writing.
- Baseline flags for any session/auth cookie: `HttpOnly; Secure; SameSite=Lax; Path=/` (`SameSite=Strict` where no cross-site navigation needs it). `__Host-` prefix when host-only + Secure + no Domain: it makes the browser enforce the above.

## CORS rules

- No `Access-Control-Allow-Origin: *` on any endpoint that reads cookies or an Authorization header. The combination is rejected by browsers for credentials, and `*` on open data still invites scraping of things you meant to be same-origin.
- Echoing the request `Origin` back is equivalent to `*` unless validated against an allowlist. Allowlist exact origins.
- CORS does not protect writes: a cross-site form POST still lands. CSRF protection (cross-site request forgery: SameSite cookies + origin checks on state-changing routes) is separate and still required.

## Limits, gotchas and best practices

- Preview deploys (`*.pages.dev`, `preview.example.com`) also need `X-Robots-Tag: noindex` or Cloudflare Access (an identity gate in front of a hostname); the `_headers` file is where the former lives.
- `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'` overlap; ship both (older browsers read only the former).
- Test headers with `curl -sI https://site | grep -iE 'content-security|frame|nosniff|referrer'` and https://securityheaders.com before calling a launch ticket done.

## Quick reference

1. `_headers` (or middleware) exists and sets the five baseline headers.
2. CSP level chosen deliberately (allowlist vs. nonce) and `script-src` has no `'unsafe-inline'`.
3. Every auth cookie: `HttpOnly; Secure; SameSite`, host-only unless a decision record says otherwise.
4. No `*` (or echoed Origin) on credentialed CORS; CSRF handled separately.
5. Previews are `noindex` or behind Access.

## See also

- [Auth and sessions pitfalls](auth-and-sessions-pitfalls.md)
- [Trust boundaries and request identity](trust-boundaries-and-request-identity.md)
