# tools/

The scripts that keep the shape honest. Standard-library Python 3.9+ only: nothing to install, so the workspace runs from a USB drive on a fresh machine.

| Script | Does |
|---|---|
| `check.py` | Runs every check (`--private` checks the private workspace). The one command. Exit code 0 means pass. |
| `new.py` | Scaffolds a file from its template, fills the frontmatter, adds the index line. |
| `sync.py` | Suites: `general` (this repo's `agentkit/`, installed at user level) and one per project in `<private_root>/projects/`. `status` compares, `push` installs, `pull` brings back newer installed copies, `import` adopts a skill folder. Refuses to push a broken skill. Never deletes. |
| `validate.py` | Checks every skill against the Agent Skills specification and the house rules. `check.py` and `sync.py` both use it. |
| `clone.py` | Clones a repo into `clones/<owner>__<repo>/` for study (history kept, old blobs skipped, nothing run). |
| `git_facts.py` | Prints JSON facts from a repo's git history: authors, commit counts, dates, paths touched; matches authors to handles with the private `identities.json`. |
| `wscommon.py` | Shared constants and helpers (frontmatter reader, path rules, config). Not a command. |
| `hooks/pre-commit` | A git hook that runs `check.py` (`hooks/pre-commit-private` runs `check.py --private` in the private repo). Install with `cp tools/hooks/pre-commit .git/hooks/pre-commit`. |
| `tests/` | `unittest` tests. Run with `python -m unittest discover -s tools/tests -t tools`. `check.py` runs them too. |

## What `check.py` checks

| Check | Rule it enforces |
|---|---|
| frontmatter | Every document in `knowledge/`, `decisions/`, `studies/`, `docs/` has `title`, `kind`, `status`, `created`, `updated` with allowed values |
| indexed | Every such document is linked from `INDEX.md` |
| paths | No personal absolute paths in any shipped Markdown |
| line-endings | No CRLF in any tracked text file |
| reserved-names | No `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` outside the root |
| skills | Every skill in `agentkit/skills/` and `studies/*/skills/` passes the specification and the house rules (`validate.py`): valid `name` equal to its folder, `description` with `USE FOR:` then `DO NOT USE FOR:`, only specification fields, under 500 lines, ends with `## Gotchas` then `## Verify`; generated skills carry `metadata.source_repo`, `source_commit`, `generated` |
| private | Git tracks nothing under `private/`, `clones/`, or `config/*.local.*` |
| secrets | No strings shaped like API keys, tokens or private keys |
| layout | Every folder in the documented layout exists and has a `README.md` |
| tests | `tools/tests/` pass |

## Rules

- Every script resolves the repo root from its own location (`Path(__file__).resolve().parents[1]`), never from the current directory.
- Change a script and its test together.
- When a rule in `AGENTS.md` can be checked, add it here.
