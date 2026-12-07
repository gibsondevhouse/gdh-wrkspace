---
title: Subdomains, wildcards and Cloudflare SSL
kind: guide
status: current
created: 2026-12-02
updated: 2026-12-07
sources:
  - "shinjuterasu/infrastructure/subdomains-and-cloudflare-ssl.md"
tags: [dns, subdomains, ssl, tls, cloudflare]
---

# Subdomains, wildcards and Cloudflare SSL

What `*.example.com` addresses are called, how many you can create, how DNS and SSL/TLS work with them on Cloudflare, and how to use them across your projects. Written for one domain that hosts a main site plus a family of apps.

## 1. What they are called

Every part before your root domain (`example.com`) is a **subdomain**.

- **Root (apex) domain:** `example.com`
- **First-level subdomain:** `<name>.example.com` (one label to the left of the root). Examples: `www.example.com`, `app.example.com`, `api.example.com`.
- **Second-level (multi-level) subdomain:** `<sub1>.<sub2>.example.com`. Examples: `staging.api.example.com`, `v2.docs.example.com`.
- **Wildcard subdomain (`*.example.com`):** the `*` matches **any single label** at that level (`anything.example.com`, `blog.example.com`), but **not** multi-level names like `a.b.example.com`.

## 2. How many you can have

- **Cost:** subdomains are free. Once you own `example.com`, you do not pay per subdomain.
- **DNS record limits:** on Cloudflare's Free plan you can create hundreds of individual DNS records on a single domain (a **zone**, in DNS terms). A single **wildcard DNS record** (`*`) routes unlimited first-level subdomains to the same server, Worker or app.
- **Practical limit:** for a personal site and a suite of apps, you will never hit it.

## 3. SSL/TLS coverage (the most important gotcha)

Cloudflare's free **Universal SSL** certificate covers `example.com` and `*.example.com`. In practice:

| Hostname | Covered by free Universal SSL? | Notes |
| --- | --- | --- |
| `example.com` | Yes | Root / apex |
| `www.example.com` | Yes | First-level subdomain |
| `app.example.com` | Yes | First-level subdomain |
| `api.example.com` | Yes | First-level subdomain |
| `staging.api.example.com` | **No** | Second-level subdomain (`*.*.example.com`) |

- **Why?** Standard wildcard certificates (`*.example.com`) only match **one level** deep, per the TLS specification.
- **If you need second-level subdomains** (`staging.api.example.com`), you need Cloudflare's paid **Advanced Certificate Manager** (ACM), or you flatten the name to `staging-api.example.com`, which **is** first-level and covered for free.

> **Tip:** hyphens instead of extra dots (`staging-api.example.com`, not `staging.api.example.com`) keep every subdomain on the free certificate.

## 4. How subdomains work in DNS and Cloudflare

Each subdomain gets its own DNS record (or shares the wildcard `*` record) in the Cloudflare DNS dashboard:

- **A / AAAA record:** points a subdomain to an IPv4 / IPv6 server address.
- **CNAME record:** points a subdomain to another hostname. This is the common case for Cloudflare Pages: `app.example.com` -> `<project>.pages.dev`.
- **Proxied (orange cloud) vs DNS-only (grey cloud):**
  - **Proxied:** traffic flows through Cloudflare's edge, which gives you caching, DDoS protection, SSL/TLS and Workers routes.
  - **DNS-only:** Cloudflare only answers the DNS query; traffic goes straight to the origin.

## 5. A worked layout for one domain

Because subdomains are free and covered by Universal SSL, one domain can hold a whole ecosystem:

- `example.com` (and `www.example.com`): the main site (Cloudflare Pages)
- `<app>.example.com`: one first-level subdomain per live app or demo
- `photos.example.com`: a custom domain on a Cloudflare R2 bucket (object storage) for media
- `api.example.com`: Cloudflare Workers API endpoints

Keep the naming consistent: `www` for the main-site redirect, `preview` or `dev` for staging, clean product names for live apps, and `<app>-staging` rather than `staging.<app>` so everything stays on the free certificate.

## Quick reference

1. **Name:** subdomains (`*.example.com` is a wildcard subdomain).
2. **Count:** free and practically unlimited (hundreds of records on Cloudflare Free, or unlimited via `*`).
3. **Free SSL rule:** `example.com` + all **first-level** subdomains are covered by Universal SSL.
4. **Avoid multi-dots** (`a.b.example.com`) unless you pay for ACM; use hyphens (`a-b.example.com`) instead.

## See also

- [Coming-soon page and subdomains](coming-soon-page-and-subdomains.md)
- [Repo structures for multi-domain apps](../architecture/repo-structures-multi-domain-apps.md)
