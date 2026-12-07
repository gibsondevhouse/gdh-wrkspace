---
name: tech-debt-audit
description: "Analyzes a codebase for technical debt (duplication, dead code, type-safety gaps, oversized modules, dependency rot, suppressed lints, fragile patterns), scores each finding by impact and effort, and drafts a prioritized, phased resolution plan saved to the project's private audits folder. USE FOR: 'audit tech debt', 'what should we refactor first', 'pay down debt', a quarterly health check of one project, before a large feature on a messy module. DO NOT USE FOR: security findings (use security-skill-gap or security-gate), one branch's scope (use scope-recalibration), reconciling tracker versus disk (use code-reality)."
metadata:
  created: 2026-12-02
  updated: 2026-12-07
  source: shinjuterasu
---

# Tech debt audit

Scrutinize the workspace for accumulated technical debt, categorize findings by impact and effort, and produce a concrete, phased resolution plan.

## Before you start

- `<private_root>` is `machines.<hostname>.private_root` in `config/settings.local.json`; when unset, it is this repo's `private/` folder. The plan is saved under `<private_root>/projects/<project>/audits/`.
- Read `knowledge/process/definition-of-done.md` and the project's `AGENTS.md`: the plan must not propose anything the project's own rules forbid.

## Steps

1. **Establish context:**
   - Identify the project, stack (`package.json`, `tsconfig.json`, `wrangler.jsonc`, `pyproject.toml`, or whatever applies) and active constraints (the project's `AGENTS.md`, decisions in its `decisions/` folder or `<private_root>/projects/<project>/decisions/`).
   - Run the baseline checks (the project's one check command, or `lint`, `check`, `test`, `build` if present) without modifying code, to capture current health.

2. **Scan for tech debt categories:**
   - **Code and architecture:** duplicated logic, overly large files or functions, tight coupling, premature or leaky abstractions, dead or unreachable code.
   - **Type safety and linting:** `any`, `@ts-ignore`, `eslint-disable` and similar suppressions, loose compiler flags, suppressed framework warnings.
   - **Dependencies and config:** unused packages, outdated or conflicting dependencies, duplicated or drifted config files.
   - **Reliability and tests:** missing validation at boundaries, swallowed errors, missing or skipped tests for critical paths.
   - **Deferred markers:** `TODO`, `FIXME`, `HACK`, `XXX` comments and temporary workarounds.

3. **Score and prioritize findings.** For each finding, record:
   - **Location:** exact file path(s) and line range(s).
   - **Symptom and root cause:** what is brittle or costly to change.
   - **Impact:** high / medium / low (blast radius, bug risk, velocity drag).
   - **Effort:** quick win (under 30 minutes) / medium (1 to 3 hours) / major (multi-file or multi-PR).

4. **Draft the phased resolution plan:**
   - **Phase 1, quick wins and hygiene:** dead code removal, unused dependencies, lint and type suppressions that can be fixed cleanly now.
   - **Phase 2, structural refactors:** deduplicating shared helpers, splitting oversized modules, tightening boundaries.
   - **Phase 3, deeper hardening:** dependency upgrades, test coverage gaps, architectural migrations.
   - Include exact **verification criteria** for each phase: the commands or tests that must pass.

5. **Save and track:**
   - Save the plan as `<private_root>/projects/<project>/audits/<date>-tech-debt.md` and add its line to `<private_root>/INDEX.md`.
   - Offer to create follow-up tickets in your tracker, one per phase or per major finding. **If you use Linear:** `save_issue` creates them; link the audit note's path in each description.
   - A finding that is really a repeated agent mistake goes to `<private_root>/projects/<project>/friction.md` as well, where `gear-up` turns it into a rule and a check.

## Gotchas

- Read-only. The audit never edits the project; the plan is the output, the user runs it.
- A suppression with a comment explaining why is a decision, not debt. Check the project's decisions before listing it.
- Effort estimates without a location are guesses. Every finding cites file and lines.
- The baseline check output from step 1 is the "before" picture; keep it in the note so each phase can be measured against it.

## Verify

- The audit note exists, every finding has location, impact and effort, and each phase has verification commands.
- The baseline check output from step 1 is recorded in the note.
- Follow-up tickets, if created, link back to the note.
