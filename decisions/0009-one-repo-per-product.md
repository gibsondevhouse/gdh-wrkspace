---
title: One repository per product
kind: decision
status: accepted
created: 2026-12-03
updated: 2026-12-07
sources: ["shinjuterasu/decisions/0005-polyrepo-per-product.md"]
---

# One repository per product

## Context

Each product (a marketing site, a pre-launch page, several applications on their own subdomains) has an independent stack, deploy target and lifecycle. The trade-offs between one repo per product, a monorepo, a hybrid and a monolith are worked through in `knowledge/architecture/repo-structures-multi-domain-apps.md`; this record fixes the choice.

## Decision

Each product lives in its own repository, with its own deploy, connected through the three-tier branch flow (`0008`). Shared knowledge, decisions and agent files live in the workspace (this repo and its private counterpart), kept beside the product repos, **not** in a shared code package, until two repos genuinely need the same code.

## Rejected

- **Monorepo:** couples unrelated stacks and deploys, and needs heavier tooling than a solo developer can justify.
- **A shared component package now:** premature. Vendoring a small UI kit covers reuse until real duplication appears.

## Consequences

Easier: a repo can be archived, rewritten or handed off without touching the others. Launch-day cutovers (a pre-launch page replaced by the real site) are a DNS change, not a merge.

Harder: no toolchain enforces consistency across repos. The repo baseline standard (`knowledge/process/repo-baseline.md`) and the installed skills carry it instead.

Reopen only when the same code is duplicated across two or more repos.
