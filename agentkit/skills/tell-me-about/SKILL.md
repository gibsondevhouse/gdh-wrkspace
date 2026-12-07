---
name: tell-me-about
description: "Writes an educational guide on any topic the user asks about into knowledge/<topic>/ (scaffolded and indexed by tools/new.py) and, when docs_export is set in config, a matching Word (.docx) copy made with the bundled converter. USE FOR: 'tell me about <topic>', 'explain <concept> and keep it', 'write me a learning doc on <x>', a guide with a Word copy to read away from the repo. DO NOT USE FOR: a gap found in the user's own friction or growth notes (use my-dev-xp, which calls this for the writing), a project-specific note (that goes in the project's private folder), a decision between approaches (use tools/new.py decision)."
metadata:
  created: 2026-12-02
  updated: 2026-12-07
  source: shinjuterasu
---

# Tell me about

Create an educational reference document as Markdown in `knowledge/<topic>/`, indexed, and optionally a Word (`.docx`) copy in the user's export folder.

## Before you start

- Pick the kind: `guide` (how it works and how to do it well), `reference` (facts and tables), or `runbook` (exact steps). Default to `guide`. `docs/conventions.md` defines them.
- Pick the topic, one of the ten folders in `knowledge/`: `ai-agents`, `architecture`, `backend`, `data`, `frontend`, `generative-media`, `infrastructure`, `process`, `security`, `testing`. `docs/layout.md` says what each holds. A runbook lives in its topic with `kind: runbook`; there is no runbooks folder.
- A topic that only makes sense for one of the user's projects is not knowledge. Write it under `<private_root>/projects/<project>/` instead, without `new.py`, and index it in `<private_root>/INDEX.md`. `<private_root>` is `machines.<hostname>.private_root` in `config/settings.local.json`; when unset, it is this repo's `private/` folder.
- The `.docx` target is `machines.<hostname>.docs_export` in `config/settings.local.json`. When it is unset, skip the Word copy and say so.

## Steps

1. **Scaffold and index:** `python tools/new.py <kind> <topic> "<Title>"`. It copies `templates/<kind>.md` to `knowledge/<topic>/<slug>.md`, fills the frontmatter, and adds the line to `INDEX.md`. The slug is derived from the title: lowercase, hyphenated. Fix the placeholder sentence in the `INDEX.md` line.
2. **Write the guide** into that file, keeping the template's frontmatter, with this structure:
   - Title (`# ...`) and a one or two sentence summary
   - **What it is / core concepts:** plain-English definitions; explain each technical term the first time it appears
   - **How it works:** concrete mechanics, a mental model, a diagram or table
   - **Practical examples:** relevant to the user's stack, with any project, client, person or private host name replaced by the pattern ("a SvelteKit app on Cloudflare Pages")
   - **Limits, gotchas and best practices**
   - **Quick reference / summary**
   - `sources:` in the frontmatter listing where the facts came from. No evidence, write `n/a`, not a guess.
3. **Set `status`** to `current` when the guide is complete, or leave `draft`.
4. **Make the Word copy** when `docs_export` is set:
   ```
   python agentkit/skills/tell-me-about/scripts/md_to_docx.py knowledge/<topic>/<slug>.md <docs_export>/<slug>.docx
   ```
   The script needs the `python-docx` package (`pip install python-docx`); it is the one script in this kit that is not standard library. Without it, say so and skip.
5. **Verify** (see below).
6. **Reply concisely** with the relative path of the `.md`, the `.docx` path if made, and a brief overview of what is inside.

## Gotchas

- Never write to a hardcoded home or drive path. The only two destinations are `knowledge/<topic>/` and the configured `docs_export`.
- `new.py` refuses to overwrite. If the slug exists, extend that guide and bump its `updated` instead of making a second one.
- The `.docx` is a copy, never the source. Edit the Markdown; regenerate the Word file.
- Plain language and short sentences. A guide that needs the reader to already know the topic is a reference, not a guide.

## Verify

- `knowledge/<topic>/<slug>.md` exists, has frontmatter with `title`, `kind`, `status`, `created`, `updated`, and is linked from `INDEX.md`.
- The `.docx`, if made, exists and is non-empty.
- `python tools/check.py` passes (frontmatter, indexed, paths).
