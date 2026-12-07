---
name: security-gate
description: "Pre-merge security checklist for any branch that adds or changes an endpoint, auth, rendering of non-literal data, SQL, headers or configuration; every item is pass, fail or not applicable, and a fail blocks promotion. USE FOR: before opening or promoting a PR, step three of self-review, 'is this diff safe to merge', any change touching routes, sessions, cookies, templates, queries, headers, env or dependencies. DO NOT USE FOR: turning a finding into a lasting guide or skill (use security-skill-gap), the full promote-or-park review (use self-review), a whole-codebase debt audit (use tech-debt-audit)."
metadata:
  created: 2026-12-03
  updated: 2026-12-07
  source: shinjuterasu
---

# Security gate (pre-merge)

Run this checklist against the diff before a PR is opened or promoted. Every item is pass / fail / not applicable: write one line per item in the PR description or review note. A failing item blocks promotion; a not-applicable needs a reason. Security is acceptance criteria, not a follow-up phase.

The guides this gate leans on are in `knowledge/security/`. When one is missing on this machine, say so in the note and apply the rule as written here.

## Steps

1. **Scope the diff:** `git diff --stat <base>...HEAD`. Flag files touching: routes and endpoints, auth and session code, templates and components that render data, SQL and queries, headers and CSP config, `wrangler.jsonc`, env and bindings, dependency manifests.

2. **Identity and authorization** (see `knowledge/security/trust-boundaries-and-request-identity.md`, `knowledge/security/auth-and-sessions-pitfalls.md`):
   - Every new or changed route derives the user from a verifiable credential, never a bare header, query parameter or unsigned cookie.
   - Every data read and write is scoped to the session user server-side; a "user A requests user B's ID" test exists for each new resource type.
   - No new trust boundary (a proxy header, a "local-only" assumption) without a written note in the project's `AGENTS.md` or a decision record.

3. **Input and rendering** (see `knowledge/security/safe-rendering-and-sql.md`):
   - All request input is validated for type, length and shape at the boundary before use.
   - `grep -n "innerHTML\|{@html}\|dangerouslySetInnerHTML" <changed files>`: every hit escapes or justifies.
   - SQL: values via placeholders; identifiers from literal allowlists; `IN` lists via generated placeholders.

4. **Secrets and config:**
   - No credentials in code, config files or logs; serverless secrets via bindings; nothing sensitive under `PUBLIC_*` or in client bundles (grep the build output for key prefixes).
   - `.env*` ignored by git; `.env.example` updated instead.

5. **Headers and transport** (see `knowledge/security/web-security-baseline.md`, and `references/cloudflare-pages-security.md` beside this file for Pages-specific pitfalls):
   - Baseline headers and CSP still present after the change. Curl the preview **and** the API endpoint separately: on Cloudflare Pages, Functions do not inherit `_headers` rules.
   - New cookies carry `HttpOnly; Secure; SameSite`, host-only unless a decision record says otherwise.
   - For Cloudflare Pages deploys: preview URLs are public by default; old builds persist forever; duplicate headers are comma-joined (see the reference).

6. **Abuse limits:** new public endpoints have a rate limit and size caps (see `knowledge/security/cloudflare-workers-endpoint-security.md` for the Workers recipe).

7. **Dependencies:** new packages justified in one line; lockfile updated; `pnpm audit`, `npm audit` or `pip-audit` clean, or exceptions noted.

8. **Record:** if any item surfaced a real finding, run `security-skill-gap` so it becomes a guide or a guardrail, and close the loop in `<private_root>/projects/<project>/audits/` when fixed. `<private_root>` is `machines.<hostname>.private_root` in `config/settings.local.json`; when unset, it is this repo's `private/` folder.

## References

- `references/cloudflare-pages-security.md`: four non-obvious Cloudflare Pages behaviours (`_headers` and Functions, public previews, deployments that never expire, comma-joined duplicate headers). Load it when step 5 applies.

## Gotchas

- "Not applicable" without a reason is a fail. The reason is one line.
- Checking the static page's headers and assuming the API has them too is the most common miss on branch-deployed hosts. Curl both.
- A rate limit that lives only in the host's dashboard is invisible to the diff. Say where it is enforced.
- The gate reads the diff; it does not fix it. Findings go back to the author (or to `security-skill-gap`), never silently patched in the review pass.

## Verify

- The checklist with pass / fail / n/a per item is pasted into the PR or the review note. No checklist, no promotion.
- Every fail has either a fix commit referenced or a ticket; every n/a has a reason.
- `curl -I` output for both a page and an API route is attached when step 5 applied.
