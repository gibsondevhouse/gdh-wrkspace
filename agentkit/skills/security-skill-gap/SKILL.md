---
name: security-skill-gap
description: "Scrutinizes security issues, misconfigurations, vulnerabilities and past security failures in a project or its infrastructure, root-causes each, then writes or updates preventative skills (general ones in agentkit/skills/, project ones in the project's private suite), guides in knowledge/security/, and an audit closure note, so the same gap is prevented by default next time. USE FOR: 'turn these security findings into skills', after a security-gate fail, a near miss or an incident, a periodic security sweep of one project. DO NOT USE FOR: the pre-merge checklist on one diff (use security-gate), non-security friction and knowledge gaps (use my-dev-xp), general code debt (use tech-debt-audit)."
metadata:
  created: 2026-12-02
  updated: 2026-12-07
  source: shinjuterasu
---

# Security skill gap analyzer

Examine security weaknesses, near misses and failures, then encode preventative guardrails into skills and guides so future builds avoid the same vulnerabilities by default.

## Before you start

- `<private_root>` is `machines.<hostname>.private_root` in `config/settings.local.json`; when unset, it is this repo's `private/` folder.
- Read what already exists so you extend rather than duplicate: `knowledge/security/` (the baseline, auth and session pitfalls, safe rendering and SQL, trust boundaries), the security skills in `agentkit/skills/` (`security-gate` and its `references/`), and the project's `<private_root>/projects/<project>/audits/`.

## Steps

1. **Gather security evidence in scope:**
   - Inspect the workspace for common risk surfaces:
     - **Auth and sessions:** cookie flags (`HttpOnly`, `Secure`, `SameSite`, `Domain` scoping across subdomains), token handling, auth middleware.
     - **Secrets and env:** `.gitignore`, `.env*` handling, hardcoded keys, client-exposed public versus private bindings (`wrangler.jsonc`, `PUBLIC_*` vars).
     - **Headers, CORS and origins:** `Access-Control-Allow-Origin` (never `*` with credentials), CSP, `noindex` or access control on preview URLs, CSRF protection on forms and serverless functions.
     - **Input validation and dependencies:** schema validation (Zod or similar), SQL and HTML injection sinks (`{@html ...}`, `innerHTML`), `pnpm audit` or equivalent advisories.
   - Review any user-reported security failures, `security-gate` fails, past audit notes in `<private_root>/projects/<project>/audits/`, and the project's `friction.md`.

2. **Root-cause each security gap.** For each finding or failure, identify:
   - **What failed or could fail**, and its blast radius.
   - **Why it happened:** a missing check, an unsafe default, a framework or platform gotcha.
   - **The preventative rule** that would have blocked it at authoring or review time.

3. **Write or update the preventative skill or guide.** Pick the home by who needs it:
   - A rule any project needs: a general skill. Extend `security-gate` (or its `references/`) when it is a checklist item; otherwise `python tools/new.py skill <name>` scaffolds `agentkit/skills/<name>/`. No project name inside.
   - A rule only this project needs: `<private_root>/projects/<project>/skills/<name>/SKILL.md` from `templates/skill/SKILL.md`, installed with `python tools/sync.py push <project> --apply`; or a line in the project's `instructions.md` when it is a fact, not a procedure.
   - A concept the developer must understand: a guide, `python tools/new.py guide security "<Title>"`, written in the `tell-me-about` structure with the instance removed.
   - Each skill includes a clear `name`, a `description` saying **when** to trigger, **non-negotiable guardrails** (concrete do and do-not rules with examples), and a `## Verify` section with the exact commands or checks to run before marking work done.

4. **Log the audit closure.** When analyzing a specific project, record the findings, fixes and the guardrails added in `<private_root>/projects/<project>/audits/<date>-<slug>.md`, and add its line to `<private_root>/INDEX.md`. Add a growth-note-sized line to `<private_root>/xp/backlog.md` when a finding reveals something the user should learn, so `my-dev-xp` tracks it.

5. **Verify** (see below).

## Gotchas

- A guardrail that names the project's domain or host is private. The pattern ("every property on your domain") goes in the general skill; the instance goes in the project's suite.
- Do not write the vulnerable value into any file to illustrate it: no real keys, tokens or cookies, even redacted ones that keep their prefix. The check command's secret scan is deliberately broad.
- Extending `security-gate` beats a new skill nobody will trigger. Add a new skill only for a procedure with its own moment, such as a post-incident sweep.
- Findings and fixes are two different things. This skill writes the guardrail; fixing the project's code is the user's change, with their yes.

## Verify

- Every new or updated `SKILL.md` exists, has valid frontmatter, and contains concrete, testable steps under `## Verify`.
- Every finding in the audit note links to the guardrail that now prevents it, or says why none can.
- `python tools/check.py` passes: skills validated, no personal paths, no secret-shaped strings.
