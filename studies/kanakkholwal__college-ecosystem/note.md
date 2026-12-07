---
title: kanakkholwal/college-ecosystem
kind: study
status: current
created: 2026-12-04
updated: 2026-12-07
source_repo: https://github.com/kanakkholwal/college-ecosystem
source_commit: 53a0636a
intent: learn
ran: nothing
tags: [nextjs, monorepo, auth, deploy, security, no-tests]
---

# kanakkholwal/college-ecosystem

A read-only study of an open-source campus platform, written to extract patterns worth adopting and failure modes worth avoiding in your own repos.

- **Source:** `github.com/kanakkholwal/college-ecosystem`, cloned at `clones/kanakkholwal__college-ecosystem/`.
- **Pinned at:** `53a0636a` (last human commit 2026-09-19; studied 2026-12-04).
- **Method:** static reading and `git` history only. Nothing was installed, built, or run, so every "this would fail" below is a reading of the code, not an observed failure.

## What it is

A production web app for one engineering college: exam results and rankings, timetables, classroom availability, attendance, polls, a community forum, and a hostel module (room allotment, outpasses, gate checks). It is live and has real users.

| | |
|---|---|
| Size | 757 tracked files, about 84,600 lines of TS/TSX/Go |
| History | 1,301 commits, June 2024 → November 2026 |
| Authorship | One human maintainer; the rest of the commits are Dependabot, ImgBot, and a GitHub Copilot agent |
| Shape | Bun + Turborepo monorepo: `platform` (Next.js 16), `server` (Express), `mail-server` (Next.js on Cloudflare Workers), `go-server` (Go/Fiber, unused) |
| Data | Postgres via Drizzle, MongoDB via Mongoose, Redis |
| Tests | None |

## Read on 2026-12-04, at `53a0636a`

### Strengths

Patterns worth adopting.

#### 1. A typed result envelope for server actions

`apps/platform/src/lib/action-result.ts` defines `ActionResult<T>` (`{ok: true, data}` or `{ok: false, error, outage?}`), a `UserFacingError` class, and `runAction(fallback, fn)`, which turns anything thrown into a result the client can render. Only `UserFacingError` messages reach the user; everything else is logged and replaced with the fallback text. This solves production error masking in server actions without leaking internals, and the `outage` flag lets the UI distinguish "retry later" from "fix your input".

**Adopt:** the same three pieces fit SvelteKit form actions and remote functions.

#### 2. Service-to-service identity done carefully

`apps/server/src/app.ts` guards every `/api` route with a shared secret, and gets the details right:

- Compares with `timingSafeEqual` after a length check.
- Trims the configured secret, because secret managers append newlines.
- Logs a fingerprint (length plus the first 8 hex of a SHA-256) for both expected and received values, so a mismatch is debuggable without printing either secret.
- Mounts the rate limiter *after* the identity check, so the `X-Client-Id` header it keys on is only trusted from the authenticated caller.
- Fails the boot if the secret is missing.

This is the correct form of the header-trust pattern criticised in the trust-boundaries guide of the older knowledge base (not yet migrated to `knowledge/security/`).

#### 3. Comments that record the reason

The infrastructure and auth code explains *why* at the point of decision: why the Docker build uses Node and not Bun, why secrets are not passed as build `ARG`s, why `compress` is off, why only Google is a trusted provider for account linking. A reader can tell which odd-looking lines are load-bearing. See `apps/platform/Dockerfile`, `apps/platform/next.config.mjs`, and `apps/platform/src/auth/index.ts`.

#### 4. A lint ratchet instead of a lint rewrite

When the repo moved from Prettier to Biome, `biome.jsonc` downgraded the rules that fire on pre-existing code to `warn`, with a comment saying to promote each back to `error` as it reaches zero. Lint stays green, new rule families still apply, and the debt is listed in one place.

**Adopt:** use this when introducing a stricter linter to an existing repo.

#### 5. Container and deploy hygiene

- Multi-stage Dockerfiles, non-root runtime user, dependency layer cached on manifests only.
- Server-only secrets are injected at runtime, never baked into the image; module-scope code tolerates their absence during `next build`.
- GitHub Actions authenticates to Azure with OIDC, so no long-lived cloud credential is stored.
- Images are tagged with the commit SHA and deploys roll out by SHA.
- `deployment.md` is a real runbook: bootstrap, free-tier budgeting, domain binding, cut-over, and a rollback path.

#### 6. Auth configuration that anticipates abuse

In `apps/platform/src/auth/index.ts`: org-domain enforcement at both user creation and session creation, privileged profile fields locked on the self-service update endpoint, breached-password checking, database-backed rate limits (with the reason: in-memory limits do nothing on serverless), and encrypted OAuth tokens. `proxy.ts` validates the post-login `next` redirect against the current origin, and treats "could not read the session" as different from "signed out".

#### 7. Type discipline at scale

`strict` is on in every app. Across about 84,600 lines there are 2 `@ts-ignore`, 14 `as any`, and about 37 other `any` annotations.

#### 8. A history that deletes as well as adds

The history includes domain logic that is hard to get right (allotment inside MongoDB transactions, a pausable and resumable scraping stream) and also removals: a SvelteKit migration was attempted and deleted five days later, and unused features, an uploader, and axios were dropped.

### Weaknesses

Failure modes to avoid.

#### 1. No tests, on logic where mistakes hurt people

There is not one test file. The `server` package still has the npm placeholder `test` script. The code that assigns students to hostel rooms, computes class ranks, and decides whether a student may leave campus is verified only by use in production.

By the testing standards of the older knowledge base (not yet migrated to `knowledge/testing/`) this is a Class A app that owes unit tests on domain logic, end-to-end tests on critical paths, and an authorization test.

#### 2. No gate between a push and production

All five workflows are deploy workflows. A push to `main` builds an image and rolls it out to Azure. Nothing runs lint, type-check, or a build on pull requests. The one workflow that does run lint and `bun test` marks both `continue-on-error`. A `staging` branch exists but no workflow uses it.

This is the situation a deploy-from-stable decision and a `main → dev → stable` flow exist to prevent.

#### 3. Commits that cannot be reviewed or bisected

- 67 commits touch more than 30 files. On 2026-09-13, nine commits landed in one day, each touching 31–119 files; one was +14,139 / −9,920 lines.
- Commit messages often do not describe the contents. The auth guard module, the `ActionResult` library, and the rate limiter were all introduced by a commit titled "add deduplication scripts for room members and open outpasses" (145 files).
- 18 commits share the title "Refactor code structure for improved readability and maintainability".
- Only 53 of 1,301 commits are associated with a pull request.

**Lesson:** a security fix that ships inside an unrelated 145-file commit cannot be audited, reverted, or cited later. Security changes get their own commit with a message that says what was closed.

#### 4. Documentation that describes a different repository

- The README documents an `apps/website` app that was deleted in July 2026; the root `package.json` still has its scripts and `docker-compose.yml` still builds it.
- The compose file uses per-app build contexts, but the Dockerfiles state they need the repo root as context. The README's "Quick Start with Docker" would fail at build.
- The README links workflow files under names that do not exist, says production is Vercel, and never mentions Azure, which is where pushes to `main` actually deploy.
- It says the workflows "run linting and tests".

**Lesson:** this is the drift a code-reality check exists to catch. A README that is wrong about how to start the project costs every new contributor an hour.

#### 5. More infrastructure than the repo keeps coherent

- Two primary databases. Postgres holds auth, courses, rooms, and attendance; MongoDB holds results, hostels, community, and polls. Mongoose models for `course` and `room` remain in the tree with zero imports, left over from a partial migration.
- Three deploy targets in use or documented (Azure Container Apps, Vercel, Cloudflare Workers), plus Google Cloud Run in the docs.
- A Go server that no other code references; only Dependabot has touched it recently.
- Dependencies that are installed but unused or disabled: Supabase helpers with no importers, `socket.io` on the server, a PWA plugin commented out of the config.

One standard stack is the countermeasure. Every extra datastore doubles the migration, backup, and local-setup work.

#### 6. Personal data in a public repository

- `apps/go-server/sample_response/2021-batch.json` is a 1.4 MB "sample response" containing what appear to be 112 real student records: names, fathers' names, roll numbers, and per-semester grades.
- About 170 staff and faculty email addresses are hard-coded in source constants. Because hostel staff roles are assigned from one of those lists, changing a warden needs a code change and a deploy.
- Individual results are public by roll number (`/results/:roll` is in the public route list), republishing scraped institutional data with rankings attached.
- There is no `SECURITY.md` or other private reporting channel.

**Lesson:** fixtures are synthetic or anonymised before they are committed; git history keeps the original forever. Role assignments are data, not constants.

#### 7. Authorization is correct in many places but enforced in none

Most server actions do check the caller, but through at least four styles: `assertAdmin()`, `getHostelSession()` plus `hasRole()`, inline role comparisons, and the edge proxy. There is no single enforcement point and no test that proves every action is guarded. Two findings follow from that:

- **An unguarded writer.** `bulkUpdateGenders` in `apps/platform/src/actions/common.result.ts` is exported from a `"use server"` file, writes to the results collection, and checks nothing. It currently has no callers, so it is probably not reachable, but it is one import away from being a public endpoint. The same repo's `hostel-access.ts` carries a comment warning about exactly this.
- **A probable email-verification bypass (unverified).** The user-creation hook merges in a profile object that sets `emailVerified: true` for every new user, including email-and-password sign-ups. If the auth library applies hook output the way its documented merge suggests, an account created with someone else's college address would be stored as verified and could sign in without proving mailbox ownership. The app was not run to confirm this.

**Lesson:** a hook that enriches a new user must never write trust flags. Verification state is set only by the code path that performed the verification. (Recorded in the auth-and-sessions guide of the older knowledge base, not yet migrated to `knowledge/security/`.)

#### 8. Smaller signs of the same habits

- Time-bound rules written as string checks (`username.startsWith("25")` for "the 2025 batch") in both client and server.
- Components of 850–920 lines; 194 of roughly 425 `.tsx` files are client components.
- The platform's `/api/stats` route compares the shared secret with `!==`, while the Express server uses a timing-safe compare for the same secret.
- Package metadata disagrees with itself (repo is MPL-2.0, the `server` package says ISC).

### The system behind it

| Part | What they have | Where |
|---|---|---|
| Rulebook | n/a: no agent rules file was noted in this read | n/a |
| Checks | Lint via Biome with legacy rules at `warn`; the one workflow that runs lint and `bun test` marks both `continue-on-error`; five deploy workflows, none a PR gate | `biome.jsonc`, `.github/workflows/` |
| Proof of done | n/a: only 53 of 1,301 commits are associated with a pull request | `git log` at `53a0636a` |
| Skills | n/a | n/a |
| Memory (decisions) | Reasons in comments next to infrastructure and auth code; `deployment.md` as a runbook | `apps/platform/Dockerfile`, `next.config.mjs`, `src/auth/index.ts`, `deployment.md` |
| The loop | n/a: no evidence of a rule added after a failure, beyond the lint ratchet comment in `biome.jsonc` | `biome.jsonc` |

### Judgment calls

Only with evidence of a choice.

| Situation | Agent default | What they do | What it costs them | The sentence that asks for it | Evidence |
|---|---|---|---|---|---|
| A stricter linter would fail on existing code | Rewrites or silences everything at once | Downgrades the failing rules to `warn` with a promotion plan | Lint can be green with real violations | "Baseline the legacy rules as warnings and write down when each goes back to error." | `biome.jsonc` |
| A secret may be unset in a deploy | Falls back to a default | Fails the boot (server) and fails closed (mail server) | A misconfigured deploy does not start | "Fail the boot when a secret is missing. Never fall back." | `apps/server/src/app.ts`, `apps/mail-server/proxy.ts` |
| A migration to another framework stalls | Leaves it in the tree | Deletes it five days later | n/a | "If an experiment is not landing, delete it." | `git log` at `53a0636a` |

### Overall read

The recent code is the best code. The September 2026 commits read as a deliberate hardening pass, and the quality of that pass is high. What the repo lacks is the process that makes a codebase survivable by someone else: no tests, no CI gate, no reviewable history, and documentation that has fallen behind the code. The risk is concentrated in what no test, gate or second reader catches.

### Adopt

| Take | Where it applies |
|---|---|
| `ActionResult` / `UserFacingError` / `runAction` | Any app with server-side form actions |
| Timing-safe shared-secret check with fingerprint logging | Any internal service-to-service call |
| Lint ratchet with a written promotion plan | Tightening lint on an existing repo |
| "Why" comments on every non-obvious infra line | Dockerfiles, framework config, auth config |
| SHA-tagged images, OIDC to the cloud, runtime-only secrets | Any containerised deploy |

None of these is folded into a `knowledge/` guide yet.

### Avoid

| Avoid | Countermeasure |
|---|---|
| Deploy on push with no gate | A deploy-from-stable rule and a branch-promotion step |
| Zero tests on high-stakes logic | Testing standards by project class (Class A) |
| Hardening hidden in unrelated commits | A self-review and a security gate before merge |
| README drift | A code-reality check |
| Second datastore, third deploy target | One standard web-app stack |
| Real personal data as fixtures | A repo baseline with secrets and fixture hygiene |

The countermeasures named here live in the older knowledge base and are not yet migrated to `knowledge/` or `decisions/`.

## Playbook

n/a

## People

Notes on the developers and team are private.
