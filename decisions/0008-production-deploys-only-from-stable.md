---
title: Production deploys only from a stable branch, through a three-tier flow
kind: decision
status: accepted
created: 2026-12-03
updated: 2026-12-07
sources: ["shinjuterasu/decisions/0001-deploy-from-stable.md"]
---

# Production deploys only from a `stable` branch, through a three-tier flow

## Context

Two instruction files in the same web app disagreed about which branch was production: one said `stable`, one said `main`. An agent following the wrong file could treat daily integration work as live. The three-tier flow was already documented and enforced by a skill, but never recorded as a decision, so nothing stopped the drift.

## Decision

Production auto-deploys **only from `stable`**. `main` is for feature branches and daily integration. `dev` is the beta branch, deployed to a preview environment for stress-testing. Promotion is `main → dev → stable`, by pull request, after the gates pass. Nothing merges into `stable` except `dev`. A hotfix made on `stable` merges back into `dev` and `main` at once.

A local-only tool that is never deployed is exempt: `main` plus tags is enough (see `0010`).

## Rejected

- **Deploy from `main`:** no stress-testing stage; one bad merge is live.
- **An environment branch per pull request:** more machinery than a solo team can keep honest.

## Consequences

Easier: every repo answers "what is production?" the same way, so an agent never has to guess. The hosting platform is configured with `stable` as its production branch when the repo is connected.

Harder: three branches to keep in step. The review skill and the promotion skill gate each step; the security gate runs before `dev → stable`.
