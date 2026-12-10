---
title: Teardown suite architecture and execution roadmap
kind: reference
status: superseded
created: 2026-12-10
updated: 2026-12-10
tags: [teardown, skills, agents, workflow, roadmap]
---

> [!NOTE]
> Superseded by [ADR 0003](../decisions/0003-mcp-harvester-two-sided-cards-and-versioned-archive.md), [ADR 0004](../decisions/0004-judge-trust-and-self-contained-plugin.md), and [mcp-harvester-build-plan.md](mcp-harvester-build-plan.md).

# Teardown suite architecture and execution roadmap

Blueprint for the full `teardown-lab` skill and subagent suite, organized by execution order and area of responsibility. Built on top of the Phase 0/1/3 core already installed in `clones/`, with a deterministic Phase 0.5 pre-teardown planner and conditional Phase 2 domain lenses so a mid-tier model (e.g., Hydrogen / Opus on medium effort) stays fast and token-efficient—even across hundreds of repos.

## Shorthand suite inventory

| Phase | Area | Skill / Agent | Status | One-line job |
|---|---|---|---|---|
| 0. Intake | Lifecycle | `clone-intake` | installed | Clone fork into `staging/`, track `upstream`, move across stages |
| 0.5 Plan | Pre-Scan & Scope | `teardown-plan` | installed | Zero-token static pre-scan + selectable phased plan before deep reading |
| 0. Setup | Runtime & Deps | `install-audit` | installed | Snapshot clean tree, run/observe install, diff mutations & log issues |
| 1. Core | Triage & Git/GH | `dissect-repo` | installed | Run `dissect.py`, `git_facts.py`, `gh_facts.py` + dispatch core subagents |
| 1. Core | Architecture | `repo-cartographer` (agent) | installed | Fresh-context map of entrypoints, modules, and primary data flow |
| 1. Core | History & Taste | `judgment-miner` (agent) | installed | Mine reverts, closed PRs, review comments, and "why" comments |
| 1. Core | System & Drift | `rule-vs-reality-auditor` (agent) | installed | Compare `AGENTS.md`/CI/hooks against actual enforcement |
| 1. Core | Agent System | `agent-system-dissect` | installed | Deep read of the 6-part system (rulebook, checks, proof, skills, memory, loop) |
| 2. Frontend | Web UI & State | `frontend-arch-dissect` | installed | Routing/rendering model (SSR/SPA/RSC), state, caching, boundaries |
| 2. Frontend | UI & Design | `design-system-dissect` | installed | Tokens, CSS precedence, component contracts, motion & a11y |
| 2. Frontend | Native Shells | `desktop-mobile-shell-dissect` | installed | Tauri/Electron/iOS bridges, IPC, permissions, FS/native packaging |
| 2. Backend | APIs & Services | `backend-api-dissect` | installed | Routes/RPC, middleware order, validation, error envelopes, jobs |
| 2. Backend | Persistence | `data-storage-dissect` | installed | Schemas, migrations, transactions, query safety, local-first sync |
| 2. AI / MCP | MCP Servers | `mcp-server-dissect` | installed | Transports, tool/resource schemas, thin-wrapper boundaries, approval gates |
| 2. AI / MCP | LLM / Agents | `ai-runtime-dissect` | installed | Prompting, tool loops, streaming parsers, context budgets, evals |
| 2. AI / MCP | Plugin Systems | `plugin-node-dissect` | installed | Node/extension registries, schema parity (V1-V3), workflow compat |
| 2. Security | App Security | `security-auth-dissect` | installed | AuthN/Z, sessions, OAuth linking, trust boundaries, XSS/SQLi, CSP/CORS |
| 2. Security | Supply Chain | `supply-chain-safety-dissect` | installed | Lockfiles, `postinstall` scripts, CI OIDC vs keys, Docker/sandbox hygiene |
| 2. Infra/QA | Ops & Deploy | `infra-deploy-dissect` | installed | Docker, edge/Workers bindings, CI/CD promotion, rollback, telemetry |
| 2. Infra/QA | Verification | `testing-qa-dissect` | installed | Test pyramid, fixtures/fakes, contract tests, intentional omissions |
| 3. Output | Extraction | `extract-skill-agent` | installed | Turn findings into `SKILL.md` skills & least-privilege agents |
| 3. Output | Quality Gate | `extraction-reviewer` (agent) | installed | Audit extracted skills/agents for spec, citations, and zero rule-leak |
| 3. Output | Multi-Repo | `lineage-compare` | installed | Diff 2+ related repos (shared tokens/patterns/drift across forks) |
| 3. Output | Contributing | `contrib-onboard-dissect` | installed | PR/branch conventions, reviewer habits, `prepare-pr` skill in `contributing/` |
| 3. Output | Publishing | `graduate-upstream` | installed | Strip private details and promote vetted units to `gdh-wrkspace` |

## Comprehensive breakdown by phase and responsibility

### Phase 0 — Intake and environment audit

1. **`clone-intake` (installed):** Clones forks into `clones/staging/` with `core.hooksPath=/dev/null` and `--no-recurse-submodules`, records `origin` and `upstream` remotes, pins `HEAD`, and promotes clones to `active-teardown/` or `contributing/`.
2. **`teardown-plan` (installed — Phase 0.5 pre-scan):** Runs a deterministic stdlib Python pre-scanner (`0` LLM tokens) on the clean clone in `staging/` before any install or deep reading, caching artifacts in `_sandbox/scans/<owner>__<repo>/`:
   - `token_map.json`: per-folder/package file count and token estimate (`bytes / 4`), plus an auto-generated Skip List (lockfiles, generated types, snapshots, minified bundles, assets).
   - `skeleton.txt`: AST/regex signature-only outline (exports, classes, functions, routes, schemas, `@mcp.tool` definitions—no bodies, ~10x–20x smaller than raw code).
   - `hubs.json`: top 15–20 most-imported load-bearing files and entrypoints.
   - `triggers.json`: detected stack signals activating only matching Phase 2 skills (and flagging 0-test or missing-rulebook early exits).
   - `git_gh_trimmed.json`: bot commits (`dependabot`, `imgbot`, `renovate`) filtered out; closed-unmerged PRs, reverts, and multi-comment review threads ranked by signal density.
   - **Output:** `repos/<owner>__<repo>/plan.md` — a selectable phased menu (`Phase A` Install Audit, `Phase B` Core System, `Phase C1..Cn` Domain Modules with token/turn cost, `Phase D` Target Extractions) so you pick exactly what to tear down before spending tokens.
3. **`install-audit` (installed):** Saves pre-install snapshot in `_sandbox/baselines/`, runs or observes install commands, diffs tracked/lockfile mutations and untracked disk footprint, and records install errors/workarounds in `repos/<owner>__<repo>/install.md`. Pre-scan flags high-risk `postinstall`/native-addon setups before execution.

### Phase 1 — Core triage and engineering system

3. **`dissect-repo` (installed) + core subagents (`repo-cartographer`, `judgment-miner`, `rule-vs-reality-auditor`):** Runs `dissect.py`, `git_facts.py`, and `gh_facts.py`, fans out the 3 read-only subagents in parallel, and **selects only the matching Phase 2 domain skills** from detected manifests and dependencies.
4. **`agent-system-dissect` (installed):** Deep audit of repos with substantial automation (`AGENTS.md`, `.cursor/`, custom skills, hooks, CI gates, ADRs, postmortems), tracing *the loop* from historical regressions to rules/checks.

### Phase 2 — Conditional domain teardown lenses

#### A. Frontend and client shells

5. **`frontend-arch-dissect` (installed):** Triggers on Next.js, SvelteKit, React, Vue, Astro, or Vite. Maps routing/rendering split (SSR/CSR/RSC/static), actions, client state vs server cache, error boundaries, hydration risks, and bundle config.
6. **`design-system-dissect` (installed):** Triggers on Tailwind configs, CSS tokens, UI libraries, or component kits. Inspects token hierarchy, CSS cascade/coexistence rules, primitive vs composite APIs, variant contracts, motion (`prefers-reduced-motion`), contrast, and a11y.
7. **`desktop-mobile-shell-dissect` (installed):** Triggers on Tauri, Electron, SwiftUI/Xcode, or Capacitor. Inspects IPC channels, `contextIsolation`/capability allowlists, local FS/SQLite/keychain access, sidecar binaries, and signing/auto-update configs.

#### B. Backend and data

8. **`backend-api-dissect` (installed):** Triggers on Express, FastAPI, Hono, Go Fiber/`net/http`, Workers, or RPC servers. Inspects server bootstrap, middleware ordering (auth before rate-limiting/logging), Zod/Pydantic validation, typed error/result envelopes, idempotency, and background jobs/webhooks.
9. **`data-storage-dissect` (installed):** Triggers on Drizzle, Prisma, SQLAlchemy/Alembic, SQLite FTS5, Mongoose, Dexie/IndexedDB, or Redis. Inspects schemas, migrations, transaction boundaries, query parameterization, indexing, and local-first sync.

#### C. AI, agents, and MCPs

10. **`mcp-server-dissect` (installed):** Triggers on `@modelcontextprotocol/*`, `mcp`, or `fastmcp`. Inspects transports (`stdio`/SSE/Streamable HTTP), tool/resource/prompt schemas, thin-wrapper vs domain-logic boundaries, `ToolAnnotations`, elicitation/approval gates, and test fakes.
11. **`ai-runtime-dissect` (installed):** Triggers on OpenAI/Anthropic/Google/Ollama/OpenRouter SDKs, Vercel AI SDK, or agent frameworks. Inspects prompt assembly, injection boundaries, structured output schemas, tool-calling loops/step caps, streaming cancellation/recovery, model fallbacks, and eval harnesses.
12. **`plugin-node-dissect` (installed):** Triggers on ComfyUI node packs (`NODE_CLASS_MAPPINGS` / V3 `comfy_api`), IDE extensions, or CLI plugin systems. Inspects registry contracts, V1-to-V3 schema parity, workflow backward-compatibility lockfiles, and cold-read ergonomics.

#### D. Security and supply chain

13. **`security-auth-dissect` (installed):** Triggers on any repo with auth, sessions, HTTP endpoints, or crypto. Inspects AuthN/Z, session/JWT/cookie flags, OAuth account linking, post-login redirect validation, header trust (`X-Forwarded-*`, `X-Client-Id`), timing-safe secret checks, raw SQL/`innerHTML` sinks, and CSP/CORS.
14. **`supply-chain-safety-dissect` (installed):** Pairs with `install-audit` and deepens on CI/Docker repos. Inspects lockfile pinning, `postinstall`/`prepare` lifecycle scripts, GitHub Actions token scopes (OIDC vs static keys), Docker `ARG` vs runtime `ENV` secret leaks, non-root users, and sandboxing.

#### E. Infrastructure and testing

15. **`infra-deploy-dissect` (installed):** Triggers on `Dockerfile`, `wrangler.*`, `.github/workflows/`, or cloud deploy configs. Inspects multi-stage builds, build context mismatches, env/binding isolation, deploy-by-SHA, rollback paths, and telemetry.
16. **`testing-qa-dissect` (installed):** Runs on every codebase (including 0-test repos to document risk). Inspects unit/integration/E2E balance, fixture architecture, contract/parity tests, `continue-on-error` CI traps, and intentional test omissions.

### Phase 3 — Synthesis, extraction, and graduation

17. **`extract-skill-agent` (installed) + `extraction-reviewer` (installed):** Triages findings into Rule vs Check vs Skill vs Subagent, writes units under `repos/<owner>__<repo>/skills/` and `repos/<owner>__<repo>/agents/`, and gates them with `extraction-reviewer` + `validate.py`.
18. **`lineage-compare` (installed):** Compares 2+ related repos in `clones/` (such as shared token ramps or copied helpers) to separate canonical upstream from downstream copies.
19. **`contrib-onboard-dissect` (installed):** For repos in `contributing/`, extracts PR sizing, branch/commit style, reviewer patterns, and CI gates into a `prepare-pr` skill.
20. **`graduate-upstream` (installed):** Strips private notes/paths and promotes vetted studies, knowledge guides, skills, and agents to `gdh-wrkspace`.

## Conditional workflow

1. **Intake (`staging/`):** `clone-intake` clones fork + adds `upstream`.
2. **Pre-scan & plan (`teardown-plan`):** Python pre-scan generates `token_map.json`, `skeleton.txt`, `hubs.json`, `triggers.json`, and `git_gh_trimmed.json`; 1 light planning pass writes `repos/<owner>__<repo>/plan.md` with selectable phases. You approve/filter phases (`e.g. run A, B, C1, D`).
3. **Optional install (`active-teardown/`):** `install-audit snapshot` -> run install -> `install-audit diff` -> `repos/<owner>__<repo>/install.md`.
4. **Core triage (`dissect-repo`):** `dissect.py` + `git_facts.py` + `gh_facts.py` + 3 core subagents in parallel reading cached scan slices; confirms only the 2-4 matching Phase 2 skills.
5. **Targeted domain passes:**
   - Example MCP server: `mcp-server-dissect` + `security-auth-dissect` + `testing-qa-dissect`
   - Example full-stack web app: `frontend-arch-dissect` + `backend-api-dissect` + `data-storage-dissect` + `security-auth-dissect` + `infra-deploy-dissect`
   - Example UI kit: `design-system-dissect` + `testing-qa-dissect` + `supply-chain-safety-dissect`
6. **Extract and gate:** `extract-skill-agent` -> `extraction-reviewer` + `validate.py` -> `repos/<owner>__<repo>/{skills/,agents/}` (or `graduate-upstream` when ready for `gdh-wrkspace`).

## Mid-tier model turn budget (Hydrogen / Opus, medium effort)

Assuming Phase 0.5 pre-scan eliminates blind browsing and Phase 2 domain passes run in parallel subagents over cached slices:

| Phase | User turns | Internal steps (main + subagents) | Notes on medium effort |
|---|---:|---|---|
| 0. Intake | 1 | 2-3 steps | Mechanical `lab_clone.py` |
| 0.5 Pre-Scan & Plan | 1 | 2-4 steps | Python scan = 0 LLM tokens; model reads ~2k-5k token summary to emit selectable plan |
| 0.75 Install Audit *(if selected)* | 1 | 3-5 steps | Mechanical `install_audit.py`; +2-4 turns only if broken setup requires debugging |
| 1. Core Dissection & Routing | 1 | 4-8 main + 3 parallel subagents (6-10 steps each) | Subagents read `hubs.json` + `skeleton.txt` instead of full tree |
| 2. Domain Teardown (selected slices) | 1-2 | 2-4 parallel lenses (6-12 steps each) | Narrow 100-150 line checklists + Skip List keep each context under ~30k tokens |
| 3. Synthesis + Extraction + Gate | 1-2 | 6-10 steps | Writes `repos/<owner>__<repo>/teardown.md` + `playbook/`, 1-3 skills/agents, runs `extraction-reviewer` + `validate.py` |

**Totals by repository size:**

- **Small / focused repo** (MCP server, CLI tool, single library, ~20-80 files): **4-6 user turns** (~18-30 total steps across main + subagents).
- **Medium full-stack app** (Frontend + API + DB + Auth + CI): **6-9 user turns** (~30-45 total steps).
- **Large monorepo / dirty install** (500+ files, broken build, deep PR history): **8-12 user turns** (~45-70 total steps; selective plan cuts monorepo waste by 50-80%).

## Architecture decisions (locked 2026-12-10)

Recorded in [ADR 0001](../decisions/0001-sharded-teardown-repos-and-curated-agentkit.md):

- **Sharded per-repo storage (`repos/<owner>__<repo>/`):** Plans, install logs, teardown dossiers, playbooks, and repo-bound skills/agents shard per repo with a generated `repos/INDEX.md` and `catalog.json` instead of bloating `projects/INDEX.md`.
- **Curated `gdh-wrkspace/agentkit/`:** Only universal skills and agents graduate into `agentkit/`; repo-specific extractions stay scoped inside `studies/<owner>__<repo>/` (or `teardown-lab/repos/<owner>__<repo>/`).
- **In-workspace clones and installs:** All stage folders (`staging/`, `active-teardown/`, `contributing/`) and install-audit builds run directly in `clones/` on the 1 TB portable drive, with optional `lab_clone.py prune` after `install-audit` to clear build artifacts.

## Scale gaps and missing need-to-haves (hundreds of repos)

At 5 repos, flat Markdown lists and ad-hoc runs work. At 100–500 repos, eight structural gaps were identified (with current enforcement status):

1. **Flat `INDEX.md` bottleneck *(enforced in `check.py --private`)*:** Requiring every plan, install log, and teardown note to appear in one `projects/INDEX.md` breaks down past ~50–100 repos. Sharded `repos/<owner>__<repo>/{plan.md,install.md,teardown.md,playbook/,skills/,agents/}` folders, generated `repos/INDEX.md`, and `catalog.json` consistency are now enforced by `check.py --private`.
2. **Queryable repo & pattern catalog *(partially addressed in `check.py --private`)*:** Prose notes cannot answer *"which of my 250 studied repos use Drizzle + Better Auth?"* without re-reading notes. `repos/catalog.json` is now built from frontmatter + `triggers.json` and validated by `check.py --private` (an optional SQLite FTS5 layer remains future work).
3. **Skill/agent extraction sprawl & collision *(partially addressed)*:** Extracting 2–4 units across 200 repos yields 400–800 skills/agents. Repo-bound units are now isolated in `repos/<owner>__<repo>/{skills/,agents/}` vs curated `gdh-wrkspace/agentkit/`; `pattern-merge` dedup and `evals/` regression testing remain open.
4. **Disk, exFAT I/O, and clone bloat *(enforced in `check.py --private`)*:** `node_modules` / `.venv` / `.next` across 100 repos can stall exFAT drives. Stage-folder placement (`staging/`, `active-teardown/`, `contributing/`), `lab_clone.py prune`, and `.pruned.json` receipts are now enforced by `check.py --private`.
5. **Untrusted install execution risk *(partially enforced via `guard_install.py` + `check.py --private`)*:** `.claude/hooks/guard_install.py` (`PreToolUse` hook) blocks installs outside `active-teardown/` or `contributing/` and requires a `_sandbox/baselines/` snapshot first, while `check.py --private` flags unbaselined installs. Full container/Docker sandboxing before host execution remains open.
6. **Agent validation & scaffolding *(partially addressed)*:** `validate_agent.py` validates `agents/*.md` frontmatter and least-privilege `tools:` allowlists, and `check.py --private` checks `teardown-lab` artifacts. `new.py` / `sync.py import` agent scaffolding remains open.
7. **No batch queue or resumable state *(open)*:** Processing 50+ repos in `staging/` needs a manifest/queue state machine (`staged -> scanned -> planned -> audited -> dissected -> extracted -> pruned`) with resumable checkpoints.
8. **No cross-repo meta-synthesis *(open)*:** No periodic aggregator rolls recurring judgment calls and anti-patterns from *N* teardowns into `knowledge/<topic>/` or matures `rubric.md` from `0.2.0 (draft)` to `1.0.0`.
