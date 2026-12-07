---
title: Principles
kind: reference
status: current
created: 2026-12-07
updated: 2026-12-07
---

# Principles

The rules this workspace follows, and why each one is there. When a change here is tempting, check it against these first. If it breaks one, write a decision record before making it.

## 1. Sort by kind and owner at the top, by topic underneath

The top-level folders answer two questions: *what kind of thing is this?* and *who may see it?* Knowledge, decisions, agent files, studies, templates, tools, config: those are kinds. Public and private: that is ownership.

Topics (security, frontend, infrastructure) live one level down, inside `knowledge/`. Topics drift: a folder called `cloudflare/` is a bet on a vendor. A folder called `knowledge/` is not a bet on anything.

**Test:** will this folder still make sense in ten years, with none of today's tools? `knowledge/` yes. `sveltekit/` no.

## 2. Topic by folder, type by metadata

Inside `knowledge/security/` you will find guides, a standard, a checklist and a runbook side by side. Each file's frontmatter says which it is (`kind: runbook`). There is no `runbooks/` folder at the top level, because a runbook about deployment belongs next to the deployment guide, not three folders away next to a runbook about databases.

Folders are for *finding*. Metadata is for *filtering*. One folder per document; any number of attributes.

## 3. Public shell, private overlay

Everything in this repo can be published at any moment without an audit, because anything that would need one lives in `private/`, which git ignores. People you have studied, your own projects, your growth notes, your machine paths.

The shape of `private/` is documented and shipped (its READMEs). Its contents never are. If you want it versioned, `git init` inside it: a repo nested in an ignored folder is invisible to the outer one.

**Test:** could you push this repo to a public remote right now? If any file makes you hesitate, it is in the wrong folder.

## 4. Zero project-specific information in the shell

A guide describes a pattern. The project it was learned on is an instance. The pattern goes in `knowledge/`; the instance goes in `private/projects/<project>/`. The guide may say "a SvelteKit app on Cloudflare Pages". It may not say which one.

This is what makes the knowledge reusable: a rule that names a project is a rule nobody else can apply.

## 5. One index, one check command, one template per kind

`INDEX.md` links every document. `python tools/check.py` is the only command you need to run before saying something is done. `templates/` has one starting point per kind of file. Three singular things, so nobody has to remember a list.

## 6. Nothing from a blank page

Every file starts from its template. `tools/new.py` copies it, fills the frontmatter and adds the index line. Blank pages produce inconsistent files; inconsistent files cannot be checked.

## 7. Machine-neutral by construction

The workspace is cloned on different operating systems, sometimes on a USB drive formatted exFAT (no symlinks, no executable bits, no file ownership, case-insensitive). So:

- Every path in a document is relative to the repo root, or to `clones/`.
- Line endings are LF everywhere. `.gitattributes` enforces it.
- Nothing depends on a symlink or an executable bit.
- Nothing is installed: the tools use only what ships with Python.
- Anything that differs per machine goes in `config/settings.local.json`, keyed by hostname.

## 8. Agents are told once, and told where

`AGENTS.md` at the root is the one rulebook. `CLAUDE.md` imports it. No other file in the repo uses those names, because tools load them automatically and a second rulebook is a contradiction waiting to happen.

Agent files (skills, agents, hooks, workflows) have one source, `agentkit/`, and are installed outward by a script. An edit to an installed copy is lost at the next install, so the rule is simple: never edit an installed copy.

## 9. The loop

Every repeated mistake becomes a rule in `AGENTS.md`. Every rule that a script can check becomes a check in `tools/check.py`. Every real choice becomes a decision record. This is how the workspace improves without anyone having to remember to improve it.

## 10. Plain language

Someone new to a term should be able to read any file here. Explain a term the first time it appears in a file. This is not a style preference; it is what makes the workspace shareable with the people it is meant for.
