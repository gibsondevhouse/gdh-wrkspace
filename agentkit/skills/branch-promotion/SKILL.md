---
name: branch-promotion
description: "Enforces a three-tier git branching workflow (main -> dev -> stable): main is for feature branches and daily integration, dev is the beta branch for stress testing on a preview deploy, stable is the production branch that auto-deploys. USE FOR: before creating a branch, opening a PR, promoting main to dev or dev to stable, deploying, or after a hotfix on stable. DO NOT USE FOR: deciding whether a branch is ready to promote (use self-review), trimming a branch that grew past its ticket (use scope-recalibration)."
metadata:
  created: 2026-12-02
  updated: 2026-12-07
  source: shinjuterasu
---

# Branch promotion (`main` -> `dev` -> `stable`)

Follow this branching and promotion policy on any repository that uses the three-tier flow. The reasoning behind the flow, and how it maps onto a host that deploys from branches (Cloudflare Pages is one), is in `knowledge/architecture/git-branching-and-cloudflare-promotion.md`. A project's `AGENTS.md` says whether it uses this flow and names its check command.

## Branch roles

- **`main`:** default base for `feat/*` and `fix/*` branches, and daily integration.
- **`dev`:** beta and stress-testing branch. The host builds a preview deploy from it.
- **`stable`:** production branch. The host auto-deploys it.

## Rules

1. **Never push or merge directly to `stable`** from a feature branch or `main`. Changes reach `stable` only by promoting from `dev` after verification.
2. **Cut feature branches from `main`:**
   - `git checkout main && git pull`
   - `git checkout -b feat/<short-name>`
3. **Promote `main` -> `dev` for beta and stress testing:**
   - Run the project's one check command (format, lint, type check, build, tests: whatever its `AGENTS.md` names). It must pass; show the output.
   - Open the PR with `gh pr create --base dev --head main`.
4. **Promote `dev` -> `stable` for a production release:**
   - Confirm the `dev` preview passed QA and stress testing, with `self-review` as the gate.
   - Open the PR with `gh pr create --base stable --head dev`.
5. **After any hotfix on `stable`:** merge `stable` back into `dev` and `main` immediately, so the three never diverge.

## Gotchas

- A branch protection rule on `stable` is the only thing that makes rule 1 hold when nobody is looking. Check it exists; if not, that is a `gear-up` item.
- "Equivalent" check commands are not equivalent. Run the one the project names, not the one you remember from another repo.
- Hotfix merges back are the step everyone forgets. Do it in the same sitting as the hotfix.

## Verify

- `git log --oneline stable..dev` and `git log --oneline dev..main` show only what you expect to be waiting for promotion.
- After a hotfix: `git branch --contains <hotfix sha>` lists `stable`, `dev` and `main`.
- The PR that promotes carries the check command's output, or links to the CI run that ran it.
