---
title: Solo review gate
kind: guide
status: current
created: 2026-12-03
updated: 2026-12-07
sources:
  - shinjuterasu/process/solo-review-gate.md
tags: [review, solo, process, agents]
---

# Solo review gate

What "In Review" means on a one-person team. Observed on 2026-12-03: "In Review" had parked five tickets across two projects with nobody to review them. This document gives the state a definition; a self-review skill is its executable form.

## The problem it solves

Most of a solo engineer's code is now agent-written to spec. The quality ceiling is set not by writing speed but by **verification**: the one human's leverage is catching what the agent missed. The canonical example is an app whose entire authentication was one client-settable header: well-structured code, obvious-in-review flaw (see [Trust boundaries and request identity](../security/trust-boundaries-and-request-identity.md)). Review therefore cannot be a vibe; it needs a checklist and an exit.

## The gate

A ticket may sit in "In Review" only while these are being produced, and never past them:

1. **Acceptance-criteria read-back:** diff judged against the ticket, not against itself.
2. **Cold diff read:** at a day's distance or more, or after a context switch.
3. **Security checklist:** for any qualifying diff (endpoints, auth, rendering, SQL, headers, config), the pass/fail/n/a list from the security guides.
4. **Adversarial agent pass:** an agent hunts bugs under instructions not to flatter; the human verifies each claim.
5. **Executed gates:** check/lint/test/build output recorded.
6. **Exit decision:** *promote* (merge per the branch flow, ticket → Done, changelog line) or *park* (fix now, split to a new ticket, or revert). No third state.

## Cadence rule

Anything In Review for more than **3 days** is stale by definition: run the gate or move it back to Todo with a note. The weekly glance at your tracker checks exactly this column (see [Cadence](cadence.md)).

## Pitfalls

- Treating "In Review" as a holding pen. It is a state with an exit, and the exit is one of two words.
- Accepting an agent's bug report without reproducing it. Step 4 is two halves; the second is the human's.

## See also

- [Definition of done](definition-of-done.md)
