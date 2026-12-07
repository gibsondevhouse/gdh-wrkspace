---
title: Git branching and Cloudflare Pages promotion
kind: guide
status: current
created: 2026-12-02
updated: 2026-12-07
sources:
  - "shinjuterasu/architecture/git-branching-and-cloudflare-promotion.md"
tags: [git, branching, cloudflare, pages, deployment, promotion]
---

# Git branching and Cloudflare Pages promotion

A three-tier branching model (`main` -> `dev` -> `stable`) that isolates daily development, beta stress testing and live production on Cloudflare Pages. **Promotion** means moving a change up one tier by pull request, never by deploying straight from the branch you work on.

## Core concepts

Instead of deploying directly from `main`, every change promotes through three explicit branches:

1. **`main` (active integration and fork base):**
   - Where feature branches (`feat/*`, `fix/*`) are cut from, worked on and merged.
   - Safe for experimentation, work-in-progress integration and "everything else".
   - **Does not** auto-deploy to production.
2. **`dev` (beta-stable and stress testing):**
   - Receives merges from `main` once features are ready for end-to-end testing.
   - Deployed by Cloudflare Pages as a **Preview** environment (`dev.<project>.pages.dev` or `preview.example.com`).
   - Must pass `pnpm run lint`, `pnpm run check`, `pnpm run build` and live preview QA before promotion.
3. **`stable` (production auto-deploy):**
   - Configured in Cloudflare Pages as the **Production branch**.
   - Auto-deploys to `example.com` (or `<app>.example.com`) on every merge from `dev`.
   - Protected on GitHub: no direct pushes; only PRs from `dev` (or urgent hotfix PRs).

## How it works

```text
feat/* ──(PR)──► main ──(PR)──► dev ──(PR + QA pass)──► stable
                  │              │                       │
           daily integration   Cloudflare Preview      Cloudflare Production
                               (preview.example.com)   (example.com)
```

### Cloudflare Pages mapping

| Branch | Cloudflare Pages role | Target URL | Purpose |
| --- | --- | --- | --- |
| `stable` | **Production branch** | `example.com` | Live public site (auto-deployed on merge) |
| `dev` | **Preview branch** | `dev.<project>.pages.dev` / `preview.example.com` | Beta-stable and stress testing |
| `main` / `feat/*` | **Branch previews** (optional) | `<branch>.<project>.pages.dev` | Ad-hoc feature previews |

## Worked example: setting it up on a new repo

### 1. Create the branches locally and push

```bash
git checkout -b dev && git push -u origin dev
git checkout -b stable && git push -u origin stable
git checkout main
```

### 2. Configure Cloudflare Pages

In **Workers & Pages -> `<project>` -> Settings -> Builds & deployments**:

- Set **Production branch** to `stable` (instead of `main`).
- Enable **Preview deployments** for `dev` (and bind `preview.example.com` if desired, protected by Cloudflare Access or a `noindex` tag).

### 3. Protect `stable` and `dev` on GitHub

In **GitHub -> Settings -> Branches -> Branch protection rules**:

- **`stable`:** require a pull request before merging; restrict direct pushes.
- **`dev`:** require status checks (`pnpm run lint`, `pnpm run check`, `pnpm run build`) to pass before merging.

## Pitfalls

1. **Tooling defaults expect `main`.** GitHub's default branch is `main`, so `gh pr create` targets `main` by default. That fits `feat/* -> main`, but when promoting `main -> dev` or `dev -> stable`, pass the base explicitly:

   ```bash
   gh pr create --base dev --head main
   gh pr create --base stable --head dev
   ```

2. **Public / open-source repos.** On a private repo, `main` being ahead of `stable` is invisible. On a public repo, contributors who clone `main` see integration code rather than the latest release; add a two-line note in `README.md` pointing users to `stable` for production releases.
3. **Never cherry-pick around `dev` (except true hotfixes).** Merging `main -> stable` directly skips beta testing and causes merge conflicts between `dev` and `stable`. Always promote `main -> dev -> stable`.
4. **Always sync `main` after a hotfix.** If an urgent fix ever goes straight to `stable`, immediately merge `stable` back into `dev` and `main` so the branches do not diverge.

## Quick reference

- **`main`:** forking, `feat/*` branches, daily integration.
- **`dev`:** beta-stable and stress testing (`preview.example.com`).
- **`stable`:** Cloudflare Pages **Production branch** (`example.com`).
- **Promotion commands:** `feat/* -> main`, then `gh pr create --base dev --head main`, QA, then `gh pr create --base stable --head dev`.

## See also

- [SvelteKit + Cloudflare Pages pnpm scripts](../frontend/sveltekit-cloudflare-pnpm-scripts.md), the checks `dev` must pass
- [Repo structures for multi-domain apps](repo-structures-multi-domain-apps.md)
