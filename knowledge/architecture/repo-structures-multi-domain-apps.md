---
title: Repo structures for multi-domain apps
kind: guide
status: current
created: 2026-12-02
updated: 2026-12-07
sources:
  - "shinjuterasu/architecture/repo-structures-multi-domain-apps.md"
tags: [monorepo, polyrepo, cloudflare, subdomains, architecture]
---

# Repo structures for multi-domain apps

Choosing how to organize your git repositories determines how easily you can ship, share code, isolate failures and route traffic as you expand from a main site (`example.com`) into serving full applications across subdomains (`*.example.com`).

## Core concepts

A **repository structure** defines where source code lives, how shared libraries are distributed, and how deployments map to domains. When serving multiple full applications under one domain, there are four primary models:

1. **Polyrepo (one repo per app):** every website, app and standalone service lives in its own git repository, each deploying independently to its own Cloudflare Pages project or Worker.
2. **Monorepo (one repo, many apps):** a single repository uses workspaces (such as `pnpm` workspaces + Turborepo) with an `apps/` directory for deployables and a `packages/` directory for shared UI, types and utilities.
3. **Hybrid (polyrepo apps + shared package repo):** app repositories stay separate, while shared design tokens, components or SDKs live in a dedicated repo published as npm packages or git dependencies.
4. **Single-app multi-route (monolith):** all apps are built as routes inside a single SvelteKit codebase and deployed as one unit.

### Multi-level domain structure

The domain layout has two distinct layers (three, if you count environments):

- **Root and first-level paths (`example.com/...`):** marketing, portfolio and project landing pages (`/app-one`, `/app-two`, `/gallery`, `/contact`).
- **First-level subdomains (`<app>.example.com`):** full interactive applications (`app-one.example.com`, `preview.example.com`) or backend APIs (`api.example.com`).
- **Second-level subdomains (`<env>.<app>.example.com`):** environment-specific hosts like `staging.app-one.example.com`. Avoid these; see the SSL gotcha below.

## How it works

Each repo structure interacts differently with Cloudflare Pages/Workers, DNS/SSL, shared UI and runtime isolation.

### Comparison matrix

| Dimension | Polyrepo | Monorepo (`pnpm` + Turborepo) | Hybrid (polyrepo + shared pkg) | Single-app monolith |
| --- | --- | --- | --- | --- |
| **Deploy isolation** | Best: a push only builds that repo | Good with path filters; misconfigured CI builds all apps | Best: each app builds independently | Poor: any change rebuilds everything |
| **Cloudflare Pages fit** | Native 1:1 repo-to-project mapping | Requires "Root directory" + "Build watch paths" per Pages project | Native 1:1 mapping | Single Pages project |
| **Code sharing (theme, components, types)** | Copy-paste or manual sync | Instant local workspace imports (`@org/ui`) | Versioned package updates (`pnpm update`) | Direct relative imports |
| **Tech-stack flexibility** | High: SvelteKit, Next.js, Rust/Wasm, Python can coexist | Medium: JS/TS workspaces shine; non-JS tooling adds friction | High: each repo picks its own stack | Low: locked to one framework |
| **Blast radius** | Isolated: a broken build in one app never blocks another | Medium: a broken shared package can break multiple apps | Low: apps pin a working package version | High: one syntax error blocks all deploys |
| **Solo-dev overhead** | Low per repo, higher when updating shared UI across five repos | Higher initial CI/tooling setup, zero friction once running | Medium: managing package releases/tags | Lowest initially, painful at scale |

### How routing connects to repo structure

- **Subdomain routing (`<app>.example.com`):** works cleanly with polyrepo, monorepo or hybrid. Each Pages project or Worker binds to its own custom domain in DNS (`CNAME` to `<project>.pages.dev`).
- **Path-based routing (`example.com/apps/<app>`):** either forces a single-app monolith, or requires a Cloudflare Worker reverse proxy in front of separate origins to stitch different deployments under one hostname.

## Worked example

### 1. Landing pages vs full apps

In the main-site repo, routes like `/app-one` and `/app-two` are SvelteKit marketing/showcase pages sharing one navbar, footer, theme and component set. Keeping all landing pages in that one repo is ideal.

Once an app needs its own database (D1/Postgres), auth session, background Workers or different framework versions, serving the **full app** from `app-one.example.com` in its own deployment is far cleaner than cramming it into the main-site repo.

### 2. Polyrepo flow

```text
main-site      ──► Cloudflare Pages ──► example.com (+ /app-one, /app-two, ...)
coming-soon    ──► Cloudflare Pages ──► example.com (pre-launch only)
app-one        ──► Cloudflare Pages ──► app-one.example.com
app-two        ──► Cloudflare Pages ──► app-two.example.com
```

- **Why this helps now:** zero cross-repo CI complexity, independent `package.json` and lockfiles, clean 1:1 Pages git auto-deploy.
- **Where it hurts later:** if you want identical auth, shared theme tokens, or a shared top bar across `example.com` and `app-one.example.com`, updating five repos by hand creates drift.

### 3. Monorepo flow (`apps/` + `packages/`)

```text
monorepo/
├── apps/
│   ├── main-site/          ──► example.com
│   ├── app-one/            ──► app-one.example.com
│   └── api-worker/         ──► api.example.com
└── packages/
    ├── ui/                 ──► shared theme + components
    ├── auth/               ──► shared session/cookie helpers
    └── tsconfig/           ──► shared TypeScript config
```

- **Why this helps later:** changing a button style or auth helper in `packages/ui` immediately updates every app, with full TypeScript checking across boundaries.
- **Where it hurts:** every Pages project connected to the repo needs careful **Root directory** (`apps/app-one`) and **Build watch paths** (`apps/app-one/**`, `packages/ui/**`) so a main-site edit does not redeploy every app. Non-JS projects, or open-source repos you want to keep public, are awkward inside a private monorepo.

### 4. The recommended hybrid

Keep **open-source / standalone product repos separate** (polyrepo), use **subdomains** for full apps, and only introduce a **shared package** (or a small monorepo per product, say `app-one-web` + `app-one-api` together) when two services genuinely change together.

## Pitfalls

1. **Universal SSL wildcard depth limit.** Cloudflare's free certificate covers `example.com` and **one level** of subdomains (`*.example.com`). A **second-level** subdomain like `staging.app-one.example.com` fails HTTPS with `ERR_SSL_VERSION_OR_CIPHER_MISMATCH` unless you buy Advanced Certificate Manager or flatten the name to `app-one-staging.example.com`. See [Subdomains, wildcards and Cloudflare SSL](../infrastructure/subdomains-and-cloudflare-ssl.md).
2. **Cookies and auth across subdomains.** A cookie set on `example.com` is **not** shared with `app-one.example.com` unless `Domain=.example.com` is set explicitly. Conversely, with `Domain=.example.com` every subdomain can read it, so keep app-specific session cookies scoped to their exact subdomain unless you intentionally want single sign-on across all apps.
3. **CORS between `app` and `api` subdomains.** If `app-one.example.com` calls `api.example.com`, browsers treat them as **different origins**. The Worker API must return explicit `Access-Control-Allow-Origin` headers (never `*` if credentials or cookies are sent).
4. **Pages preview URLs vs production.** Every branch push generates `<branch>.<project>.pages.dev`. Keep `noindex` headers or Cloudflare Access on preview domains so search engines do not index duplicate or unfinished builds.
5. **Do not mix public open-source code with private site assets.** Keeping open-source products in their own public repos lets people star, fork and inspect them without exposing private content, client work or Worker secrets.

## Quick reference

- **Keep the main-site repo focused:** it serves `example.com` and the landing pages.
- **Serve full apps on first-level subdomains:** `<app>.example.com`, with staging as `<app>-staging.example.com` to stay on free Universal SSL.
- **Polyrepo (or per-product monorepo) for full apps:** each gets its own repo, CI pipeline and Pages/Workers deployment, keeping blast radius zero and open-source repos clean.
- **Extract a shared package only when pain appears:** duplicated theme CSS or auth logic across three or more apps means publish a shared `@org/ui` package, not merge unrelated repos into one giant monorepo.

## See also

- [Git branching and Cloudflare Pages promotion](git-branching-and-cloudflare-promotion.md)
- [Coming-soon page and subdomains](../infrastructure/coming-soon-page-and-subdomains.md)
