---
title: Conventions: comfy-org/comfy-mcp
kind: reference
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - https://github.com/Comfy-Org/comfy-mcp
source_commit: 42cf0d1ccec128c9c4c2056b8efa0317d30dc73e
tags: []
---

# Conventions: Comfy-Org/comfy-mcp

The rules for contributing, written and unwritten. Each point links to where it was seen.

## Before you write code

- Read `AGENTS.md`. `CONTRIBUTING.md` says so, and the one architecture rule is there: every tool is a passthrough to `comfy-cli`. A PR that breaks it "will be asked to change". (`CONTRIBUTING.md`)
- If your idea needs new behavior, it probably belongs in `Comfy-Org/comfy-cli`, not here. (`AGENTS.md` lines 18-20)
- Check the open PRs for the same files. Maintainers warn about overlaps, and rebasing is your job. (PR #291, comment of 2026-10-20)

## Setting up

- Python 3.10 or later. `pip install -e '.[dev]'`. (`CONTRIBUTING.md` "Dev setup")
- The tests need no ComfyUI and no `comfy` program. (`CONTRIBUTING.md`)
- Some tests may fail on your computer before you change anything. Run them on unmodified `main` first so you know which. Contributors who did this said so in the PR, and it was accepted. (PR #278, comment of 2026-11-17)

## Branch, commit and PR title

- Fork, then branch off `main`. (`CONTRIBUTING.md` "Opening a pull request")
- Outside contributors' branch names read `fix/<what-it-fixes>` or `feat/<what-it-adds>`, for example `fix/surface-validation-error-details`. (merged PR branch names)
- Title: `type(scope): a sentence saying what is now true`. Types seen: `fix` 73, `feat` 62, `ci` 52, `docs` 31, `chore` 22, `refactor` 14, `test` 8. The scope is usually the tool name. Example: `fix(fetch_outputs): stop requiring out_dir the CLI already defaults`. (`git log` at `42cf0d1`)
- Your PR is squashed into one commit on `main`, and the title becomes the commit subject with `(#number)` added. So the title matters more than your individual commits. (272 of 278 subjects end in a PR number)
- The body explains what was wrong, what was verified and how. (commit `42cf0d1`)

## The PR itself

- Fill in every section of the template: Summary, Changes, Motivation, Testing, Additional Notes. Tick the four testing boxes honestly. (`.github/PULL_REQUEST_TEMPLATE.md`)
- Open it ready for review, not as a draft. The review bot skips drafts, and the maintainer asks you to "mark it ready for review once CI is green". (PR #286 bot comment; PR #248, 2026-10-20)
- Add the tool's test in the same PR. (`CONTRIBUTING.md`)
- If you change the tool set, the architecture rule or the toolchain, update `README.md` and `AGENTS.md` too. (`CONTRIBUTING.md`)
- Add a line under "Unreleased" in `CHANGELOG.md` for a change users will notice. (`CHANGELOG.md`, entry for PR #278)
- Keep it small. A 114-line fix with one commit merged the same day (PR #319). An 80-file, 5,861-line PR has been open since 2026-08-20 (PR #248).

## What runs on your PR

| Check | What it wants | Required to merge? |
|---|---|---|
| `test (py3.10)`, `test (py3.14)` | `ruff check .`, `ruff format --check .`, `pytest -q` all pass | Yes |
| `cla-assistant` | You signed the CLA (see below) | Yes |
| Secret scanning (TruffleHog) | No credentials in the pushed commits | Runs on every PR |
| Public Repo Hygiene | No internal names or ticket-shaped tokens | Runs on every PR |
| AGENTS.md Integrity | `AGENTS.md` still passes the shared check | Runs on every PR |
| CodeRabbit, Cursor review, Socket | Automated review and dependency checks | Maintainers expect the findings handled |

Source: `.github/workflows/`; maintainer comment on PR #284, 2026-10-30, naming the three required checks.

- As a first-time contributor, your CI runs wait for a maintainer to approve them. This once took two months to be noticed. If nothing runs for a few days, say so politely in the PR. (PR #278, 2026-11-17: "gated on a first-time-contributor approval, not on review, and that is on us")

## The CLA

A CLA (Contributor License Agreement) is a legal form saying the project may use your code.

- Sign it by posting one comment on your PR with exactly this text and nothing else: `I have read and agree to the Contributor License Agreement`. Post it from the account that made the commits. (PR #284, comment of 2026-11-18)
- Do it the day you open the PR. One finished fix waited 58 days on this alone. (PR #284)

## Things that will get a PR sent back

- An HTTP client, or behavior that belongs in `comfy-cli`. (`AGENTS.md`)
- Adding `comfy-cli` as a dependency. (`AGENTS.md` "Toolchain")
- A test that builds its own fake of the CLI instead of using `tests/conftest.py`. (`AGENTS.md` "Tests")
- A `paths` filter on the CI workflow's `pull_request` trigger. (`AGENTS.md` "Toolchain")
- Secrets, internal hostnames, or ticket numbers anywhere, including test data. A fake credential in a URL must be written `https://<user>:<pass>@host`. (`AGENTS.md` "Destined-public hygiene")
- A dependency floor that is lower than what your tests import. (PR #284, 2026-10-20)

## Unwritten

- The maintainers work with coding agents and say so. Comments drafted by an agent are labeled "Agent-drafted". Doing the same is in keeping with the house style. (PR #291, 2026-11-23)
- Answer a review bot the way the merged contributors did: say whether the finding was real, what you fixed, in which commit, and what you ran afterwards. (PR #278 comments, 2026-09-18)
- No response-time promise: reviews are "best-effort". (`CONTRIBUTING.md` "Response times")
- Branch protection needs zero approving reviews, so green required checks plus a maintainer's merge is the whole gate. (PR #284, comment of 2026-11-18)

## Good first places to look

No issue carries a newcomer label. Open issues tagged `bug` on 2026-12-05 include #257, #300, #301, #302 and #305. Before picking one, check that no open PR already touches it: maintainers had PRs open for several areas (#322, #333, #334, #337).
