---
title: Coming-soon page and subdomains
kind: guide
status: current
created: 2026-12-02
updated: 2026-12-07
sources:
  - "shinjuterasu/infrastructure/coming-soon-page-and-subdomains.md"
tags: [cloudflare, pages, dns, launch, subdomains]
---

# Coming-soon page and subdomains

You can launch a **coming-soon** page on your root domain today while building the real site completely separately, then swap them in under a minute on launch day without disrupting any subdomain or email routing.

## Core concepts

- **Site vs domain separation:** a domain name (`example.com`) is just a pointer in DNS. It does not care which codebase, repo or hosting project answers for it. Point it at a lightweight coming-soon site today and repoint it at the full site later.
- **Cloudflare Pages project:** each Pages project is an independent build-and-deploy pipeline tied to a git repo (or a direct upload), with its own `*.pages.dev` URL and optional custom domains.
- **Root (apex) domain vs subdomains:** `example.com` is the root; `www.example.com`, `dev.example.com`, `app.example.com` are subdomains. Each hostname has its own DNS record. Changing where `example.com` points does **not** change where the others point.

## How it works

The cleanest way to keep the coming-soon page separate from the real site is **two independent Cloudflare Pages projects**:

```text
TODAY (pre-launch)
├── example.com (+ www)   ──▶  Pages project 1: coming-soon (static HTML or a tiny SvelteKit page)
├── dev.example.com       ──▶  Pages project 2: the real site (in-progress build)
└── app1.example.com      ──▶  Independent app/Worker (completely untouched)

LAUNCH DAY (cutover)
├── example.com (+ www)   ──▶  Pages project 2: the real site
├── dev.example.com       ──▶  (optional) staging branch, or removed
└── app1.example.com      ──▶  still completely untouched
```

### Why two projects beat mixing branches

| Approach | Pros | Cons |
| --- | --- | --- |
| **Two separate repos / Pages projects** *(recommended)* | Zero merge conflicts; coming-soon stays tiny and deployable any time; the real site has clean git history | One extra tiny repo to archive after launch |
| **One repo, two branches** (`main` = coming soon, `v2` = real site) | Single repo | Easy to merge or deploy the wrong branch; messy history when swapping `main` |

The coming-soon project can be a single `index.html` plus the Tailwind CDN (or a tiny SvelteKit static page) in its own repo, while the real site's repo stays 100% dedicated to the real site.

## How this affects subdomains

### 1. App subdomains are completely independent

Apps or demos on subdomains (`app.example.com`, `api.example.com`) have their own DNS records (`CNAME` or `A`/`AAAA`) and their own Workers/Pages bindings. Launching coming-soon on `example.com` does not affect them; swapping `example.com` to the real site later does not either.

### 2. Universal SSL works automatically

Cloudflare's free **Universal SSL** certificate covers `example.com` and `*.example.com` (all first-level subdomains). Moving `example.com` between two Pages projects keeps HTTPS working; Cloudflare issues or reuses the edge certificate by itself. Universal SSL covers **one level** only (`dev.example.com`, not `staging.dev.example.com`); see [Subdomains, wildcards and Cloudflare SSL](subdomains-and-cloudflare-ssl.md).

### 3. `www`

Decide early whether `www.example.com` redirects to `example.com` (recommended):

- Bind `example.com` to the active Pages project.
- Add a Cloudflare **Redirect Rule** (or a Pages custom domain plus redirect) so `www.example.com/*` -> `https://example.com/$1` (`301`).
- Because the redirect targets `example.com`, you never touch `www` on launch day; it follows wherever `example.com` goes.

### 4. Staging / preview for the real site

Two ways to preview the real site without touching `example.com`:

1. **The default `*.pages.dev` URL**: automatic, zero DNS setup.
2. **A custom staging subdomain** (`preview.example.com` or `dev.example.com`), bound as a custom domain on the real site's Pages project, so you can test real-domain behaviour (cookies, Workers routes, CORS) before launch.

### 5. Email routing is unaffected

Cloudflare Email Routing uses **`MX`** and **`TXT`** DNS records on `example.com`. Pages uses **`CNAME`** (flattened at the root). Swapping Pages projects never touches `MX`/`TXT`, so `contact@example.com` keeps forwarding without interruption.

## Worked example

### Step 1: launch coming-soon today

1. Create a tiny repo with a themed `index.html` (and optionally a mailing-list signup or a `contact@example.com` link).
2. Cloudflare dashboard -> **Workers & Pages** -> **Create** -> **Pages** -> connect that repo.
3. Under the project's **Custom domains**, add `example.com` (Cloudflare creates the flattened `CNAME` automatically).
4. Keep `www.example.com` redirecting to `https://example.com`.

### Step 2: build the real site separately

1. Develop in the real site's repo, tracked by its own tickets.
2. Connect it to a **second** Pages project.
3. Preview at `<project>.pages.dev` (or bind `preview.example.com` and protect it with **Cloudflare Access** or a `noindex` meta tag).

### Step 3: launch-day cutover (about 30 seconds)

1. In the coming-soon project -> **Custom domains** -> remove `example.com`. *(Pages allows a custom domain on one project at a time.)*
2. Immediately in the real site's project -> **Custom domains** -> add `example.com`.
3. Cloudflare dashboard -> **Caching** -> **Purge Everything**, so edge-cached coming-soon HTML is not served.
4. Verify `https://example.com` loads the new site.

## Pitfalls

- **One Pages project per custom domain.** You cannot bind `example.com` to two projects at once. Remove it from coming-soon first, then add it to the real site (15 to 60 seconds for DNS/SSL propagation).
- **Do not let search engines index staging.** If you bind `preview.example.com` or use `*.pages.dev` before launch, put `<meta name="robots" content="noindex, nofollow">` in the staging layout, or gate it behind Cloudflare Access.
- **Return HTTP `200` for coming-soon, not `503`.** A normal `200 OK` page with a proper `<title>` and `<meta name="description">` tells search engines the domain is a real, healthy site, not a broken server.
- **Avoid long browser cache (`Cache-Control`) on coming-soon.** Keep short cache headers (or Cloudflare's default) on `index.html` so visitors are not stuck seeing "coming soon" after launch.
- **Subdomain naming consistency.** Reserve `www` for the main-site redirect, `preview` / `dev` for staging, and clean product names for live apps.

## Quick reference

- **Separation strategy:** two Cloudflare Pages projects, so codebases, builds and git histories stay isolated.
- **Subdomain impact:** none. Subdomains have independent DNS records, and Universal SSL covers `example.com` + `*.example.com`.
- **Email impact:** none. `MX`/`TXT` are separate from Pages' `CNAME`.
- **Cutover:** remove `example.com` from coming-soon, add it to the real site, purge the Cloudflare cache.

## See also

- [Subdomains, wildcards and Cloudflare SSL](subdomains-and-cloudflare-ssl.md)
- [Git branching and Cloudflare Pages promotion](../architecture/git-branching-and-cloudflare-promotion.md)
