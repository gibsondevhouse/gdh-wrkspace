---
name: code-reality
description: "Reconciles the true state of one of the user's projects across four sources: the tracker (issues and docs), the written state (the project's progress log, brief and rulebook), the GitHub remote (branches, PRs, CI) and the code on disk; surfaces drift, unpushed work, stale tickets and undocumented behaviour, and brings the progress log back in line. USE FOR: 'what is actually built', 'what shipped', 'what drifted', 'is the tracker out of sync', a stale progress log, the start of a planning session. DO NOT USE FOR: trimming one branch back to its ticket (use scope-recalibration), judging whether a branch can be promoted (use self-review), scoring the project on the rubric (use grow-my-brain)."
metadata:
  created: 2026-12-02
  updated: 2026-12-07
  source: shinjuterasu
---

# Code reality audit

Perform a deep, evidence-backed reconciliation across **the tracker**, **the written state**, **GitHub** and **disk** to surface drift, unpushed work, stale tickets and undocumented behaviour. The output is a drift table and an updated progress log.

## Before you start

- `<private_root>` is `machines.<hostname>.private_root` in `config/settings.local.json`; when unset, it is this repo's `private/` folder.
- The project's written state lives in `<private_root>/projects/<project>/`: `brief.md`, `progress.md`, `changelog.md`, `friction.md`, `decisions/`. If the folder is missing, say so and create `progress.md` from `templates/progress.md` at the end.

## Steps

1. **Identify scope and project:**
   - Determine the active workspace, repository name and tracker project from the project's `AGENTS.md`, `README.md` or `package.json`, and from `<private_root>/projects/<project>/brief.md` ("How work is planned").
   - Confirm the project is listed under `machines.<hostname>.projects` in `config/settings.local.json`.

2. **Inspect disk (the actual local state):**
   - Run `git status -sb`, `git log -n 10 --oneline` and `git branch -a`.
   - Inspect key source directories, route and endpoint trees, and config files (`package.json`, `wrangler.jsonc`, `firebase.json`, or whatever the stack uses).
   - Run the project's non-destructive checks (its one check command, or `check`, `lint`, `build`, `test` scripts if present) and record the actual pass or fail output.

3. **Inspect GitHub (the remote state):**
   - Run `gh repo view`, `gh pr list --state all --limit 10`, `gh run list --limit 5`, and `git fetch --dry-run` / `git rev-list --left-right --count HEAD...@{u}` (when an upstream exists).
   - Note unpushed commits, open PRs, failing CI runs, or a missing remote.

4. **Inspect the tracker (the planned and claimed state):**
   - List the project's issues and documents in your tracker, and compare each status (done, in progress, to do, backlog) against what is actually implemented on disk and pushed to GitHub.
   - **If you use Linear:** the Linear MCP tools `list_issues`, `get_project` and `list_documents` give the same view.

5. **Inspect the written state:**
   - Read the project's `AGENTS.md` and `README.md`, and `<private_root>/projects/<project>/progress.md`, `brief.md` and `changelog.md`, for stale status lists, outdated stack notes, or architectural changes nobody wrote down.
   - Check `knowledge/` for any guide the project's `AGENTS.md` points at, and whether the code still does what the guide says.

6. **Report the reality matrix and next actions:**
   - Present a concise **drift and reality table** comparing **Tracker | Written | GitHub | Disk** for each feature or milestone.
   - Highlight:
     - **Phantom done:** marked done in the tracker or the progress log, missing or broken on disk or GitHub.
     - **Silent progress:** built on disk, not pushed to GitHub, or still to-do in the tracker.
     - **Doc drift:** the written state contradicts actual config, routes or dependencies on disk.
   - Offer concrete cleanup actions: update tracker statuses, commit and push, fix `AGENTS.md`, rewrite `progress.md`.

7. **Bring the progress log in line.** With the user's yes, rewrite the "Now", "Next" and "Blocked" sections of `<private_root>/projects/<project>/progress.md` from the table, bump `updated`, and add any shipped work the changelog missed to `changelog.md`. Anything that went wrong twice goes to `friction.md`.

## Gotchas

- The table is only as honest as step 2. "Should pass" is not a result; run the check and paste what it printed.
- Never change tracker statuses, commit or push without the user's yes. The audit reports; the user decides.
- Read-only on the project's code. A doc-drift finding is a line in the table, not an edit to the project.
- The written state is in the private overlay. Do not quote it into any public file.

## Verify

- The drift table has one row per feature or milestone, with a source cited in every cell (a commit, a PR, an issue, a file path) or `n/a`.
- `<private_root>/projects/<project>/progress.md` matches the table and has today's date in `updated`.
- The check command's real output is in the report.
