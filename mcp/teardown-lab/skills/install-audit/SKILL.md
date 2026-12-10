---
name: install-audit
description: "Captures a clean pre-install baseline for a repo in active-teardown/, runs or observes dependency installation, diffs all post-install file and lockfile mutations, and logs issues to repos/<owner>__<repo>/install.md. USE FOR: installing dependencies in active-teardown/, tracking post-install changes, documenting broken setups or environment workarounds. DO NOT USE FOR: cloning or pruning repos (use clone-intake), pre-scanning (use teardown-plan), or static architecture dissection (use dissect-repo)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Install audit

Turns every dependency install and build probe in `active-teardown/` into a reproducible diff: what changed in tracked files, what untracked artifacts appeared, how much disk it cost, and what failed or required workarounds.

## When to use

- When Phase A (`Install Audit`) is selected in `repos/<owner>__<repo>/plan.md`.
- Before and after running `npm`, `pnpm`, `bun`, `uv`, `pip`, `cargo`, or `go` install commands in `active-teardown/<owner>__<repo>/`.
- When diagnosing why a repo fails to install or mutates its own tracked files during setup.

## Pre-install safety check

Before running any install command, inspect `_sandbox/scans/<owner>__<repo>/triggers.json` (from `teardown-plan`):
- If `flags.high_install_risk` is `true`, check `flags.high_install_risk_reasons` (`postinstall`, `prepare`, native addons, `build.rs`).
- When install risk is elevated, run `supply-chain-safety-dissect` first or pass `--ignore-scripts` on the initial probe.

## Steps

1. **Confirm stage placement:** Verify the repo is in `active-teardown/<owner>__<repo>/` (never install in `staging/`).
2. **Capture a pre-install baseline** (saved in `_sandbox/baselines/` and hashed into `repos/<owner>__<repo>/evidence.json`; refuses to overwrite without `--force`):
   ```bash
   python3 .agents/skills/install-audit/scripts/install_audit.py snapshot active-teardown/<owner>__<repo>
   ```
3. **Run the install command through the auditor** (requires an existing baseline; optionally pass `--ignore-scripts` and `--isolate-home`):
   ```bash
   python3 .agents/skills/install-audit/scripts/install_audit.py run active-teardown/<owner>__<repo> -- <install-command>
   ```
4. **Generate the cumulative post-install diff** (compares working-tree SHA-256 digests for dirty tracked files, manifests, and pre-existing untracked files):
   ```bash
   python3 .agents/skills/install-audit/scripts/install_audit.py diff active-teardown/<owner>__<repo>
   ```
5. **Write `repos/<owner>__<repo>/install.md`** with required YAML frontmatter (`source_repo`, `source_commit`), citing the 12+ hex prefix of the baseline SHA-256 from `evidence.json`:
   ```yaml
   ---
   title: <owner>/<repo> install audit
   kind: reference
   status: current
   created: YYYY-MM-DD
   updated: YYYY-MM-DD
   ---
   ```
   Record in `install.md`:
   - `source_commit`, exact command(s), runtime versions (Node/Python/Rust), and exit code
   - Every modified tracked file and lockfile/config mutation from `diff`
   - Untracked directories/files and disk size in MB
   - Every installation issue hit (missing system libraries, undocumented `.env` requirements, `postinstall` scripts, peer-dep errors, broken build contexts) and the exact fix or workaround.
6. **Rebuild the catalog and optionally prune:**
   ```bash
   python3 .agents/skills/dissect-repo/scripts/catalog.py build
   ```
   Once `install.md` is saved and no further runtime build tests are needed, reclaim space with:
   ```bash
   python3 .agents/skills/clone-intake/scripts/lab_clone.py prune <owner>__<repo> --stage active-teardown
   ```

## What `install.md` must capture

| Section | Required evidence |
|---|---|
| Environment & command | `source_commit`, OS/arch, runtime versions, exact install command, exit code |
| Tracked mutations | Every modified or dirty tracked file/lockfile reported by `install_audit.py diff` |
| Untracked & disk cost | Top-level untracked folders (`node_modules`, `.venv`, etc.) and total MB added |
| Setup friction & fixes | Missing system deps, undocumented `.env` vars, lifecycle script failures, exact workaround |

## Baseline & pruning lifecycle

1. `snapshot` records `HEAD`, `git ls-files -s` hashes, and pre-existing dirty/untracked files into `_sandbox/baselines/active-teardown--<owner>__<repo>.json`.
2. `run` or manual install executes inside `active-teardown/<owner>__<repo>/` while keeping `.git` and `_sandbox/scans/` untouched.
3. `diff` compares current state against the baseline, listing modified manifests, lockfile drift, and MB added per untracked folder.
4. `lab_clone.py prune` reclaims heavy untracked build/dependency directories after `install.md` is saved.

## Common install failure modes to log

- Undocumented system libraries (e.g., `libsqlite3-dev`, `cmake`, `pkg-config`, `python3-dev`) required by native bindings.
- Missing `.env` or `.env.example` secrets that cause postinstall scripts or schema generators to abort.
- Lockfile drift where `npm install` or `pnpm install` rewrites tracked `package-lock.json` / `pnpm-lock.yaml`.

## Gotchas

- Never install before taking a `snapshot`; without a baseline you cannot tell pre-existing repo quirks from install-time mutations.
- Never write `install.md` inside the clone itself — store it in `repos/<owner>__<repo>/install.md`.
- Watch for `postinstall` / `prepare` scripts and lockfile churn: if `install_audit.py diff` shows tracked lockfile or source edits after a plain install, flag that as a build-hygiene finding for `dissect-repo` and `supply-chain-safety-dissect`.
- Never run `lab_clone.py prune` until `install.md` has captured all disk sizes and untracked artifacts.

## Verify

1. `install_audit.py diff active-teardown/<owner>__<repo>` runs cleanly and its output is recorded in `repos/<owner>__<repo>/install.md`.
2. `python3 .agents/skills/dissect-repo/scripts/catalog.py build` updates `repos/catalog.json` and `repos/INDEX.md`.
3. `python3 ../../gdh-wrkspace/tools/check.py --private` passes on the new/updated `install.md`.
