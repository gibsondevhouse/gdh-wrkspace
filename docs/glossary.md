---
title: Glossary
kind: reference
status: current
created: 2026-12-07
updated: 2026-12-07
---

# Glossary

Terms used across this workspace, explained once.

| Term | Meaning |
|---|---|
| **ADR** | Architecture decision record. A short dated note: what was chosen, what was rejected, why. Lives in `decisions/`. |
| **Agent** | A coding tool that reads and writes code from plain-language instructions: Claude Code, Codex, Gemini CLI, Cursor, Copilot CLI, OpenCode. Also: an agent *definition*, a helper with one job, in `agentkit/agents/`. |
| **Agent kit** | `agentkit/`: everything an agent loads, kept in one place and installed outward. |
| **Agent Skills** | An open specification for packaging instructions an agent loads on demand: one folder, a `SKILL.md` with `name` and `description`. |
| **Check command** | `python tools/check.py`. The one command that runs every check. "Done" means it passed. |
| **Clone** | A copy of someone else's repo under `clones/`, for reading only. Never run. |
| **Dossier** | Notes on one developer, organized by discipline, with evidence. Private. |
| **Friction log** | `friction.md` in a project: what agents keep getting wrong there. The evidence new rules are built from. |
| **Frontmatter** | The YAML block at the top of a Markdown file, between `---` lines. Holds the document's metadata. |
| **Hook** | A script a tool runs by itself at a fixed moment: before a commit, after an edit. |
| **Instructions file** | A project's rulebook for agents, usually `AGENTS.md`. Templates for it live in `agentkit/instructions/`. |
| **Kind** | What type of document a file is: guide, standard, checklist, runbook, reference, study, decision. Set in frontmatter. |
| **Machine-neutral** | Works the same on every computer the workspace is cloned on. Relative paths, LF, no symlinks, per-machine settings in config. |
| **Overlay** | `private/`: a folder inside the repo that git ignores, holding what must not be published. |
| **Playbook** | The reusable part of a study: testing strategy, practices, judgment calls, as files an agent can use. |
| **Proof of done** | The check command's output, shown. An agent's word is not proof. |
| **Rubric** | A fixed set of dimensions to score a repo, a developer or yourself on, so scores are comparable. |
| **Runbook** | Exact steps, in order, with commands, for a job you do under time pressure. |
| **Shell** | This repo's shape: folders, rules, templates and tools, without the content. Fork it empty. |
| **Skill** | A packaged set of instructions an agent loads when a particular job comes up. |
| **Study** | What you learned from reading someone else's repo, pinned to a commit. Public, about the code. |
| **Suite** | The set of agent files for one scope: a project's instructions, skills, agents, hooks and workflows. |
| **Sync** | `python tools/sync.py`: installs `agentkit/` into each agent's folder and brings edits back. |
| **Vibe coder** | Someone who builds software by talking to coding agents in plain language. |
| **XP** | Your own progress: profile, inventory, backlog, growth notes. Private. |
