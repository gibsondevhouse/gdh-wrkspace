# gdh-wrkspace

One workspace for everything you know, and nothing about any one project.

## Why this exists

If you build software by talking to coding agents, your knowledge ends up scattered: a skill in one agent's folder, a rule in a project's `CLAUDE.md`, a hard-won lesson in a chat log you will never find again, a second copy of all of it on the other machine. Two drives, two "brains", three places skills live. It works until it doesn't.

This repo is the shape that fixes it. It is a **shell**: a fixed set of folders, each with one job, plus a small set of scripts that keep the shape honest. You fill it over years. It never needs reorganizing, because the top level is sorted by *what kind of thing it is and who owns it*, not by what is hot this month.

It is built for vibe coders who want to get organized **before** they have to dig themselves out. Clone it empty. Keep it on a USB drive if you like. It works the same on macOS, Windows and Linux.

## The map

| Folder | Holds | Ships publicly? |
|---|---|---|
| [`knowledge/`](knowledge/README.md) | What you know, by topic: guides, standards, checklists, runbooks, references | Yes |
| [`decisions/`](decisions/README.md) | How you work, as numbered decision records: what you chose, what you rejected, why | Yes |
| [`agentkit/`](agentkit/README.md) | Everything a coding agent loads: skills, agents, hooks, workflows, instruction templates. The single source; installed outward by a script | Yes |
| [`studies/`](studies/README.md) | What you learned from other people's repos: about the code and the system behind it, never about the person | Yes |
| [`mcp/`](mcp/README.md) | The public MCP server: a local repo X-ray and card library that any MCP client can call | Yes |
| [`templates/`](templates/README.md) | The starting point for every kind of file here. Nothing is written from a blank page | Yes |
| [`tools/`](tools/README.md) | The scripts that keep the shape honest: one check command, one scaffold command, one install command. Standard-library Python only | Yes |
| [`docs/`](docs/README.md) | About this workspace itself: principles, layout, conventions, getting started, the migration map | Yes |
| [`config/`](config/README.md) | Settings. The example ships; your per-machine file does not | Example only |
| [`private/`](private/README.md) | People, your own projects, your XP, scratch. Gitignored. Make it its own private repo if you want it versioned | README only |
| [`clones/`](clones/README.md) | Repos cloned for study. Disposable; never run | README only |

Three root files tie it together:

- [`INDEX.md`](INDEX.md): the table of contents. Every document is linked from it. A document that is not indexed is lost.
- [`AGENTS.md`](AGENTS.md): the rules every coding agent reads here. `CLAUDE.md` just imports it.
- [`LICENSE`](LICENSE): MIT.

## The rules that make it future-proof

1. **Sort by kind and owner, not by topic, at the top level.** Topics change. "Knowledge I wrote", "decisions I made", "things agents load", "people (private)" do not.
2. **Topic by folder, type by metadata.** Inside `knowledge/`, a runbook sits next to the guide it belongs with. Its `kind:` in the frontmatter says what it is. No `runbooks/` top-level folder to go stale.
3. **Public shell, private overlay.** Anything about a real person or one of your own projects lives in `private/`, which git never sees. You can publish the shell at any time without an audit.
4. **One index, one check command, one template per kind.** `python tools/check.py` fails if a document is unindexed, missing its frontmatter, has a personal absolute path, uses CRLF, or looks like a secret.
5. **Machine-neutral.** Relative paths in every document. LF line endings everywhere. No symlinks, no executable bits, nothing a USB drive formatted exFAT cannot hold. What differs per machine goes in `config/settings.local.json`.
6. **Nothing from a blank page.** `python tools/new.py guide security "Web security baseline"` copies the template, fills the frontmatter and adds the index line.

The long form is in [`docs/principles.md`](docs/principles.md).

## Start here

```
git clone <this repo> my-workspace
cd my-workspace
python tools/check.py
python tools/new.py guide process "Definition of done"
```

Then read [`docs/getting-started.md`](docs/getting-started.md). It takes ten minutes.

## Status

**Scaffold.** The shape, the rules, the templates and the tools exist. The `knowledge/` folders are empty on purpose: the author is migrating two older workspaces into this one, and [`docs/migration-map.md`](docs/migration-map.md) is the plan. Fork it empty; that is the point.
