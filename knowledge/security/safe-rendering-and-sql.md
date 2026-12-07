---
title: Safe rendering and safe SQL (innerHTML and string-built queries)
kind: guide
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - shinjuterasu/security/safe-rendering-and-sql.md
tags: [xss, sql-injection, rendering, escaping, sqlite, postgres]
---

# Safe rendering and safe SQL (innerHTML and string-built queries)

When `innerHTML` templating and string-assembled SQL are tolerable, what discipline they demand, and what to refactor toward. Written against a local-first document tool with a hand-built JavaScript frontend and a Python data layer.

## Rendering: the rule

**User- or document-influenced text crosses into HTML only through an escape function or a text node.** A frontend that builds UI via `el.innerHTML = \`...\`` in 20+ call sites is a workable pattern for a local-first tool *only* under discipline:

1. Every interpolation of non-literal data goes through `escapeHtml(...)`, no exceptions, including "it's just a count" (counts become strings; strings get refactored).
2. Ingested documents (third-party XML/HTML, government feeds, scraped text) count as untrusted: upstream markup has contained things you don't expect. Sanitize at ingest *and* escape at render.
3. New components use `textContent` + `createElement`/`<template>` cloning, or a tagged-template helper that auto-escapes; `innerHTML` is legacy, not the house style.
4. In Svelte, the same rule is spelled `{@html}`: a Markdown renderer that deliberately avoids it (renders via elements) is the bar to keep.

**Review grep:** `grep -rn "innerHTML\|{@html}" src/ | grep -v escapeHtml`: every hit needs a visible escape or a comment naming why the content is trusted.

## SQL: the rule

**Values always via placeholders; identifiers never from user input.** Building SQL with f-strings (`f"SELECT {cols} FROM laws {w}"`) is acceptable while the interpolated parts are code-controlled column lists and WHERE-clause skeletons with `?` placeholders for values, but it is one refactor away from injection when someone interpolates a value "just this once."

Discipline for the pattern:

1. Values: `?` placeholders (sqlite3) / `$1` (pg), including `LIMIT`/`OFFSET` (cast to int if interpolated).
2. Identifiers (table/column names): only from a literal allowlist defined next to the query, never from a request.
3. `IN (...)` lists: generate the right number of placeholders (`','.join('?' * len(xs))`).
4. Any dynamic query builder gets a unit test asserting a hostile string input lands as a *parameter*, not in the SQL text.
5. Postgres with roles: `SET LOCAL ROLE` strings must come from a literal allowlist, with a test that proves it; role names are identifiers.

## When to refactor instead

- The moment an endpoint serves beyond localhost (the day the tool gains an access token for remote use), fragile-but-disciplined becomes fragile: schedule the `innerHTML` call sites onto a safe-templating helper, and wrap dynamic SQL behind the small set of audited builders.
- New projects don't adopt these patterns at all: component framework rendering + parameterized queries from day one.

## Quick reference

- Render: escape or element-build; grep for naked `innerHTML`/`{@html}` in review.
- SQL: placeholders for values, allowlists for identifiers, tests on the builders.
- Local-only is a temporary trust boundary; re-audit both rules whenever reachability widens. See [Trust boundaries and request identity](trust-boundaries-and-request-identity.md).
