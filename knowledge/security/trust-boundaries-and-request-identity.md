---
title: Trust boundaries and request identity
kind: guide
status: current
created: 2026-12-03
updated: 2026-12-07
sources:
  - shinjuterasu/security/trust-boundaries-and-request-identity.md
tags: [trust-boundary, headers, identity, proxy, cloudflare]
---

# Trust boundaries and request identity

Who is allowed to assert *who the user is*, and how to know whether a value in a request can be trusted. Written against a live finding in a Worker-backed app.

## What it is / core concepts

- A **trust boundary** is the line where data stops being controlled by you and starts being controlled by someone else. Everything arriving in an HTTP request (path, query, body, **and headers**) is on the attacker's side of that line unless a specific infrastructure layer guarantees otherwise.
- **Request identity** (the authenticated user) must be derived from a credential the client cannot forge: a signed session cookie, a verified JWT (JSON Web Token, a signed claim), or an identity header **injected by a proxy that also strips the client's copy**.

## The worked example (found 2026-12-03)

A Worker that sits behind an authenticating edge layer reads the user from a header:

```js
const owner = request.headers.get('x-authenticated-user-id');
if (!owner) return json({error: 'Sign in to access your characters.'}, 401);
```

The header is the *entire* authentication and authorization mechanism: `owner` scopes every DB read and write. This is safe **only** when every request path to the Worker passes through a trusted edge layer that (a) authenticates the user itself, (b) sets the header, and (c) **removes any client-supplied copy first**. If the Worker is ever reachable directly (its `workers.dev` URL, a route added later, a local port), anyone can send `x-authenticated-user-id: <any-user>` and own every account.

**Required action:** either replace it with a verifiable credential (signed cookie via an auth library, or Cloudflare Access and validate the `Cf-Access-Jwt-Assertion` JWT signature), or document the exact edge layer that strips/sets the header, verify the `workers.dev` route is disabled, and add a test that a forged header without the edge is rejected.

## How to reason about any incoming value

Ask three questions before trusting a request-derived value for identity or authorization:

1. **Who can set it?** Client-settable: all headers (including `X-Forwarded-For`, `Host` in some setups, custom `X-*`/vendor headers), cookies without signatures, body, query. Infrastructure-settable: only what your specific proxy documents it overwrites. Cloudflare's `CF-Connecting-IP` is trustworthy *behind Cloudflare*, meaningless if the origin is reachable directly.
2. **Is it verified or merely present?** A JWT you didn't signature-check is a client string. A session ID is only as good as the server-side lookup behind it.
3. **What happens if it lies?** If the answer is "reads or writes another user's rows," the value needs cryptographic verification, not presence-checking.

## Related pitfalls in this stack

- **Rate limiting by IP:** keying a limiter on the platform's `getClientAddress()` is fine on a platform that sets it, spoofable if you ever read `X-Forwarded-For` yourself on a directly reachable origin.
- **Cloudflare Access on previews:** Access only protects hostnames routed through it; the `*.pages.dev` twin of a protected custom domain is a second, unprotected front door unless disabled or also protected.
- **Internal services:** a local-only server that gains an access token for non-local reachability follows the same reasoning: "local-only" is a trust boundary that evaporates the day a port is forwarded.

## Quick reference

- Identity comes from a credential the client cannot forge; a bare header or cookie value is a claim, not a credential.
- Document every trust boundary an auth path relies on (proxy, header stripping, disabled direct routes) in the repo's conventions file.
- Add one negative test per boundary: the forged request must get a 401.

## See also

- [Auth and sessions pitfalls](auth-and-sessions-pitfalls.md)
- [Threat model one-pager template](threat-model-template.md)
