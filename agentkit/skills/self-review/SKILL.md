---
name: self-review
description: "Solo code-review gate that gives 'in review' a real meaning on a one-person team: re-anchors on the acceptance criteria, cold-reads the diff, runs the security gate, gets an adversarial agent pass, verifies by running the project's checks, and ends in an explicit promote-or-park decision with evidence. USE FOR: a branch or ticket reaching in review, before promoting main to dev or dev to stable, 'is this ready to merge'. DO NOT USE FOR: trimming a drifted branch first (use scope-recalibration), the security checklist alone (use security-gate), the branch mechanics of the promotion (use branch-promotion)."
metadata:
  created: 2026-12-03
  updated: 2026-12-07
  source: shinjuterasu
---

# Self-review (solo review gate)

"In review" on a solo team means **this gate ran**, not that the work is waiting for a reviewer who does not exist. The reviewer is you-at-a-distance plus an agent; the output is a promote or park decision. The standard behind it is `knowledge/process/solo-review-gate.md`; the bar it enforces is `knowledge/process/definition-of-done.md`.

## Before you start

- `<private_root>` is `machines.<hostname>.private_root` in `config/settings.local.json`; when unset, it is this repo's `private/` folder. The project's changelog and friction log live under `<private_root>/projects/<project>/`.

## Steps

1. **Re-anchor on the ask:** read the ticket's acceptance criteria in your tracker (or the original request). List them. The review judges the diff against *these*, not against what the code happens to do. Scope drifted? Run `scope-recalibration` first. **If you use Linear:** `get_issue` returns the issue with its description and criteria.

2. **Cold read the diff:** `git diff <base>...HEAD`, file by file, ideally a day after writing or after an unrelated task. For each file note: does this belong in this PR, and would a stranger understand it without the commit messages?

3. **Run the security gate:** `security-gate` on the same diff. Its checklist is part of this review's evidence.

4. **Adversarial agent pass:** have an agent review the diff with a prompt that forbids agreement-seeking: "List the three most likely bugs in this diff and the input that triggers each. Do not praise the code." Verify each claim yourself; an agent finding is a lead, not a verdict.

5. **Verify by execution, not inspection:** run the project's declared gates (its one check command, per `knowledge/process/definition-of-done.md` and the project's test class in `knowledge/testing/`): check, lint, tests, build. Record the actual pass or fail output. "Should pass" is not evidence.

6. **Decide: promote or park.**
   - **Promote:** all acceptance criteria met, gates pass. Merge or promote per `branch-promotion`, move the ticket to done, and add the entry to `<private_root>/projects/<project>/changelog.md` with the ticket ID and the commit. **If you use Linear:** `save_issue` with the done state.
   - **Park:** something fails or is out of scope. Either fix now (small), split to a new ticket (created in your tracker, noted in the PR), or revert the piece. A ticket never sits in review longer than one of these three.

7. **Log the lesson:** a bug this gate caught that a written rule would have prevented goes to `<private_root>/projects/<project>/friction.md`; then `my-dev-xp` (close mode) encodes it as a guide or skill, or `security-skill-gap` when it is a security finding. Twice on the same project makes it a `gear-up` rule.

## Gotchas

- Reading the diff the minute after writing it finds nothing. Put a task, or a night, between writing and reviewing.
- The agent pass is only useful with the no-praise prompt. An agent asked "does this look good?" says yes.
- A gate that was skipped because "it takes too long" is a park, not a promote. Fix the gate's speed as its own ticket.
- Never merge, push or move a ticket without the user's ask; the decision is the output, the action is theirs.

## Verify

- The review note (PR comment or ticket comment) contains: the acceptance criteria list, the gate command outputs, the agent findings with your verdict on each, and the explicit promote or park decision. No note, still in review.
- On promote: the changelog entry exists with ticket and commit.
- On park: the fix, the new ticket, or the revert is named in the note.
