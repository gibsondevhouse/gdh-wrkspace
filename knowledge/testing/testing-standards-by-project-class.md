---
title: Testing standards by project class
kind: standard
status: current
created: 2026-12-03
updated: 2026-12-07
sources:
  - shinjuterasu/testing/testing-standards-by-project-class.md
tags: [testing, playwright, lighthouse, e2e, fixtures]
---

# Testing standards by project class

Across a handful of repos the spread of test coverage (over a hundred test files in one, none in two others) happened by accident. This standard makes it a decision: **every repo declares its class in its brief and its conventions file**, and the class says what it owes.

## The classes

### Class S: static / content site

A marketing site, a coming-soon page, a documentation site.

Owes:

- **Playwright smoke suite** (Playwright is a browser-automation test tool): every route renders, nav works, no console errors, contact form happy-path + one validation path.
- **Lighthouse CI budget** on key pages (Lighthouse is a page-quality audit): performance 90 or higher, accessibility 95 or higher, SEO 90 or higher. Run at least before each promotion to the production branch.
- Type/lint gates (`check`, `lint`) stay the per-commit gates.

Does **not** owe unit tests for markup. A "no unit tests" note in the conventions file is the honest form of what a static site otherwise does silently.

### Class A: data-backed app

An app with accounts and a database.

Owes:

- **Unit tests on domain logic** (plan generators, validators, crypto wrapping, citation parsing): the logic that would fail silently.
- **E2E on the critical paths:** sign-in, create/read/update of the core object, the money path (for an app with client-side encryption: the encryption round-trip), one authorization test (user A cannot read user B).
- **Negative security tests** per the security checklists: forged session → 401, rate limit → 429.
- Migrations: a test that applies all migrations to a fresh DB.

### Class T: local-first tool / pipeline

A desktop or CLI tool that ingests and processes documents, or a node-based pipeline.

Owes:

- **Golden/fixture tests** on parsers and ingest (sample input documents in-repo, pinned expected output; a pinned data dictionary is the model).
- Unit tests on resolvers/ID logic; store-safety tests for migrations/reindex.
- Visual baselines where UI matters (Playwright screenshot baselines): refresh deliberately, never by blind re-record.

## Cross-class rules

1. The conventions file states: class, the exact gate commands, and what is deliberately untested.
2. A bug that reaches the production branch gets a regression test with its fix, no exceptions; that's how the suite earns its size.
3. Tests run where the repo's CI runs; "passes on my machine" counts only for Class S smoke if no CI exists yet.
4. Re-run only what failed while iterating; full suite before promotion.

## Exceptions

A repo may skip an item only by naming it in its conventions file under "deliberately untested", with a one-line reason. Nothing is skipped silently.

## Evidence

- The spread observed across the owner's repos on 2026-12-03. Each repo declares its class in its brief; the assignments are private.
- The security checklists in [Auth and sessions pitfalls](../security/auth-and-sessions-pitfalls.md) and [Cloudflare Workers endpoint security](../security/cloudflare-workers-endpoint-security.md) supply the negative tests for Class A.
