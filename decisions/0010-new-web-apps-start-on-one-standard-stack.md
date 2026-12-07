---
title: New web apps start on one standard stack
kind: decision
status: accepted
created: 2026-12-03
updated: 2026-12-07
sources: ["shinjuterasu/decisions/0007-standard-web-app-stack.md"]
---

# New web apps start on one standard stack

## Context

Every repo had grown its own toolchain, so every new app re-decided framework, UI kit, hosting, validation and CI, and every agent session re-learned them. One app already proved a combination in production; `0008` fixed the deploy flow and `0009` fixed the repo shape. What was missing was one default for the app itself.

## Decision

A new web app starts on:

- **SvelteKit with Svelte 5 runes and strict TypeScript.**
- **Tailwind v4 with daisyUI** as the default UI vocabulary; a headless primitive library only where daisyUI has no component for the job.
- **Cloudflare Workers** through the SvelteKit Cloudflare adapter, with D1 for relational data, KV for small hot lookups and R2 for files and media.
- **Zod at every request boundary:** form actions, server endpoints, webhook bodies, third-party API responses. Data enters typed or not at all.
- **One identity helper**, the only code allowed to decide who the caller is (`knowledge/security/trust-boundaries-and-request-identity.md`).
- **pnpm**, ESLint and Prettier, Vitest, one Playwright smoke test, and CI running lint, typecheck and test on every pull request.
- The repo baseline (`knowledge/process/repo-baseline.md`): instruction files for agents, an `.env.example`, dependency updates, branch protection on `stable`.
- Production deploys from `stable` (`0008`).

**Exception, heavy compute.** Transcoding, multi-gigabyte transfers, headless browsers, or any job that outlives a Worker's limits goes in a separate service behind a narrow API. Streaming a file from an upstream URL into object storage is I/O, not compute, and stays on Workers, with a queue for fan-out.

**Exception, local-only tools.** An app that only ever runs on the owner's own machine is not deployed. It keeps the same app stack but uses the Node adapter bound to the loopback address, SQLite through Node's built-in module instead of D1 and KV, the local filesystem instead of R2, and a loopback `Host` check as its one identity helper. Secrets still live in a git-ignored `.env`, tokens are still encrypted at rest, and `main` plus tags replaces the three-tier flow.

## Rejected

- **Next.js or React:** a second framework to maintain for no capability gain.
- **Cloudflare Pages Functions:** Workers with static assets is now the primary path.
- **A hand-rolled validation layer:** Zod is already the de facto choice.
- **npm or yarn:** pnpm is already in use everywhere.

## Consequences

Easier: a new repo can be scaffolded from a template in minutes, and agents get one set of gate commands (`pnpm lint`, `pnpm check`, `pnpm test`, `pnpm test:e2e`). An upstream schema change fails loudly at the boundary.

Harder: existing apps on other stacks are not migrated by this record; they converge opportunistically, never by forced rewrite. A local-only tool must say so in its instruction file, so nobody adds deploy config to it later. Anything that needs more than a Worker's CPU or memory needs an explicit note naming the separate service, so the exception stays visible.
