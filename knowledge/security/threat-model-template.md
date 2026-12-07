---
title: Threat model one-pager template
kind: reference
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - shinjuterasu/security/threat-model-template.md
tags: [threat-model, template, risk]
---

# Threat model one-pager template

A one-page threat model (a short written answer to "what could go wrong, from whom, and what we do about it"), generalized. Copy this file into your project's private notes (`private/projects/<project>/audits/threat-model.md`) and fill it in one sitting; an hour of honesty beats a month of tooling. Filled examples stay private.

---

## 1. What are we protecting? (assets)

List the 3 to 6 things whose loss/exposure actually hurts: user data classes (notes, emails), credentials/keys, the integrity of served content, availability.

## 2. From whom? (actors, in scope)

Realistic actors only: drive-by scanners/bots, a curious authenticated user probing other accounts, someone who obtained a DB dump, a malicious dependency. Mark explicitly **out of scope** (e.g. nation-state, physical access) so the boundary is a decision, not an accident.

## 3. Entry points (attack surface)

Every way data or control enters: public routes, auth endpoints, file/data ingest, headers trusted from a proxy, admin tooling, CI, dependencies.

## 4. Trust boundaries

Where does "controlled by us" start? Proxy → origin, client → server, server → DB roles, build → runtime. For each: what guarantees it, and what happens if it's bypassed (see [Trust boundaries and request identity](trust-boundaries-and-request-identity.md)).

## 5. Top risks (pick 5, score Impact × Likelihood H/M/L)

| # | Risk | Path | I | L | Mitigation (existing or planned → ticket) |
| --- | --- | --- | --- | --- | --- |

## 6. Decisions and accepted risks

What you consciously accept and why ("user-supplied API key in localStorage; mitigated by strict CSP; accepted because the alternative is proxying user keys through our server").

## 7. Review trigger

Re-fill this page when: an endpoint becomes publicly reachable, auth changes, a new data class is stored, or a dependency with network/FS access is added.

## Sources

- The original one-pager, written for a local-first tool's first security audit and reused across projects.
