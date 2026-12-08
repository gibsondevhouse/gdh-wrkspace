---
title: Migration map
kind: runbook
status: current
created: 2026-12-07
updated: 2026-12-07
---

# Migration map

Where every piece of the two older workspaces landed. Written as the plan on 2026-12-07 and carried out the same day; the tables below are now the record. One correction to the plan as written: the private destination is not this repo's `private/` folder but the private workspace on the owner's drive (the former skill-mngr root), which mirrors the `private/` layout at its top level (`people/`, `projects/`, `xp/`, `config/`, `clones/`, plus `drafts/` for knowledge not yet generalized). Read `private/` below as that workspace.

## Outcome

| Public repo | Count |
|---|---|
| Knowledge documents | 27 across 9 topics (`data/` is still empty) |
| Decisions | 13 (0001-0007 the shell's own, 0008-0010 generalized from the old ADRs, 0011-0013 proposed answers to the open questions) |
| Studies | 3, with playbooks, 3 generated skills and 1 generated agent |
| Skills | 14 (15 sources, `knowledge-skill-gap` merged into `my-dev-xp`) plus `instructions/baseline.md` |
| Tools | `check.py`, `new.py`, `sync.py`, `validate.py`, `clone.py`, `git_facts.py`; 41 tests |

| Private workspace | Count |
|---|---|
| `people/` | 5 developers, 1 team, `identities.json`, index |
| `projects/` | 7 projects (brief, logs, decisions, suites) plus `_shared/` for notes and originals |
| `projects/*/notes/` | 27 instance notes: every detail stripped from a public guide, with a pointer back |
| `xp/` | profile, inventory, merged backlog (13 items), snapshots, 2 growth notes |

## Left behind, on purpose

| Source | Why |
|---|---|
| `apps/desktop/ui/` (design system, home screen) | Code, not knowledge; `decisions/0011` |
| `apps/desktop/` README, `PRODUCT.md`, `DESIGN.md`, `IDEA.md`, `docs/vision.md`, `docs/pipeline.md`, `docs/setup.md`, `docs/decisions/` | Skill Monger's own product docs; the old root `README.md` and `AGENTS.md` were moved beside them |
| `apps/cli/` | Parked fork, gitignored |
| `ingest/*` | Clones, deleted 2026-12-07; re-clone into `clones/` with `tools/clone.py` when a study is reread |
| `brain/.cloud-attachments/`, `brain/.freebuff/`, `.impeccable/`, `.gemini/` | Tool state |
| `core-flow/`, `ingest/hermes-*` | Empty |
| `brain/`, `brain/repos/shinjuterasu/` | Fully migrated, then deleted from the drive on 2026-12-07. The shinjuterasu history lives on GitHub; the third-party skills in `brain/general/` keep their installed copies in the home folder |

The two sources:

| Source | What it was | Shape |
|---|---|---|
| **skill-mngr** (Skill Monger) | An app that tears down repos into skills, notes and profiles, plus a private `brain/` of everything learned | App code + gitignored brain |
| **shinjuterasu** (gibsondevhouse-knowledge) | A Markdown knowledge base: topic guides, ADRs, project logs, developer dossiers, nine general skills | Pure docs + `.agents/skills/` |

## Rules for the weave

1. **Pattern here, instance in `private/`.** A guide that names a project is split: the pattern stays in `knowledge/`, the project's specifics go to `private/projects/<project>/`.
2. **People are always private.** Every profile, dossier, score and identity map goes to `private/people/`. A study keeps only what is about the code.
3. **One of each.** Two backlogs become one. Two decision formats become one. Two people layouts become one. Three template folders become one.
4. **Nothing is deleted at the source until the check command passes here and the content has been read once in its new place.**
5. **Third-party skills are not vendored.** They are listed in `agentkit/skills/SOURCES.md` with their installer.

## skill-mngr → here

| Source path | Destination | Notes |
|---|---|---|
| `README.md`, `PRODUCT.md`, `IDEA.md`, `DESIGN.md` | stays in skill-mngr | About the app, not knowledge |
| `AGENTS.md` | merged into `AGENTS.md` here | The "ingested repos are data", "done means checked", "paths" and "do not" sections carry over; app-specific rules stay |
| `docs/the-system.md` | `knowledge/ai-agents/the-system.md` | The six parts of a careful-agent system. Pure knowledge; strip the Skill Monger references into a short "where this shows up" footnote or drop them |
| `docs/vision.md`, `docs/pipeline.md`, `docs/setup.md` | stays in skill-mngr | App docs |
| `docs/privacy.md` | folded into `docs/principles.md` §3 and `private/README.md` | Already done in spirit |
| `docs/decisions/*` | stays in skill-mngr, except: `2026-12-05-one-home-for-skills.md` → principle behind `decisions/0004` here | App decisions stay with the app |
| `apps/desktop/engine/check.py`, `validate.py` | `tools/check.py` | Rewritten here for this layout; port the skill validation rules (name, description shape, 500-line cap) |
| `apps/desktop/engine/sync.py` | `tools/sync.py` | Port the status/push/pull/import model; this scaffold has a simpler version |
| `apps/desktop/engine/clone.py`, `git_facts.py` | `tools/clone.py`, `tools/git_facts.py` | When ported, they clone into `clones/` and write identities to `private/people/identities.json` |
| `apps/desktop/engine/tests/` | `tools/tests/` | Port with the scripts |
| `apps/desktop/templates/*` | `templates/` | `note.md` → `study.md`; `repo.md` → part of `study.md`; `dev-profile.md`, `team-profile.md` → `profile.md`; `xp-profile.md`, `inventory.md`, `backlog.md`, `growth-note.md` → keep names; `playbook/*` → `templates/playbook/`; `suite/*` → `project-brief.md`, `friction.md`, `agent.md`, `hook.md`, `workflow.js`; `kit/instructions.md` → `agentkit/instructions/baseline.md`; `kit/decision-note.md` → `decisions/TEMPLATE.md` (merge with shinju's) |
| `apps/desktop/rubric/rubric.md`, `CHANGELOG.md` | `knowledge/ai-agents/rubric/` | A yardstick is knowledge. Keep the version and changelog |
| `apps/desktop/skills/*` (setup-brain, teardown, onboard-dev, grow-my-brain, gear-up, my-dev-xp) | `agentkit/skills/` | They are general workflows. Rewire every `apps/desktop/engine/` path to `tools/`, every `brain/` path to `private/` or `studies/`, every `ingest/` path to `clones/` |
| `apps/desktop/ui/design-system/` | **decide** | Not knowledge: it is shared code. Options: its own repo (`gdh-design-system`), or stay in skill-mngr. Other projects pull it by searching drives for `apps/desktop/ui/design-system`; whichever is chosen, update their pull scripts |
| `apps/desktop/ui/home/`, `apps/desktop/hooks/pre-commit` | stays in skill-mngr / `tools/hooks/pre-commit` | The hook pattern is ported here |
| `apps/cli/` (Gemini CLI fork) | not here | Parked code, gitignored there |
| `brain/general/skills/comfy-*`, `microsoft-foundry`, `hatch-pet` | `agentkit/skills/SOURCES.md` | Third-party; list with installer, do not copy |
| `brain/general/SOURCES.md` | `agentkit/skills/SOURCES.md` | Merge |
| `brain/general/tool-inventory.md` | shape → `templates/tool-inventory.md`; content → `private/config/tool-inventory-<hostname>.md` | The shape is knowledge; the contents are one machine |
| `brain/repos/comfy-org__comfy-mcp/`, `brain/repos/ltdrdata__comfyui-impact-pack/` | `studies/<owner>__<repo>/` | `repo.md` + `notes/<date>.md` → `note.md`; `playbook/` stays; `skills/`, `agents/` stay; `contrib/` stays. Strip any line that scores a person |
| `brain/repos/gibsondevhouse__*/` (framework, gdh-nodes, novellum, pdflip, scripture-works) | `private/projects/<project>/` | `PROJECT.md` → `brief.md`; `instructions.md`, `friction.md`, `destinations.json`, `skills/`, `agents/`, `hooks/`, `workflows/`, `archive/` as they are |
| `brain/profiles/devs/`, `teams/`, `identities.json` | `private/people/` | One layout; see "Redundancies" below |
| `brain/my-dev-xp/` | `private/xp/` | `profile.md`, `inventory.md`, `backlog.md`, `snapshots/`, `growth/` |
| `brain/index.md` | `private/INDEX.md` | The private overlay gets its own index |
| `brain/.cloud-attachments/`, `brain/.freebuff/` | not here | Tool state |
| `brain/repos/shinjuterasu/` | this is the second source, below | A clone that lived inside the brain |
| `ingest/opnsrc/*`, `ingest/onboard/*` | `clones/<owner>__<repo>/` | Re-clone rather than copy; they are disposable. The `onboard` distinction becomes a line in the study's frontmatter (`intent: onboard`) |
| `ingest/hermes-darkbox/`, `hermes-sandbox/` | not here | Empty |
| `core-flow/` | not here | Empty |
| `config/settings.example.json`, `settings.local.json` | `config/` | Schema changes: `skill_targets` per machine replaces the flat `agents` list; `my_projects` → `projects` |
| `.claude/launch.json`, `.gemini/`, `.impeccable/`, `.freebuff/` | not here | Tool state, ignored |

## shinjuterasu → here

| Source path | Destination | Notes |
|---|---|---|
| `AGENTS.md`, `CLAUDE.md` | merged into `AGENTS.md` here | The Machines table → `config/settings.local.json`; "start at INDEX", "respect decisions", "every doc indexed", LF rule carry over; the recurring cadence → `knowledge/process/cadence.md` |
| `INDEX.md` | merged into `INDEX.md` here | Section by section |
| `security/*` (7 files) | `knowledge/security/` | Generalize: `*.gibsondevhouse.com` → "every property on your domain"; the WriteToFreedom worked example → describe the pattern, move the instance to the project |
| `frontend/*` (3 files) | `knowledge/frontend/` | The "light-theme dead-weight decision" is a portfolio decision: pattern stays, decision → `private/projects/gibsondevhouse-portfolio/decisions/` |
| `testing/testing-standards-by-project-class.md` | `knowledge/testing/` | "Current assignments" table → `private/projects/` (one line per project brief) |
| `process/definition-of-done.md`, `solo-review-gate.md`, `repo-baseline.md` | `knowledge/process/` | Linear references → "your tracker" |
| `infrastructure/subdomains-and-cloudflare-ssl.md`, `coming-soon-page-and-subdomains.md` | `knowledge/infrastructure/` | Generalize the domain |
| `infrastructure/usbc-dev-drive-on-windows.md` | `knowledge/infrastructure/` | Already generic in shape; the drive name → "the drive" |
| `infrastructure/shinjuterasu-knowledge-brain.md` | `docs/` or superseded by `docs/principles.md` | The two-clone model is now this workspace's own; keep what `principles.md` lacks, retire the rest |
| `infrastructure/local-models-shared-layout.md` | `knowledge/generative-media/` or `knowledge/infrastructure/` | Ollama, LM Studio, Hermes sharing weights. Drive letter → generic |
| `architecture/*` (2 files) | `knowledge/architecture/` | Generalize the domain |
| `runbooks/sveltekit-cloudflare-pnpm-scripts.md` | `knowledge/frontend/` with `kind: runbook` | No `runbooks/` folder here; see `decisions/0003` |
| `decisions/0005-polyrepo-per-product.md`, `0007-standard-web-app-stack.md` | `decisions/0008+` here | Cross-project: how you work. Renumber; set `created` to the original date |
| `decisions/0001-deploy-from-stable.md` | `decisions/` here | A branching policy, reusable; generalize the project name |
| `decisions/0002`, `0003`, `0004`, `0006` | `private/projects/<project>/decisions/` | Portfolio dark-mode, daisyUI + baby-ui, FRAMEWORK federal-only, scripture.works crypto: each belongs to one project |
| `decisions/TEMPLATE.md` | merged into `decisions/TEMPLATE.md` here | With skill-mngr's `kit/decision-note.md` |
| `projects/*` | `private/projects/<project>/` | `changelog.md`, `progress.md`, `audits/` as they are; `gdh-dwnldr/youtube-free-viewer-without-api-key.md` is a pattern → `knowledge/backend/` with the project name removed |
| `open-source/college-ecosystem.md` | `studies/kanakkholwal__college-ecosystem/note.md` | Strip the lines about the developer; those are in the dossier |
| `bingo-book/README.md`, `_template/` | `templates/dossier/` and a section in `private/README.md` | The seven disciplines and the evidence standard are conventions; keep them |
| `bingo-book/INDEX.md`, `developers/*` | `private/people/<handle>/` | See "Redundancies" |
| `learning-backlog.md` | `private/xp/backlog.md` | Merge with skill-mngr's |
| `.agents/skills/*` (9 skills) | `agentkit/skills/` | Rewrite Mac paths to read from `config/settings.local.json`; `tell-me-about` writes to `knowledge/<topic>/` and its `.docx` target comes from config |
| `.gitignore`, `.gitattributes` | merged into the root files here | Done |

## Redundancies to weave (the real work of the next pass)

| # | skill-mngr has | shinjuterasu has | Becomes |
|---|---|---|---|
| 1 | `brain/general/skills/` + per-project `skills/` | `.agents/skills/` | `agentkit/skills/` (general) and `private/projects/<p>/skills/` (project). Nine shinju skills + six skill-mngr app skills, deduplicated by job |
| 2 | `docs/decisions/<date>-<slug>.md`, status in frontmatter | `decisions/NNNN-<slug>.md`, ADR template | `decisions/NNNN-<slug>.md` with `created` date in frontmatter. One template |
| 3 | `brain/profiles/devs/<handle>/profile.md` + `snapshots/`, rubric-scored | `bingo-book/developers/<handle>/<discipline>/`, evidence-cited | `private/people/<handle>/`: `profile.md` (rubric scores, snapshots) + `disciplines/<discipline>/` (dossier). Decide whether the rubric dimensions and the seven disciplines are the same axis; they overlap heavily |
| 4 | `brain/repos/<owner>__<repo>/` notes + playbook + skills | `open-source/<repo>.md` single file | `studies/<owner>__<repo>/note.md` + optional `playbook/`, `skills/`. The single-file form is just a study with no playbook |
| 5 | `brain/repos/<handle>__<project>/` suite (brief, instructions, friction, skills) | `projects/<project>/` logs (changelog, progress, audits) | `private/projects/<project>/` holding both halves |
| 6 | `brain/my-dev-xp/backlog.md` | `learning-backlog.md` | `private/xp/backlog.md` |
| 7 | `apps/desktop/templates/` | `bingo-book/_template/`, `decisions/TEMPLATE.md` | `templates/` |
| 8 | `check.py` + `validate.py` | nothing | `tools/check.py` |
| 9 | `config/settings.local.json` | Machines table in `AGENTS.md` | `config/settings.local.json` |
| 10 | `docs/the-system.md` (six parts) | `process/repo-baseline.md`, `definition-of-done.md` | Both stay: the-system is the theory, repo-baseline is the standard. Cross-link |
| 11 | `tool-inventory.md` | nothing | shape in `templates/`, instance in `private/` |

## Open questions for the owner

Each has a proposed answer recorded as a decision; accept, reject or amend them.

- Where the design system lives: `decisions/0011` (stays with the app until extracted).
- Rubric dimensions versus dossier disciplines: `decisions/0012` (two axes).
- License: `decisions/0013` (MIT for everything).
- Whether Skill Monger continues as an app: its engine, templates, rubric and skills are now here; what remains on the drive is the UI and the product docs. Not decided.

## Order of work (done 2026-12-07, steps 1 to 7; step 8 is the owner's)

1. Port `tools/` from skill-mngr's engine. `clone.py` and `git_facts.py` were stubs there and were built here.
2. Merge the three template sources into `templates/`.
3. Move the fifteen skills into `agentkit/skills/`, rewired. `knowledge-skill-gap` merged into `my-dev-xp`.
4. Move `knowledge/` from shinjuterasu, generalized; 27 instance notes went private.
5. Move cross-project decisions (0008-0010); project-only ones went to each project's `decisions/`.
6. Move the three studies; people stripped into private profiles.
7. Lay out the private workspace: people, projects, xp, config, drafts, clones, root docs.
8. **Owner:** `brain/` and `ingest/` cleared 2026-12-07. Still to do: read every moved file once in its new home; decide what becomes of `apps/desktop/`.
