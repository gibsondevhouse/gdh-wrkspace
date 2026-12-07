---
title: SvelteKit + Cloudflare Pages pnpm scripts
kind: runbook
status: current
created: 2026-12-02
updated: 2026-12-07
sources:
  - "shinjuterasu/runbooks/sveltekit-cloudflare-pnpm-scripts.md"
tags: [sveltekit, cloudflare, pnpm, wrangler, vite, build]
---

# SvelteKit + Cloudflare Pages pnpm scripts

The `package.json` scripts of a SvelteKit app deployed to Cloudflare Pages: what each command actually runs under the hood, when to run it, and how Vite, SvelteKit, Wrangler, Prettier and ESLint fit together. Run the right one before you commit, push or preview.

## Preconditions

- A SvelteKit project using `@sveltejs/adapter-cloudflare`, with a `wrangler.jsonc` (Cloudflare's project config: bindings, environment variables) at the root.
- `pnpm` installed and `pnpm install` already run.

## The five tools behind the scripts

- **Vite (`vite dev` / `vite build`):** the bundler and dev server. Compiles Svelte 5 components and Tailwind v4, and invokes the Cloudflare adapter to emit `.svelte-kit/cloudflare/`.
- **Wrangler (`wrangler types` / `wrangler pages dev`):** Cloudflare's CLI. Generates TypeScript bindings (`worker-configuration.d.ts`) from `wrangler.jsonc` and runs a local copy of Cloudflare's runtime (`workerd`) for realistic production previews.
- **SvelteKit sync and check (`svelte-kit sync` + `svelte-check`):** generates `.svelte-kit/` route types (`$types`, `LayoutProps`, `PageProps`) and runs full TypeScript + Svelte template diagnostics.
- **Prettier:** consistent formatting across Svelte, TypeScript, CSS (including Tailwind class sorting), JSON and Markdown.
- **ESLint:** logic bugs, unused variables, unsafe TypeScript patterns, and Svelte-specific pitfalls.

## The script table

| Command | Underlying commands | Purpose | When to run |
| --- | --- | --- | --- |
| `pnpm dev` | `vite dev` | Fast hot-reload dev server in Node/Vite | Active UI and route development |
| `pnpm gen` | `wrangler types` | Regenerates `worker-configuration.d.ts` from `wrangler.jsonc` | After adding or changing KV, R2, D1 or env vars in `wrangler.jsonc` |
| `pnpm check` | `wrangler types --check && svelte-kit sync && svelte-check --tsconfig ./tsconfig.json` | Verifies Cloudflare types are fresh, syncs route types, type-checks Svelte + TS | After editing types, routes or components |
| `pnpm check:watch` | `svelte-kit sync && svelte-check ... --watch` | Continuous live type-checking in a terminal tab | During heavy refactoring |
| `pnpm format` | `prettier --write .` | Auto-formats all supported files in place | Before committing |
| `pnpm lint` | `prettier --check . && eslint .` | Verifies formatting and runs ESLint rules (read-only) | Before committing or in CI |
| `pnpm build` | `wrangler types --check && vite build` | Confirms Cloudflare types are up to date, then builds SSR + client bundles for Pages | Before pushing or previewing |
| `pnpm preview` | `wrangler pages dev .svelte-kit/cloudflare --port 4173` | Serves the built output inside local `workerd` | Testing the production bundle and Cloudflare bindings locally |

## Steps

1. Daily UI and page development.

   ```
   pnpm dev
   ```

   Expect: Vite hot-reloads CSS and Svelte components in milliseconds.

2. After changing Cloudflare bindings (an R2 bucket, a D1 database, an env var) in `wrangler.jsonc`.

   ```
   pnpm gen
   pnpm check
   ```

   Expect: `worker-configuration.d.ts` updated so `platform.env` has full TypeScript autocomplete. Without `pnpm gen`, both `pnpm check` and `pnpm build` fail at `wrangler types --check`.

3. Pre-commit / pre-push verification.

   ```
   pnpm format
   pnpm lint && pnpm check && pnpm build
   ```

   Expect: Prettier, ESLint, `svelte-check` and the production Pages build all pass before you push to the branch that auto-deploys.

4. Test the real Cloudflare Pages runtime.

   ```
   pnpm build
   pnpm preview
   ```

   Expect: the built app at `http://localhost:4173` inside `workerd`, Cloudflare's actual edge runtime, rather than Vite's Node dev server.

## Gotchas

1. **`pnpm build` and `pnpm check` fail if `wrangler.jsonc` changed without `pnpm gen`.** Both run `wrangler types --check` first and abort until you regenerate.
2. **`vite dev` vs `pnpm preview` runtime differences.** `pnpm dev` runs in Node with a simulated platform context; `pnpm preview` runs the compiled bundle inside `workerd` (no Node built-ins unless `nodejs_compat` is enabled). Always `pnpm build && pnpm preview` before shipping server routes or Workers logic.
3. **`pnpm check` does not run ESLint, and `pnpm lint` does not run `svelte-check`.** They check different things. Run both before pushing.
4. **Generated files and ESLint.** `worker-configuration.d.ts` is auto-generated and ignored in `eslint.config.js` so Wrangler's generated comments never fail `pnpm lint`.

## Rollback

Nothing here deploys. A bad local build is undone by fixing the source and rebuilding; delete `.svelte-kit/` if it ever looks stale.

## Done when

`pnpm format && pnpm lint && pnpm check && pnpm build` exits 0, and `pnpm preview` serves the site on port 4173.

## Quick reference

- **Code:** `pnpm dev` (and optionally `pnpm check:watch` in a second terminal).
- **Changed `wrangler.jsonc`?** `pnpm gen`.
- **Ready to commit/push?** `pnpm format && pnpm lint && pnpm check && pnpm build`.
- **Want to test production locally?** `pnpm build && pnpm preview` (port 4173).

## See also

- [Git branching and Cloudflare Pages promotion](../architecture/git-branching-and-cloudflare-promotion.md)
