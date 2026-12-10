---
title: Layout
kind: reference
status: current
created: 2026-12-07
updated: 2026-12-07
---

# Layout

Every folder, what goes in it, what stays out. When you are not sure where something goes, find the row that fits. If none does, that is a decision, not a guess: write one in `decisions/`.

```
gdh-wrkspace/
├── README.md            the pitch and the map
├── AGENTS.md            rules for agents (CLAUDE.md imports it)
├── INDEX.md             every document, linked
├── LICENSE
├── docs/                about this workspace itself
├── knowledge/           what you know, by topic
│   ├── ai-agents/
│   ├── architecture/
│   ├── backend/
│   ├── data/
│   ├── frontend/
│   ├── generative-media/
│   ├── infrastructure/
│   ├── process/
│   ├── security/
│   └── testing/
├── decisions/           how you work, as numbered records
├── agentkit/            what agents load; the single source
│   ├── instructions/    templates for a project's AGENTS.md
│   ├── skills/
│   ├── agents/
│   ├── hooks/
│   └── workflows/
├── studies/             what you learned from other people's repos
├── mcp/                 the public MCP server (own Python environment)
├── templates/           one starting point per kind of file
├── tools/               check, new, sync; stdlib Python
├── config/              settings.example.json ships; *.local.json does not
├── clones/              (ignored) repos cloned for study
└── private/             (ignored) people, projects, xp, scratch
    ├── people/
    ├── projects/
    ├── xp/
    └── scratch/
```

## Shipped folders

### `docs/`

What this workspace is and how to use it. Principles, layout, conventions, getting started, migration map, glossary. **Not** engineering knowledge; that goes in `knowledge/`.

### `knowledge/<topic>/`

Guides, standards, checklists, runbooks and references, by topic. The file's `kind:` in its frontmatter says which it is. One file per subject; a long subject gets a folder with a `README.md`.

Topics are deliberately broad. Add a topic only when a document fits none of the ten and never will; that needs a decision record.

| Topic | Holds |
|---|---|
| `ai-agents/` | Working with coding agents: rulebooks, checks, proof of done, skills, memory, the loop. Rubrics for judging repos and your own work. Tool inventories (the shape; the per-machine instance is private). |
| `architecture/` | How systems are shaped: repo structures, service boundaries, branching and promotion, data modeling. |
| `backend/` | Servers, APIs, workers, auth implementation, background jobs. |
| `data/` | Databases, search, vectors, migrations, caching. |
| `frontend/` | UI frameworks, styling systems, accessibility, design systems. |
| `generative-media/` | Image, video and audio generation: ComfyUI, Blender, local models, GPU workflows. |
| `infrastructure/` | Hosting, DNS, SSL, CI, drives and machines, local model runtimes, the physical layer. |
| `process/` | How work moves: definition of done, review gates, repo baselines, cadences. |
| `security/` | Baselines, threat modeling, auth and session pitfalls, safe rendering, crypto. |
| `testing/` | Test strategy, standards by project class, what to leave untested. |

**Stays out:** anything naming one of your projects, a client, a person, or a host that is yours. Describe the pattern; put the instance in `private/`.

### `decisions/`

Architecture decision records (ADRs) about *how you work*, numbered `NNNN-<slug>.md`. A decision that belongs to one project goes in `private/projects/<project>/decisions/` instead.

A record is never edited after the day it is written. When a decision changes, write a new record and set the old one's `status` to `superseded`, with a link. That one line is the only edit allowed.

### `agentkit/`

Everything a coding agent loads, in one place. `python tools/sync.py push --apply` installs it into each agent's user-level folder on this machine, as listed in `config/settings.local.json`.

| Folder | Holds |
|---|---|
| `skills/<name>/SKILL.md` | Skills, per the Agent Skills specification. `_template/` is the starting point. `SOURCES.md` lists third-party skills you install but do not vendor. |
| `agents/<name>.md` | Agent definitions: a helper with one job, such as a reviewer. |
| `hooks/<name>.md` | Hook definitions: a script a tool runs by itself at a fixed moment, such as after every edit. |
| `workflows/<name>.*` | Multi-step orchestrations. |
| `instructions/<name>.md` | Starting points for a project's own `AGENTS.md`. Never named `AGENTS.md` here. |

**Stays out:** a skill that is meaningless outside one project (it lives in that project's repo, and its source in `private/projects/<project>/skills/`).

### `studies/<owner>__<repo>/`

What you learned from someone else's repo, pinned to the commit you read. The folder name is `<owner>__<repo>`, lowercase. Inside: `note.md` (what it is, strengths, weaknesses, the system behind it) and optionally `playbook/` (testing strategy, practices, judgment calls) and `skills/` generated from it.

**Stays out:** anything about the people. Profiles, scores, dossiers go in `private/people/`.

### `mcp/`

The public MCP server. `mcp/teardown-lab/` is a self-contained Python package: a repository X-ray engine, a CLI, 9 MCP tools over stdio, a Claude Code plugin and its own tests. It builds its own `.venv` with `uv`, so it is **not** in `tools/`; `tools/` stays standard-library only (decision 0007). `check.py` scans it for paths, secrets and line endings, but the package keeps its own README and test suite instead of the workspace frontmatter rules. See [decision 0014](../decisions/0014-the-public-mcp-lives-in-mcp.md).

**Stays out:** harvested repository data and private working notes. The tool's own 21-lens suite ships inside the package; the workspace's general skills stay in `agentkit/`.

### `templates/`

One starting point per kind of file. `tools/new.py` reads from here. Change a template and every future file changes; that is the point.

### `tools/`

`check.py` (every check, one command), `new.py` (scaffold a file from its template and index it), `sync.py` (install agent files outward, bring edits back), `validate.py` (skills against the specification), `clone.py` (clone a repo for study), `git_facts.py` (facts from git history). Tests in `tools/tests/`. Standard-library Python only.

### `config/`

`settings.example.json` ships. Copy it to `settings.local.json`, which is ignored, and fill in your handle, your identities, and the per-machine paths under `machines.<hostname>`.

## Ignored folders (their READMEs ship)

### `clones/`

Repos cloned for study. Disposable: anything worth keeping becomes a study. **Nothing here is ever run.**

### `private/`

| Folder | Holds |
|---|---|
| `people/` | Profiles and dossiers of real developers and teams, with evidence. `identities.json` maps every name and email seen in git to one handle. |
| `projects/<project>/` | One of your own projects: `brief.md`, `instructions.md` (installs as its `AGENTS.md`), `friction.md`, `changelog.md`, `progress.md`, `decisions/`, `audits/`, `skills/`, `agents/`, `hooks/`, `workflows/`. |
| `xp/` | You: `profile.md`, `inventory.md`, `backlog.md`, `snapshots/`, `growth/`. |
| `scratch/` | Anything temporary. |

Version it separately if you want: `git init` inside `private/` makes it its own repo, invisible to this one. Or keep it somewhere else entirely and point `private_root` in `config/settings.local.json` at that folder; the tools then read `people/`, `projects/` and `xp/` from there.
