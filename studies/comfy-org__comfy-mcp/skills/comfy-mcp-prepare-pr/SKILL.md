---
name: comfy-mcp-prepare-pr
description: "Prepares a pull request to Comfy-Org/comfy-mcp that fits how the team works: small, one change, titled in their style, template filled in, CLA and CI handled, review bots answered. USE FOR: 'open a PR to comfy-mcp', getting a comfy-mcp branch ready for review, writing the PR title and description, answering CodeRabbit or maintainer comments on a comfy-mcp PR, a comfy-mcp PR that is stuck. DO NOT USE FOR: writing the code change itself (use comfy-mcp-add-tool), pull requests to other repos."
metadata:
  source_repo: "Comfy-Org/comfy-mcp"
  source_commit: "42cf0d1ccec128c9c4c2056b8efa0317d30dc73e"
  generated: "2026-12-05"
  created: "2026-12-05"
  updated: "2026-12-07"
---

# Prepare a pull request for comfy-mcp

Produces a PR the maintainers can merge without asking for anything, and prevents the delays that held up other contributors for two months: an unsigned CLA, a draft nobody reviews, CI that never ran.

The agent prepares everything and hands it to the user. The user opens the PR and posts every comment themself.

## Before you start

- The change is done and follows `comfy-mcp-add-tool`.
- Read `studies/comfy-org__comfy-mcp/contrib/conventions.md` and `review-patterns.md`.
- Check the open PRs upstream for the same files: `gh pr list -R Comfy-Org/comfy-mcp`. If one overlaps, tell the user before going further.

## Steps

1. Check the size. One change, ideally under about 200 changed lines. If the branch does two things, split it. The same-day merge was 114 lines (PR #319); the 80-file PR is still open (PR #248).
2. Rebase the branch onto the current upstream `main`. Run the three checks again afterwards.
3. Write the title: `type(scope): a sentence saying what is now true`. Types: `fix`, `feat`, `docs`, `test`, `refactor`, `ci`, `chore`. Scope is usually the tool name. The title becomes the commit on `main`.
4. Fill in every section of `.github/PULL_REQUEST_TEMPLATE.md`:
   - **Summary:** what the PR does, two or three sentences.
   - **Changes:** a short list.
   - **Motivation:** what was wrong and who it affects. Link the issue with `Closes #N`.
   - **Testing:** tick only the boxes that are true. Under "Tested manually", say what was run, against which `comfy-cli` version, and what came back.
   - **Additional Notes:** tests that already fail on unmodified `main` on this computer, listed, so the reviewer knows they are not yours.
5. Draft the CLA comment for the user to post right after opening the PR, alone in its own comment: `I have read and agree to the Contributor License Agreement`
6. Hand the user the title, the description and the CLA sentence. The user opens the PR as ready for review, not as a draft.
7. After it is open: if no CI run starts within a few days, the runs are waiting for a maintainer's approval. Draft a short, polite note saying so.
8. For each review-bot finding, check it against the code first. Then draft a reply in the shape the merged contributors used: whether it was real, what was fixed, in which commit, which test was added, what was run and the result.
9. Record the PR in `studies/comfy-org__comfy-mcp/contrib/my-prs.md`.

## Gotchas

- Never open the PR, comment, react or push to the upstream repo on the user's behalf. Prepare the text; the user posts it.
- The CLA comment must come from the account that made the commits, and contain exactly that sentence.
- A draft PR gets no bot review and no human review.
- Do not mention ticket numbers from any private tracker. Describe the change on its own terms.
- If a maintainer asks for the fix to be narrower, narrow it. They protect users on released versions of `comfy-cli` before they accept a general fix (PR #291).
- Maintainers label agent-written comments "Agent-drafted". If the user wants to do the same, add that line at the top.
- A long silence is usually process, not rejection. Three merged outside PRs waited 63 to 116 days.

## Verify

- `ruff check .`, `ruff format --check .` and `pytest -q` pass on the rebased branch, apart from tests that already failed on `main`.
- The description has all five template sections and no empty ones.
- `git diff upstream/main --stat` shows only files this change needs.
- The CLA sentence is ready for the user to post.
