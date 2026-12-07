---
title: Review patterns: comfy-org/comfy-mcp
kind: reference
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - https://github.com/Comfy-Org/comfy-mcp
source_commit: 42cf0d1ccec128c9c4c2056b8efa0317d30dc73e
tags: []
---

# Review patterns: Comfy-Org/comfy-mcp

What reviewers ask for, with links to real comments. Read from PR-level comments and review summaries on PRs #221, #248, #278, #284, #286, #291 and #319. Inline comments on single lines of code were not read.

## Who reviews

| Reviewer | Role | What to expect |
|---|---|---|
| CodeRabbit, Cursor review | Bots, first on every PR | Line-level findings within minutes. Skips drafts. |
| The maintainers | Human review, after the bots | A change request names the case that would break and the narrow fix; an approval is often followed by a rebase request. Notes on individual reviewers are private. |

## What gets asked for, again and again

1. **Green CI and bot findings handled before a human looks.** The same message went to four PRs on one day: "Before this goes to the team for review, CI needs to pass, and any findings it reports should be addressed in this PR." (PRs #248, #278, #284, #291, comments of 2026-10-20)
2. **Rebase onto `main`.** Asked on #221, #248, #278 and #291. `main` moves fast: "about 55 commits" in three months. (PR #221, 2026-11-14)
3. **Don't break users on released versions.** The one detailed change request read: forward the target "only when the host is loopback... and keep today's behavior for non-loopback hosts". (PR #291, change request)
4. **A test for each side.** "A test for each side would be great." (PR #291, change request)
5. **Version floors that match the code.** A new test imported something that only exists from `mcp` 2.1.0, so the floor had to rise. (PR #284, 2026-10-20 and 2026-11-14)
6. **Proof that the thing you depend on exists.** "Which ComfyUI Desktop version and OS did you see [these files] on? I couldn't find `port-locks` in the current... source." (PR #278, 2026-11-14)
7. **Sign the CLA.** Asked three times on one PR. (PR #284)

## What gets praised

- **Small and exact:** "this is a clean fix... The regression tests across both the run and streaming paths are great. Merging." (PR #319, approval)
- **Careful when unsure:** "the conservative 'exactly one live lock or do nothing' design is good." (PR #278, 2026-11-14)
- **Checking your own work past what was asked:** a contributor searched the whole README for the same class of mistake after the bot found it twice, and fixed four more. (PR #278, "Proactive follow-up", 2026-09-18)
- **Fixing what users feel:** a fix was called "one of the most user-visible bugs in the queue". (PR #284, 2026-11-14)

## How merged contributors answered the bots

Each round on PR #278 followed one shape: say the finding was verified against the source, say what was fixed and in which commit, add a test, then list what was run locally and the result. Four rounds, one day.

## What happened to outside PRs

| PR | Size | Opened | Outcome | What decided it |
|---|---|---|---|---|
| #319 | +114 -9, 1 commit | 2026-11-17 | Merged the same day | Small, one thing, regression tests, CLA signed at once |
| #284 | +68 -1 | 2026-09-21 | Merged after 63 days | Code approved early. Waited on the CLA comment, then on a stale check. |
| #278 | +714 -29, 13 commits | 2026-09-18 | Merged after 66 days | Four bot rounds answered well. Waited on CI approval, a change request, and two rebases. |
| #221 | +136 -21, 12 commits | 2026-08-08 | Merged after 116 days | Doc corrections. Sat approved while `main` moved; needed a rebase. |
| #291 | +662 -52 | 2026-10-17 | Open | Change made as asked. Waiting on a rebase and a second look. |
| #248 | +5,861 -1,489, 80 files | 2026-08-20 | Open, draft | Rewrites the server's structure and adds a transport. Conflicts with `main`. Never reached human review. |
| #286 | +4,628 -53, 24 files | 2026-10-04 | Closed the same day by its author | Opened against the wrong repository. |

## What this tells you

- Size decides speed more than anything else.
- Most of the waiting was process, not code: CI approval, the CLA, rebases. You control two of those three.
- A big restructuring PR from outside has not landed. The one-file layout of `server.py` is theirs to change.
