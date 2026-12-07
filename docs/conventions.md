---
title: Conventions
kind: reference
status: current
created: 2026-12-07
updated: 2026-12-07
---

# Conventions

The small rules that make every file here look the same, so that scripts can check them and people can skim them. `python tools/check.py` enforces the ones marked **checked**.

## Frontmatter (checked)

Every Markdown document in `knowledge/`, `decisions/`, `studies/` and `docs/` starts with a YAML block. `README.md` and `TEMPLATE.md` files are exempt.

```yaml
---
title: Web security baseline
kind: standard
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - https://example.org/a-reference
tags: [headers, csp, cookies]
---
```

| Key | Required | Values |
|---|---|---|
| `title` | yes | The document's title, same as its first heading |
| `kind` | yes | `guide`, `standard`, `checklist`, `runbook`, `reference`, `study`, `decision` |
| `status` | yes | `draft`, `current`, `superseded` (documents); `proposed`, `accepted`, `rejected`, `superseded` (decisions) |
| `created` | yes | `YYYY-MM-DD` |
| `updated` | yes | `YYYY-MM-DD`; bump it when the content changes |
| `sources` | no | Where it came from: URLs, `studies/` folders, commits |
| `tags` | no | Free-form, lowercase, for searching |
| `supersedes` / `superseded_by` | no | Relative path to the related document |

### Kinds

| Kind | Answers | Shape |
|---|---|---|
| `guide` | How does this work, and how do I do it well? | Explanation, worked example, house rules |
| `standard` | What must every instance have? | Numbered requirements, each checkable |
| `checklist` | Did I forget anything? | Checkboxes, one line each |
| `runbook` | What exact steps, in what order, right now? | Preconditions, numbered commands, what success looks like |
| `reference` | What are the facts? | Tables, lists, no argument |
| `study` | What did I learn from this repo? | Pinned commit, what was and was not run, findings, what to adopt and avoid |
| `decision` | What did I choose, and why? | Context, decision, rejected alternatives, consequences |

## File and folder names (checked for skills and studies)

- Lowercase, words separated by hyphens: `web-security-baseline.md`.
- Studies and clones: `<owner>__<repo>`, lowercase, two underscores.
- Decisions: `NNNN-<slug>.md`, four digits, never reused.
- Skills: the folder name equals the `name` in `SKILL.md`: 1 to 64 characters, lowercase letters, digits, hyphens.
- A folder that holds a subject gets a `README.md`, never an `index.md`.
- Only the repo root may hold a file named `AGENTS.md`, `CLAUDE.md` or `GEMINI.md`.

## Dates

`YYYY-MM-DD` everywhere: frontmatter, filenames, prose. Never a relative date ("last week") in a file that will be read later.

## Paths (checked)

- Relative to the repo root, or to `clones/`. Written with forward slashes.
- Never a personal absolute path: `/Users/<name>/`, `/Volumes/<drive>/`, `C:\Users\<name>\`, `/home/<name>/`. Those go in `config/settings.local.json`.
- A drive letter or mount point may appear when the document is *about* drives. Keep it generic (`U:\`, `/Volumes/<drive>`).

## Line endings and encoding (checked)

UTF-8, LF, final newline. `.gitattributes` normalizes on commit; `.editorconfig` tells editors. If a diff shows every line changed, someone's editor rewrote the endings: revert, do not commit.

## Links

- Markdown links, relative, to the file: `[Layout](layout.md)`, `[the baseline](../security/web-security-baseline.md)`.
- Every document gets one line in `INDEX.md`: `- [Title](path) — one sentence on what it is for.`

## Prose

- Plain language. Explain a technical term the first time it appears in a file.
- Short sentences. One idea each.
- Name the pattern, not the project. "A SvelteKit app on Cloudflare Pages", not the app's name.
- A claim cites evidence: a file path, a commit, a URL. No evidence, write `n/a`, not a guess.

## Secrets (checked)

No tokens, keys or passwords in any file, including `private/`. The check command scans for the common shapes. A reference to a secret names where it lives (`.env`, a vault), never the value.
