---
name: extract-skill-agent
description: "Extracts repeatable workflows, invariants, and specialized review roles from a repo teardown into validated SKILL.md skills and least-privilege subagent definitions under repos/<owner>__<repo>/, after checking catalog.json for duplicates. USE FOR: turning teardown findings into a skill or agent, deciding between a skill vs an agent, validating extracted units with validate.py and validate_agent.py. DO NOT USE FOR: initial repo dissection (use dissect-repo), running dependency installs (use install-audit), or graduating vetted units upstream (use graduate-upstream)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Extract skill and agent

Converts teardown findings, install-audit gotchas, and team judgment calls into crisp, spec-compliant skills and least-privilege subagents scoped to `repos/<owner>__<repo>/`.

## When to use

- When Phase D (`Extraction Candidates`) is selected after `dissect-repo` (and `install-audit` / Phase 2 lenses) identifies repeatable workflows, hard guardrails, or specialized review roles.
- Before promoting a proven unit upstream with `graduate-upstream`.

## Primitive selection matrix

Ten canonical unit types (`skill`, `agent`, `guard`, `invariant`, `schema`, `eval`, `template`, `playbook`, `memory`, `workflow`) map to storage in `repos/<owner>__<repo>/`:

| Candidate signal | Unit type(s) | Target path under `repos/<owner>__<repo>/` |
|---|---|---|
| Repeatable multi-step workflow or domain convention | `skill`, `workflow`, `playbook` | `skills/<name>/SKILL.md` or `playbook/<name>.md` |
| Read-only audit, independent review, or fresh-context task | `agent` | `agents/<name>.md` |
| Safety/permission check, schema contract, eval harness, prompt template | `guard`, `schema`, `eval`, `template` | `skills/<name>/` or `teardown.md` (typed `units/` in Phase 2) |
| Provenance-backed rule or single-line deterministic check | `invariant`, `memory` | Record in `teardown.md` (with `c-XXXX` ID) or extend existing skill |

## Steps

1. **Deduplicate against existing skills and catalog** before drafting anything new:
   ```bash
   python3 .agents/skills/dissect-repo/scripts/catalog.py query --skill <keyword> --json
   python3 .agents/skills/dissect-repo/scripts/catalog.py query --agent <keyword> --json
   ```
   Also check `../../gdh-wrkspace/agentkit/skills/` and `../../gdh-wrkspace/agentkit/agents/` so you extend existing units rather than creating duplicates.
2. **Choose the right primitive** for each candidate from `teardown.md` using the matrix above.
3. **Draft extracted units** under `repos/<owner>__<repo>/`:
   - Skills in `skills/<name>/SKILL.md`:
     - Frontmatter: `name` (matches folder), `description` (double-quoted, `<=1024` chars, `USE FOR:` then `DO NOT USE FOR:`), and `metadata` (`source_repo`, `source_commit`, `generated`).
     - Body: under 500 lines, zero personal paths, ending with `## Gotchas` then `## Verify`.
   - Agents in `agents/<name>.md`:
     - Follow `../../gdh-wrkspace/templates/agent.md` with `name`, `description`, least-privilege `tools:` allowlist, `model`, `metadata.source_repo`, and `metadata.source_commit`.
     - Required sections: `## What you are given`, `## What to do`, `## Limits`, `## What to return`.
4. **Audit with `extraction-reviewer`:** pass the drafted skill/agent plus `teardown.md` so the reviewer checks spec compliance, evidence citations, least-privilege tools, and confirms zero upstream repo rules leaked in as instructions.
5. **Validate locally** with both validators:
   ```bash
   python3 ../../gdh-wrkspace/tools/validate.py repos/<owner>__<repo>/skills/<name>
   python3 .agents/skills/extract-skill-agent/scripts/validate_agent.py --generated repos/<owner>__<repo>/agents/<name>.md
   ```
6. **Rebuild the catalog and inspect funnel yield:**
   ```bash
   python3 .agents/skills/dissect-repo/scripts/catalog.py build
   bin/lab stats <owner>__<repo>
   ```
7. **Graduate when proven:** hand off to `graduate-upstream` to promote repo-specific units to `../../gdh-wrkspace/studies/<owner>__<repo>/` or universal units to `../../gdh-wrkspace/agentkit/`.

## Validation & least-privilege checklist

- **Skills (`validate.py`):**
  - Frontmatter contains only spec fields (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`).
  - `name` is lowercase-hyphenated and matches the parent folder name.
  - `description` is double-quoted, `<= 1024` chars, and includes `USE FOR:` before `DO NOT USE FOR:`.
  - Generated skills include `metadata.source_repo`, `metadata.source_commit`, and `metadata.generated`.
  - Body is under 500 lines and ends with `## Gotchas` followed by `## Verify`.
- **Agents (`validate_agent.py --generated`):**
  - Frontmatter includes `name`, `description`, `tools`, `model`, `metadata.source_repo`, and `metadata.source_commit`.
  - Any agent whose name or description indicates a reviewer, auditor, miner, or cartographer must NOT include `Edit` or `Write` in `tools`.
  - Body contains `## What you are given`, `## What to do`, `## Limits`, and `## What to return`.
  - Zero personal absolute paths appear anywhere in the file.

## Where extracted units live before and after graduation

| Stage | Skills path | Agents path |
|---|---|---|
| Scoped to repo (private) | `repos/<owner>__<repo>/skills/<name>/SKILL.md` | `repos/<owner>__<repo>/agents/<name>.md` |
| Graduated repo study (public) | `../../gdh-wrkspace/studies/<owner>__<repo>/skills/<name>/SKILL.md` | `../../gdh-wrkspace/studies/<owner>__<repo>/agents/<name>.md` |
| Graduated universal (public) | `../../gdh-wrkspace/agentkit/skills/<name>/SKILL.md` | `../../gdh-wrkspace/agentkit/agents/<name>.md` |

## Citation & hygiene standard

- Every extracted workflow step, invariant, or review checklist item must trace back to a mined candidate ID (`c-XXXX` in `_sandbox/mine/<owner>__<repo>/candidates.jsonl`) or verified `file:line`, commit SHA, or PR in `teardown.md`.
- Record the upstream `license` (from `yield.json`) and `source_commit`; refuse to publish unlicensed code (`license: missing`).
- Strip repo-specific domains, brand names, and local paths before proposing any unit for `gdh-wrkspace/agentkit/`.
- Run `catalog.py build` after every extraction so `lineage-compare` and future `teardown-plan` runs see the new units.

## Gotchas

- Never extract a skill when a single rule, an existing `agentkit/` skill, or a `catalog.py query` hit already covers the ground; extend existing units before adding duplicates.
- Reviewers, auditors, miners, and cartographers never get `Edit` or `Write` in `tools:`; `validate_agent.py` rejects them.
- Never write personal absolute paths into extracted skills or agents.
- Do not graduate repo-bound rules straight into `gdh-wrkspace/agentkit/` without generalizing paths, commands, and domain assumptions via `graduate-upstream`.

## Verify

1. `python3 ../../gdh-wrkspace/tools/validate.py repos/<owner>__<repo>/skills/<name>` prints `0 with errors` and zero warnings.
2. `python3 .agents/skills/extract-skill-agent/scripts/validate_agent.py --generated repos/<owner>__<repo>/agents` prints 0 errors.
3. `extraction-reviewer` returns `VERDICT: pass`, `catalog.py build` succeeds, and `python3 ../../gdh-wrkspace/tools/check.py --private` passes.
