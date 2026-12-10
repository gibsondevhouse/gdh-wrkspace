---
name: plan-scribe
description: >-
  USE FOR: brainstorming features or refactors, researching architectural options,
  and scribing structured, phased implementation plans and specifications.
  DO NOT USE FOR: single-step trivial edits or executing an already-approved plan
  without planning changes.
---

# Plan Scribe: Brainstorming, Research & Actionable Planning

A structured workflow to move from ambiguous ideas and rapid brainstorming to concrete, implementation-ready plans.

## The 4-stage workflow

1. **Brainstorm and probe:** Clarify the primary objective, constraints, and non-negotiables; propose 2-3 distinct approaches with trade-offs; drive convergent decisions with concise questions.
2. **Codebase and technical research:** Inspect existing patterns in the repository, map the impact radius (files, schemas, endpoints, components), and verify dependencies before drafting.
3. **Scribe the actionable plan:** Write the plan using [the plan template](resources/plan-template.md) and [the sample session](examples/sample-session.md) as a reference. Include:
   - Executive summary and objective
   - Brainstorming outcomes and key decisions table
   - Explicit in-scope and out-of-scope boundaries
   - Architecture and interface changes
   - Phased implementation checklist with checkpoint criteria
   - Verification and definition of done commands
4. **Review and hand off:** Present the plan location and ask whether to adjust trade-offs or start Phase 1.

## Gotchas

- Never finalize interfaces or file paths in a plan without inspecting the target codebase first; unverified paths break Phase 1 execution.
- Keep plans scoped to the agreed boundaries; log deferred ideas under Out of Scope rather than sneaking them into later phases.

## Verify

- Confirm every file path, schema, and command named in the plan exists or is explicitly marked as new.
- Confirm the plan includes a concrete Definition of Done command that exercises the changed surface.
