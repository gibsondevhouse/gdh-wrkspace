---
title: kanakkholwal/baby-ui
kind: study
status: current
created: 2026-12-10
updated: 2026-12-10
source_repo: https://github.com/kanakkholwal/baby-ui
source_commit: 0c46a32119b502ae97e19cf4c08fef0af3d09ca1
intent: learn
ran: nothing
tags: [svelte, react, design-system, tailwind, mcp, monorepo, testing]
---

# kanakkholwal/baby-ui

## What it is

A component library that ships the same components twice, once for React and once for Svelte 5. Around the components sit a docs and registry site and an embedded MCP server. The repo is a pnpm workspace with Turborepo.

**Stack:** pnpm, Turborepo, React, Svelte 5, Tailwind, `tailwind-variants`, Biome.

This note ports an existing teardown dossier. No rubric pass was run for this copy, so no scores are given.

## Read on 2026-12-10, at `0c46a321`

### How it is built

- **Entry points:** `apps/site/` is the SvelteKit docs and registry site. `packages/` holds the shared demos and icons. `components/` holds the registry components, one folder per component with `react/`, `svelte/` and `variants.ts`.
- **Structure:** one monorepo, two framework ports of every component, shared `tailwind-variants` contracts in `components/*/variants.ts`, and a registry build that rewrites imports for downstream consumers.
- **Data flow:** the registry build takes a component folder, rewrites its relative imports, and emits `apps/registry/dist/r/<slug>.json`. The docs site renders the demos from `packages/demos/src/`.

### Patterns worth recognizing

| Pattern | Where | Why it is used here |
|---|---|---|
| Relative imports without file extensions inside `components/` | `.agents/rules.md:16-20`, `scripts/check-import-extensions.mjs` | The registry build rewrites paths, so workspace aliases would break downstream installs |
| Sample data lives outside the component | `.agents/rules.md:37-43`, `packages/demos/src/` | A registry install must never receive baked-in demo arrays |
| Surface steps instead of 1px borders | `.agents/rules.md:28-31` | Overlays read as layers, not hairlines |
| Comment cap of two lines | `.agents/rules.md:32`, `scripts/check-comments.mjs` | Dense comments survive review; long ones hide the code |
| An embedded MCP server on the docs app | `apps/site/src/lib/mcp/server.ts:4-45` | Agents can query the registry over JSON-RPC 2.0 |

### The system behind it

| Part | What they have | Evidence |
|---|---|---|
| Rulebook | `AGENTS.md` sends agents to `.agents/rules.md` (272 lines), plus `CLAUDE.md` and `design.md` | `AGENTS.md:1-6` |
| Checks | Biome, comment and import-extension scripts, Turbo checks, a design audit, `node --test` and Vitest | `package.json:17,24,31-38` |
| Proof of done | `AGENTS.md` requires the `baby-ui-verify` skill before work is called complete | `AGENTS.md:2` |
| Skills | `baby-ui-verify` and `baby-ui-design` | `.claude/skills/baby-ui-verify/skill.md`, `skills/baby-ui-design` |
| Memory | Past failures are written into the rules: a 4.05:1 hover contrast, and the registry import rule | `.agents/rules.md:18,32`, `components/button/variants.ts:18` |
| The loop | Lefthook and CI enforce lint, extension checks, comment caps and port parity | `lefthook.yml`, `.github/workflows/ci.yml` |

### Judgment calls

| Situation | Agent default | What they do | Evidence |
|---|---|---|---|
| An import needs a path | Use `@/` or a workspace alias | Forbid aliases inside `components/`; keep relative paths without extensions | `.agents/rules.md:16-20` |
| A component needs sample data | Put a default array in the props | Require data props and keep demos in `packages/demos/` | `.agents/rules.md:37-43` |
| An overlay needs an edge | Add a 1px border | Use surface steps and `--overlay-shadow` | `.agents/rules.md:28-31` |

### Adopt

- The registry import rules and their two check scripts. They make a build-time rewrite safe.
- The comment cap as a checked rule, not a style note.
- Surface-step depth for overlays, which survives theme changes better than a border.

### Avoid

- No failure modes were recorded in this dossier beyond the rules above.

### Open questions

- What tools does the embedded MCP server expose, and does it read the registry or the source files?
- How does the registry rewrite handle components that import each other across folders?

## Playbook

`n/a` in this public copy. The generated `baby-ui-registry-conventions` skill and `baby-ui-component-auditor` agent stay in the private lab.

## People

Notes on the developers and team are private. Nothing about them here.
