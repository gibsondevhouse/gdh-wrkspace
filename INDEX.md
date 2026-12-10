# Index

Every document in this workspace, linked from here. A document that is not on this page is lost. `python tools/check.py` fails when one is missing.

Sections are ordered the way a newcomer should read them.

## About this workspace (`docs/`)

- [Principles](docs/principles.md) — The rules the layout follows, and why each one is there.
- [Layout](docs/layout.md) — Every folder: what goes in, what stays out.
- [Conventions](docs/conventions.md) — Frontmatter, names, dates, paths, line endings.
- [Getting started](docs/getting-started.md) — Clone, configure one machine, write your first document, install your skills.
- [Migration map](docs/migration-map.md) — Where every piece of the two older workspaces lands here.
- [Glossary](docs/glossary.md) — The terms used across this workspace, explained once.

## Decisions (`decisions/`)

- [Template](decisions/TEMPLATE.md)
- [0001 — One workspace for everything known, nothing project-specific](decisions/0001-one-workspace-nothing-project-specific.md)
- [0002 — Public shell, private overlay](decisions/0002-public-shell-private-overlay.md)
- [0003 — Topic by folder, type by frontmatter](decisions/0003-topic-by-folder-type-by-frontmatter.md)
- [0004 — Agent files live in a visible `agentkit/` and are installed by a script](decisions/0004-agentkit-is-the-source-of-agent-files.md)
- [0005 — Plain folder names, numbered only where order is the point](decisions/0005-plain-names-numbered-decisions.md)
- [0006 — Machine-neutral by construction](decisions/0006-machine-neutral-by-construction.md)
- [0007 — One check command, standard-library Python only](decisions/0007-one-check-command-stdlib-only.md)
- [0008 — Production deploys only from a stable branch, through a three-tier flow](decisions/0008-production-deploys-only-from-stable.md)
- [0009 — One repository per product](decisions/0009-one-repo-per-product.md)
- [0010 — New web apps start on one standard stack](decisions/0010-new-web-apps-start-on-one-standard-stack.md)
- [0011 — The shared design system stays with the app until it gets its own repo](decisions/0011-design-system-stays-with-the-app-until-extracted.md) *(proposed)*
- [0012 — Rubric scores and dossier disciplines are two axes, not one](decisions/0012-rubric-scores-and-dossier-disciplines-are-two-axes.md) *(proposed)*
- [0013 — The public workspace is MIT licensed, documents included](decisions/0013-mit-license-for-the-public-workspace.md) *(proposed)*
- [0014 — The public MCP server lives in `mcp/`, not in `tools/`](decisions/0014-the-public-mcp-lives-in-mcp.md)

## Knowledge (`knowledge/`)

### AI agents (`knowledge/ai-agents/`)

- [The system](knowledge/ai-agents/the-system.md) — The six parts (rulebook, checks, proof of done, skills, memory, the loop) that make a casual request to a coding agent produce careful work, and the judgment no system holds.
- [Rubric](knowledge/ai-agents/rubric/rubric.md) — The versioned 1-to-5 yardstick with eight dimensions for scoring repos, developers, teams and yourself; every score cites evidence or is `n/a`.
- [Rubric changelog](knowledge/ai-agents/rubric/CHANGELOG.md) — What changed in each rubric version and which versions' scores stay comparable.
- [Deterministic Miners and LLM Judges](knowledge/ai-agents/deterministic-miners-and-llm-judges.md) — Splitting code pattern extraction into deterministic miners (finding) and LLM judges (evaluating), with three judge architectures and git-verified citations.

### Architecture (`knowledge/architecture/`)

- [Repo structures for multi-domain apps](knowledge/architecture/repo-structures-multi-domain-apps.md) — Polyrepo, monorepo, hybrid and monolith compared for apps served across subdomains.
- [Git branching and Cloudflare Pages promotion](knowledge/architecture/git-branching-and-cloudflare-promotion.md) — The `main -> dev -> stable` model, its hosting mapping, and the promotion commands.

### Backend (`knowledge/backend/`)

- [YouTube embed-first viewer without an API key](knowledge/backend/youtube-embed-first-viewer-without-api-key.md) — A shelf service that plays through YouTube's embed and syndicates via oEmbed and RSS, with no key, no quota and no scraping.
- [pygooglenews: Google News headlines and search from Python](knowledge/backend/pygooglenews-google-news-headlines-and-search-from-python.md) — An unofficial Python wrapper for Google News's RSS feed: its four calls, search operators and time windows, and the limits and breakages to plan for.

### Data (`knowledge/data/`)

*(nothing yet)*

### Frontend (`knowledge/frontend/`)

- [Svelte 5 runes patterns](knowledge/frontend/svelte5-runes-patterns.md) — The house idioms for `$props`, `$derived` vs `$effect`, snippets and typed component contracts in runes mode.
- [Tailwind v4 + daisyUI 5 + baby-ui coexistence](knowledge/frontend/tailwind4-daisyui-babyui-coexistence.md) — Precedence rules for running two component systems on one CSS-first Tailwind config, and the unused-theme pattern.
- [Accessibility checklist](knowledge/frontend/a11y-checklist.md) — Non-negotiables for every page plus the per-PR verification walk.
- [SvelteKit + Cloudflare Pages pnpm scripts](knowledge/frontend/sveltekit-cloudflare-pnpm-scripts.md) — Runbook: what each `pnpm` script runs under the hood and which to run before commit, push or preview.
- [Motion tokens and scaffolding for a monochrome design system](knowledge/frontend/motion-tokens-and-scaffolding-for-a-monochrome-design-system.md) — Duration scale, no-overshoot springs, state patterns and the six-layer scaffolding depth for a one-port editorial system.

### Generative media (`knowledge/generative-media/`)

- [Shared local models layout (Ollama, LM Studio, Hermes)](knowledge/generative-media/local-models-shared-layout.md) — Store GGUF weights once on a models drive and share them across three runtimes with NTFS hardlinks and a junction.

### Infrastructure (`knowledge/infrastructure/`)

- [Subdomains, wildcards and Cloudflare SSL](knowledge/infrastructure/subdomains-and-cloudflare-ssl.md) — What subdomains are called, how many you get, and why free Universal SSL covers one level only.
- [Coming-soon page and subdomains](knowledge/infrastructure/coming-soon-page-and-subdomains.md) — Launch a placeholder on the root domain today and cut over to the real site in seconds without touching subdomains or email.
- [Using a Mac-formatted USB-C dev drive on Windows](knowledge/infrastructure/usbc-dev-drive-on-windows.md) — Why Windows cannot read an APFS drive, the four realistic options, and what breaks even when the filesystem is solved.
- [Two-machine workspace discipline](knowledge/infrastructure/two-machine-workspace-discipline.md) — The pull-write-push habits and exFAT/Windows fixes that keep two clones of one repo byte-identical.

### Process (`knowledge/process/`)

- [Definition of done](knowledge/process/definition-of-done.md) — The six conditions a ticket must meet before it is Done, so every review skill references one definition.
- [Solo review gate](knowledge/process/solo-review-gate.md) — What "In Review" means on a one-person team: six steps, two exits (promote or park), stale after 3 days.
- [Repo baseline](knowledge/process/repo-baseline.md) — The eight things every repo you own must have: conventions pair, declared test class, README, branch flow, media policy, secrets hygiene, formatter, project log.
- [Cadence](knowledge/process/cadence.md) — The weekly, monthly, per-incident and quarterly rhythm that keeps a solo practice honest, and what each moment produces.
- [Open-Source Licenses for Pattern Harvesting](knowledge/process/open-source-licenses-for-pattern-harvesting.md) — Educational guide to permissive, copyleft, and unlicensed GitHub repos for automated pattern extraction, attribution blocks, and export gates.

### Security (`knowledge/security/`)

- [Web security baseline](knowledge/security/web-security-baseline.md) — The five headers, two CSP levels, cookie flags and CORS rules every deployed property ships with, plus a pre-merge quick reference.
- [Auth and sessions pitfalls](knowledge/security/auth-and-sessions-pitfalls.md) — The edge cases an auth library leaves to you: redirect URIs, account linking, trust flags in creation hooks, OTP rate limits, session rotation, and a verification checklist.
- [Client-side crypto essentials](knowledge/security/client-side-crypto-essentials.md) — What browser-side encryption actually protects, the WebCrypto parameters that matter, and how to keep keys in the browser.
- [Cloudflare Workers endpoint security](knowledge/security/cloudflare-workers-endpoint-security.md) — Threat table and verification checklist for a public Worker endpoint: Turnstile, rate limits, header injection, origin checks, secret bindings.
- [Safe rendering and safe SQL](knowledge/security/safe-rendering-and-sql.md) — The discipline that makes `innerHTML` templating and string-assembled SQL tolerable, the review greps, and when to refactor instead.
- [Threat model one-pager template](knowledge/security/threat-model-template.md) — Seven headings to fill in one sitting: assets, actors, entry points, trust boundaries, top five risks, accepted risks, review triggers.
- [Trust boundaries and request identity](knowledge/security/trust-boundaries-and-request-identity.md) — Why a header is a claim, not a credential: a worked forged-header example and three questions to ask before trusting any request value for identity.

### Testing (`knowledge/testing/`)

- [Testing standards by project class](knowledge/testing/testing-standards-by-project-class.md) — Three project classes (static site, data-backed app, local-first tool) and exactly what tests each owes; every repo declares its class in its brief.

## Studies (`studies/`)

- [comfy-org/comfy-mcp](studies/comfy-org__comfy-mcp/note.md) — A thin MCP server that passes every tool call to `comfy-cli`; read at `42cf0d1` to onboard as a contributor, with playbook, contrib notes, one agent and two skills.
- [ltdrdata/comfyui-impact-pack](studies/ltdrdata__comfyui-impact-pack/note.md) — A 197-node ComfyUI pack that treats saved workflows as an unbreakable contract; read at `e136e62` for its widget-catalog lockfile and V1-to-V3 parity tests.
- [kanakkholwal/college-ecosystem](studies/kanakkholwal__college-ecosystem/note.md) — A live campus platform (Next.js monorepo) with careful auth and deploy hygiene and no tests or CI gate; read at `53a0636a` for patterns to adopt and failure modes to avoid.
- [kanakkholwal/baby-ui](studies/kanakkholwal__baby-ui/note.md) — A dual React and Svelte component registry with an embedded MCP server; read at `0c46a321` for its registry import rules and surface-depth checks.
- [kanakkholwal/orbit](studies/kanakkholwal__orbit/note.md) — A SvelteKit PDF and media app for web, Tauri and a browser extension; read at `3e2e61d2` for its one-codebase build and the disabled Tauri CSP.

## MCP server (`mcp/`)

- [teardown-lab](mcp/teardown-lab/README.md) — A local repo X-ray and Two-Sided Card library, exposed as 9 MCP tools over stdio; runs from `mcp/teardown-lab/` with `uv sync`.
- [MCP folder](mcp/README.md) — Why the server sits outside `tools/`, and the quick start.

## Agent kit (`agentkit/`)

Skills ([conventions](agentkit/skills/README.md)):

- [setup-brain](agentkit/skills/setup-brain/SKILL.md) — First run on a machine or drive: settings, the private overlay, a self-assessment, the first XP profile.
- [teardown](agentkit/skills/teardown/SKILL.md) — Study someone else's repo into `studies/` with a playbook; people go to the private overlay.
- [onboard-dev](agentkit/skills/onboard-dev/SKILL.md) — Teardown plus how the team takes contributions, and a skill for PRs that get merged.
- [grow-my-brain](agentkit/skills/grow-my-brain/SKILL.md) — Study your own projects: skills from what repeats, backlog checked, profile updated from commits.
- [gear-up](agentkit/skills/gear-up/SKILL.md) — Install the next missing part of the working system into one of your projects, one part per run.
- [my-dev-xp](agentkit/skills/my-dev-xp/SKILL.md) — Growth note, backlog, inventory and scores; and the guide or skill that closes a backlog item.
- [tell-me-about](agentkit/skills/tell-me-about/SKILL.md) — Write an educational guide into `knowledge/<topic>/`, indexed, with an optional .docx copy.
- [scope-recalibration](agentkit/skills/scope-recalibration/SKILL.md) — Compare a branch against its ticket; decide what to keep, split or revert.
- [security-gate](agentkit/skills/security-gate/SKILL.md) — Pre-merge security checklist, pass / fail / n/a per item.
- [self-review](agentkit/skills/self-review/SKILL.md) — The solo review gate, ending in an explicit promote-or-park decision with evidence.
- [branch-promotion](agentkit/skills/branch-promotion/SKILL.md) — The `main -> dev -> stable` flow and its rules.
- [code-reality](agentkit/skills/code-reality/SKILL.md) — Reconcile tracker, written state, GitHub and disk; fix the project's progress log.
- [tech-debt-audit](agentkit/skills/tech-debt-audit/SKILL.md) — Find and rank technical debt; write a phased plan into the project's private audits.
- [security-skill-gap](agentkit/skills/security-skill-gap/SKILL.md) — Turn security findings into preventative skills, guides and an audit closure.
- [plan-scribe](agentkit/skills/plan-scribe/SKILL.md) — Brainstorm, research options, and scribe phased implementation plans.
- [Third-party skills](agentkit/skills/SOURCES.md) — Skills someone else maintains, how to install them, and what is left out on purpose.

Other kinds:

- [Instructions](agentkit/instructions/README.md) — [Baseline](agentkit/instructions/baseline.md): the starting point for a project's `AGENTS.md`, the six parts as its first rules.
- [Agents](agentkit/agents/README.md)
- [Hooks](agentkit/hooks/README.md)
- [Workflows](agentkit/workflows/README.md)

## Templates and tools

- [Templates](templates/README.md)
- [Tools](tools/README.md)
- [Config](config/README.md)
