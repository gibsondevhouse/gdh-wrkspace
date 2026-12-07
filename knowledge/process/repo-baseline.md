---
title: Repo baseline
kind: standard
status: current
created: 2026-12-03
updated: 2026-12-07
sources:
  - shinjuterasu/process/repo-baseline.md
tags: [repo, baseline, conventions, branching, secrets]
---

# Repo baseline

What every repo you own must have. Observed on 2026-12-03: five repos, five different convention setups (some with an `AGENTS.md` and `CLAUDE.md` pair, one with a differently named instructions file, two with a README only, one with nothing at the root and hundreds of megabytes of media committed). This baseline ends that. It applies to every repo, checked on a tech-debt audit and on any first PR to a repo.

## Requirements

1. **Conventions pair.** `AGENTS.md` (canonical, tool-agnostic) + `CLAUDE.md` (imports/summarizes it for Claude Code). Standardize on these names; any other name for the instructions file migrates at the next convenient commit. Both point at the shared knowledge workspace clone on the current machine (the path is per-machine and lives in a local settings file, never in the document) for cross-project guides, decision records, and skills.
2. **Declared test class.** S/A/T per [Testing standards by project class](../testing/testing-standards-by-project-class.md), with the exact gate commands, in the conventions file.
3. **README.** Gets a stranger to a running dev environment and names the deploy target.
4. **Branch flow.** A declared promotion flow (for example `main → dev → stable`), stated in the conventions file; production deploys only from the production branch.
5. **Media/large-file policy.** Binaries over about 1 MB don't live in git. Photography/video → object storage (R2, S3); design references/exports → object storage, a share, or Git LFS. A repo that already has media in history stops adding more now; a history rewrite is optional and only worth it if clone time starts to hurt.
6. **Secrets hygiene.** `.gitignore` covers `.env*` and key files; `.env.example` documents required vars; secrets arrive via platform bindings.
7. **Formatter + linter configured** and runnable by one command; generated files (for example `worker-configuration.d.ts`) excluded and never hand-edited.
8. **Project log** in the private part of the knowledge workspace: `private/projects/<repo>/` with `changelog.md`, `progress.md`, `audits/`.

## Skills source of truth

The knowledge workspace's `agentkit/skills/` is the **single** source of truth for shared skills, installed into each agent's user-level folder by a sync script. A repo-local skills folder is allowed only for skills meaningless outside that repo; anything general graduates into the workspace.

## Exceptions

Requirement 5 tolerates existing history. Nothing else is skipped; a repo that cannot meet a requirement gets a ticket, not an exemption.

## Evidence

- The 2026-12-03 observation across five repos (private note).
- [The system](../ai-agents/the-system.md) is the theory this baseline is the standard for: the conventions pair is the rulebook, the gate commands are the checks.
