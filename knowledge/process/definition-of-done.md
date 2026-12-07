---
title: Definition of done
kind: standard
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - shinjuterasu/process/definition-of-done.md
tags: [done, process, gates, review]
---

# Definition of done

What "Done" means on any ticket, in one place, so that every review skill and audit references this instead of implying its own.

## Requirements

A ticket moves to **Done** only when all of the following hold:

1. **Acceptance criteria met.** The ticket's own criteria, as written. No criteria on the ticket? Write them before starting (one sentence per observable outcome).
2. **Gates pass, with output recorded.** The repo's declared verification commands (check/lint/tests/build per its test class in [Testing standards by project class](../testing/testing-standards-by-project-class.md)). "Ran locally, green" with the command output pasted or linked.
3. **Security gate run.** A pass/fail/n/a list against the security checklists exists for any diff touching endpoints, auth, rendering, SQL, headers, or config.
4. **Pushed and merged per branch flow.** Work promoted through the repo's declared branch flow (for example `main → dev → stable`); work that only exists on a laptop is not Done.
5. **Docs follow the code.** The conventions file (`AGENTS.md`/`CLAUDE.md`) updated if behavior, commands, or constraints changed; a settled decision gets a decision record (ADR).
6. **Logged.** One changelog line in the project's private log with the ticket ID; the progress row updated; the tracker status moved.

**Done-done rule of thumb:** if the laptop died tonight, could tomorrow-you (or an agent with no context) see what shipped, why, and how to verify it? If not, something above is missing.

## Exceptions

None. A ticket that cannot meet one of these is split or parked, not marked Done.

## Evidence

- Written after review and reality-check skills each implied their own slightly different "done"; see [Solo review gate](solo-review-gate.md) for the review step.
