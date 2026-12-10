---
name: graduate-upstream
description: "Promotes proven teardown dossiers, guides, skills, and agents from teardown-lab into gdh-wrkspace/studies/ or curated gdh-wrkspace/agentkit/ per ADR 0001 after collision, privacy, and spec checks. USE FOR: graduating vetted studies, repo-bound skills/agents to studies/, or universal skills/agents to gdh-wrkspace/agentkit/. DO NOT USE FOR: initial skill extraction from a teardown (use extract-skill-agent), comparing forks (use lineage-compare), or contribution onboarding (use contrib-onboard-dissect)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Graduate upstream

Promotes proven teardown dossiers, repo-bound skills/agents, and universal engineering skills/agents from private `teardown-lab` into public `../../gdh-wrkspace/` while enforcing ADR 0001 and zero-leakage checks.

## When to use

- After a teardown dossier, extracted skill, or subagent has been validated in `teardown-lab` and is ready to publish to `../../gdh-wrkspace/`.
- Never during initial drafting; units prove themselves in `teardown-lab` first.

## Placement rules (ADR 0001)

| Artifact Type | `--target-kind` | Destination in `gdh-wrkspace` | Notes |
|---|---|---|---|
| Universal skill | `agentkit-skill` | `agentkit/skills/<name>/` | Must be generalized; zero repo-bound paths |
| Universal subagent | `agentkit-agent` | `agentkit/agents/<name>.md` | Least-privilege `tools:` allowlist required |
| Repo study note | `study-note` | `studies/<owner>__<repo>/note.md` | Requires `--repo`; link in `INDEX.md` |
| Repo-bound skill | `study-skill` | `studies/<owner>__<repo>/skills/<name>/` | Requires `--repo` + `metadata.generated` |
| Repo-bound agent | `study-agent` | `studies/<owner>__<repo>/agents/<name>.md` | Requires `--repo` + pinned `source_commit` |

## Steps

1. **Confirm readiness and target placement:**
   Verify the unit passed `validate.py` / `validate_agent.py` in `teardown-lab` and select the matching `--target-kind` from the ADR 0001 table above.

2. **Run pre-flight graduation check (dry-run):**
   ```bash
   python3 .agents/skills/graduate-upstream/scripts/graduate.py check \
     --source repos/<owner>__<repo>/skills/<name> \
     --target-kind study-skill --repo <owner>__<repo>
   ```
   `graduate.py check` verifies:
   - No name collisions in `gdh-wrkspace/agentkit/` or `gdh-wrkspace/studies/` (unless `--force` is explicitly passed).
   - Zero matches for `PERSONAL_PATH_RE` (home/volume absolute paths), `SECRET_RE` (API keys/tokens/private keys), or private `people/` references.
   - Skill spec and house rules via `gdh-wrkspace/tools/validate.py` (`house=True`, plus `generated=True` for `study-skill`).

3. **Scrub or generalize flagged content:**
   If `check` reports personal paths, `people/` references, secrets, or repo-specific assumptions in an `agentkit/` candidate, clean them in the private source or a generalized copy and re-run `graduate.py check` until it exits 0.

4. **Promote to `gdh-wrkspace` (`--apply`):**
   ```bash
   python3 .agents/skills/graduate-upstream/scripts/graduate.py promote \
     --source <source-path> --target-kind <kind> [--repo <owner>__<repo>] --apply
   ```
   Without `--apply`, `promote` runs all checks as a dry-run and prints the planned destination without writing files.

5. **Index and verify the public workspace:**
   If promoting a `study-note`, ensure `../../gdh-wrkspace/INDEX.md` links `studies/<owner>__<repo>/note.md`. Then run:
   ```bash
   python3 ../../gdh-wrkspace/tools/check.py
   python3 ../../gdh-wrkspace/tools/validate.py
   ```
   If promoting an `agentkit-skill` or `agentkit-agent`, optionally run `sync.py push general --apply` only when ready to install globally.

## Pre-graduation checklist

Before running `graduate.py promote --apply`, confirm:
- **Proven in practice:** the skill, agent, or dossier was exercised on at least one real clone in `teardown-lab`.
- **No overlap:** `gdh-wrkspace/agentkit/` does not already have an equivalent unit (extend existing skills rather than duplicating).
- **Clean boundaries:** `agentkit/` candidates contain zero project-specific paths, private `people/` handles, or `clones/` assumptions; `studies/` candidates retain `source_repo` and `source_commit`.
- **JSON automation:** pass `--json` to `graduate.py check` or `promote` when chaining with validation scripts.

## Example: promoting a repo study and skill

```bash
# 1. Dry-run check on the study note
python3 .agents/skills/graduate-upstream/scripts/graduate.py check \
  --source repos/acme__widget/teardown.md \
  --target-kind study-note --repo acme__widget

# 2. Apply promotion for the study note and its repo-bound skill
python3 .agents/skills/graduate-upstream/scripts/graduate.py promote \
  --source repos/acme__widget/teardown.md \
  --target-kind study-note --repo acme__widget --apply
python3 .agents/skills/graduate-upstream/scripts/graduate.py promote \
  --source repos/acme__widget/skills/widget-conventions \
  --target-kind study-skill --repo acme__widget --apply
```

## Gotchas

- Never place repo-bound skills or agents in `gdh-wrkspace/agentkit/`; ADR 0001 keeps `agentkit/` strictly curated for universal units.
- Never bypass `graduate.py check` with manual file copies; personal paths, CRLF line endings, or `people/` links will fail `check.py`.
- Do not commit or push changes in `gdh-wrkspace` unless explicitly instructed by the user.
- `graduate.py` skips `__pycache__/` and `.pyc` files when copying skill directories, and normalizes text files to UTF-8 LF.

## Verify

1. `graduate.py check` exits 0 with zero collisions, zero privacy/secret matches, and `validate.py` passing.
2. `python3 ../../gdh-wrkspace/tools/check.py` passes all checks in `gdh-wrkspace`.
3. `python3 ../../gdh-wrkspace/tools/validate.py` reports 0 errors and 0 warnings across `agentkit/` and `studies/`.
