---
title: kanakkholwal/orbit
kind: study
status: current
created: 2026-12-10
updated: 2026-12-10
source_repo: https://github.com/kanakkholwal/orbit
source_commit: 3e2e61d2fa9df50428d3eefbc86267ee0f97be50
intent: learn
ran: nothing
tags: [svelte, tauri, extension, cloudflare, design-system]
---

# kanakkholwal/orbit

## What it is

A PDF and media utility that runs in three places from one codebase: the web on Cloudflare, desktop and Android through Tauri, and a browser extension.

**Stack:** SvelteKit 2, Svelte 5, Tailwind, Tauri 2, Wrangler, Biome.

This note ports an existing teardown dossier. No rubric pass was run for this copy, so no scores are given.

## Read on 2026-12-10, at `3e2e61d2`

### How it is built

- **Entry points:** the SvelteKit app under `src/`, the Tauri shell under `src-tauri/`, and the extension under `extension/` with `static/manifest.json`.
- **Structure:** one app, three build targets. UI primitives are vendored into `src/components/ui/` from `kanakkholwal/baby-ui` and mixed with `bits-ui` and `shadcn-svelte`.
- **Data flow:** the web target deploys through `.github/workflows/deploy-web.yml`; the desktop target wraps the same routes in Tauri; the extension reuses the same static assets.

### Patterns worth recognizing

| Pattern | Where | Why it is used here |
|---|---|---|
| One codebase, three targets | `package.json:17-22`, `src-tauri/tauri.conf.json` | Web, desktop and extension stay on one UI layer |
| Vendored design primitives | `src/components/ui/calendar/variants.ts:3-15` | The team gets `baby-ui` contracts without a package dependency |
| Generated icons checked in | `src/lib/icons/` | A build step is removed from every target |
| Cloudflare adapter plus Wrangler | `package.json:27,49` | The web target deploys to the edge |

### The system behind it

| Part | What they have | Evidence |
|---|---|---|
| Rulebook | None found: no `AGENTS.md`, `CLAUDE.md` or `CONTRIBUTING.md` | `triggers.json:39-41` |
| Checks | `svelte-check` and Biome lint and format | `package.json:13-16` |
| Proof of done | None found: no test runner and no verification skill | `triggers.json` (`zero_tests: true`) |
| Skills | None found | `n/a` |
| Memory | None found: no ADRs or postmortems | `n/a` |
| The loop | Web deploy runs in CI; no pre-commit hook (`lefthook.yml` absent, unlike `baby-ui`) | `.github/workflows/deploy-web.yml` |

### Judgment calls

| Situation | Agent default | What they do | Evidence |
|---|---|---|---|
| Three targets need the same UI | Split into three repos | Keep one SvelteKit app and wrap it three ways | `package.json:17-22` |
| A desktop app loads untrusted PDF or HTML content | Keep the default web-view policy | Set `"csp": null` and expose global Tauri APIs | `src-tauri/tauri.conf.json:30-32` |
| A primitive is needed from the upstream library | Import the package | Copy the component and adapt the sizing | `src/components/ui/calendar/variants.ts:3-15` |

### Adopt

- One codebase for web, desktop and extension when the UI is the same. The shared routes remove a whole class of drift.
- Vendored primitives with the upstream contract kept in comments, so a later sync is mechanical.

### Avoid

- `"csp": null` together with `withGlobalTauri: true`. A PDF or HTML viewer is exactly the place where a content policy earns its keep.
- Copying React-port comments into a Svelte-only codebase. `orbit` still says "in both ports" although it has one port.

### Open questions

- Why does the project carry no tests, and what would a first check cover?
- Which `baby-ui` version did the vendored components come from, and is a re-sync planned?

## Playbook

`n/a` in this public copy.

## People

Notes on the developers and team are private. Nothing about them here.
