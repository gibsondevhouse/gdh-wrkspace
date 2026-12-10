---
name: security-auth-dissect
description: "Deep application security teardown covering per-route AuthN/AuthZ, session/cookie/JWT flags, OAuth account linking and email_verified trust, post-login redirect validation, forged-header trust (X-Forwarded-*, X-Client-Id), timing-safe secret checks, SQLi/innerHTML sinks, and CSP/CORS headers. USE FOR: auditing auth, session, and trust boundaries in cloned web/API repos. DO NOT USE FOR: pre-merge diff checks on your own branch (use security-gate) or MCP tool annotations (use mcp-server-dissect)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Security auth dissect

Reverse-engineers a repository's authentication, authorization, session management, header trust, and injection-sink defenses to identify strong patterns and structural vulnerabilities.

## When to use

- When dissecting a web application, API server, auth service, or full-stack repo.
- After cached scan artifacts exist in `_sandbox/scans/<owner>__<repo>/`.

## Inputs and cached scan bootstrap

Before reading source files, load the cached scan outputs from `_sandbox/scans/<owner>__<repo>/`:

1. Read `_sandbox/scans/<owner>__<repo>/skeleton.txt` to locate route tables, auth middleware, OAuth callbacks, session stores, database queries, and security headers.
2. Read `_sandbox/scans/<owner>__<repo>/hubs.json` to find central request-context, auth-guard, and crypto/token utilities.
3. Read `_sandbox/scans/<owner>__<repo>/token_map.json` and honor its skip list so minified assets and lockfiles are excluded.
4. Pin `source_commit` via `git -C <stage>/<owner>__<repo> rev-parse HEAD`.

## Steps

### 1. Map AuthN/AuthZ per route and middleware order

Trace request flow from ingress to route handler:

- Inventory public vs authenticated vs admin/privileged routes and verify whether auth is deny-by-default or opt-in per handler.
- Check middleware ordering: rate limiting, CORS, body parsing, auth extraction, CSRF protection, and object-level authorization (IDOR/tenant scoping).
- Spawn `security-boundary-auditor` on `<stage>/<owner>__<repo>` for an independent read-only audit of trust boundaries, headers, secrets, and sinks.

### 2. Audit sessions, cookies, JWTs, and secret comparisons

Inspect credential and token handling:

- **Cookies**: verify `HttpOnly`, `Secure`, `SameSite` (`Lax`/`Strict`), domain/path scoping, and rotation on login/privilege change.
- **JWTs**: check algorithm pinning (rejecting `alg: none` and HS/RS confusion), `iss`/`aud`/`exp` validation, and key rotation/revocation.
- **Secrets**: verify API keys, webhook signatures, and password/token checks use constant-time comparison (`crypto.timingSafeEqual`, `hmac.compare_digest`) rather than `===`/`==`.

### 3. Inspect OAuth linking, redirects, and forged-header trust

Check common identity and proxy boundary traps:

- **OAuth account linking**: verify whether linking by email requires `email_verified === true` (and trusted issuer) to prevent account takeover.
- **Post-login redirects**: check `next` / `redirect_uri` / `returnTo` validation against strict allowlists or same-origin relative paths (blocking `//evil.com` or `javascript:`).
- **Forged headers**: trace `X-Forwarded-For`, `X-Forwarded-Host`, `X-Real-IP`, and custom identity headers (`X-Client-Id`, `X-User-Id`). Verify they are trusted only behind an explicitly configured trusted-proxy hop count or stripped at ingress.

### 4. Trace injection sinks and browser security headers

Search for high-risk sinks and transport policies:

- **SQLi / Command / Path**: check for string-interpolated SQL, shell `exec` with user input, and unnormalized `path.join` traversal.
- **XSS / DOM sinks**: audit `innerHTML`, `dangerouslySetInnerHTML`, `eval`, template raw-HTML helpers, and SVG/file upload rendering.
- **CSP / CORS**: inspect `Content-Security-Policy` (avoiding `unsafe-inline`/`unsafe-eval` where claimed), `Access-Control-Allow-Origin` reflection with `Credentials: true`, and HSTS/frame protections.

### 5. Record findings and extraction candidates

Write findings into `repos/<owner>__<repo>/teardown.md` (Security & Auth section) and `repos/<owner>__<repo>/playbook/security-auth.md`:

- Cite `source_commit`, `file:line`, and concrete control or gap status (`enforced`, `partial`, `missing`).
- Include a route & middleware coverage table (`Route/Group`, `AuthN`, `AuthZ/IDOR`, `Middleware Order`, `Path:Line`).
- Include a credential & header trust table (`Control: Cookie|JWT|OAuth|Redirect|Headers|TimingSafe`, `Status`, `Details`, `Path:Line`).
- Include a sink & browser-policy table (`Sink/Header: SQLi|Exec|Path|DOM|CSP|CORS`, `Status`, `Mitigation`, `Path:Line`).
- List concrete **skill extraction candidates** and **agent extraction candidates**:
  - Skill candidates: e.g., OAuth/redirect hardening checklist, trusted-proxy header-stripping pattern.
  - Agent candidates: e.g., `security-boundary-auditor` specializations for route auth coverage and sink scanning.
  - For each candidate, record trigger, scope, and source `file:line` evidence.

## Output structure

Organize `repos/<owner>__<repo>/playbook/security-auth.md` with these sections:

- `## Route AuthN/AuthZ and middleware order`: deny-by-default coverage, IDOR checks, and mount sequence.
- `## Sessions, cookies, JWTs, and secrets`: flag/algorithm checks and constant-time comparisons.
- `## OAuth, redirects, and header trust`: `email_verified` gating, allowlists, and proxy-header stripping.
- `## Injection sinks and browser policies`: SQL/exec/path/DOM sinks and CSP/CORS configuration.
- `## Extraction candidates`: ranked skills and agents with trigger, scope, and `file:line` citations.

## Gotchas

- Never extract, print, or store real secret values if any are accidentally committed in the repo; record only `file:line` and secret type.
- Middleware registered after a router mount or `next()` fallthrough often leaves sibling routes unprotected; always trace the actual mount order.
- Never run exploits or active probes against live endpoints; this is a static teardown.

## Verify

1. `repos/<owner>__<repo>/teardown.md` and `playbook/security-auth.md` record `source_commit` and cover AuthN/Z, cookies/JWTs, OAuth/redirects, header trust, timing-safe checks, sinks, and CSP/CORS with `file:line` evidence.
2. Concrete skill and agent extraction candidates are listed.
3. Zero personal absolute paths appear in the generated notes.
