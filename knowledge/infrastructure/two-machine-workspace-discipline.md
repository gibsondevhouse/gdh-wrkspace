---
title: Two-machine workspace discipline
kind: guide
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - "shinjuterasu/infrastructure/shinjuterasu-knowledge-brain.md"
tags: [git, workspace, sync, windows, macos, exfat]
---

# Two-machine workspace discipline

A workspace that is cloned on two machines is not a sync service. It is a git repository that two machines happen to have, plus a small set of habits that keep the two clones byte-identical, so a `git pull` is always safe and a `git diff` is always meaningful. [Principles](../../docs/principles.md) says what the repo must look like (LF, relative paths, no symlinks, per-machine config). This guide is the operating discipline on top of that: what you do at the keyboard.

## The mental model

```
   Machine A                              Machine B
   clone on a USB drive                   clone on an internal volume
        │                                       │
        │  pull → edit → commit → push          │  pull → edit → commit → push
        └──────────────► remote ◄───────────────┘
                        (origin/main)
```

Each clone is **first-class**: neither machine is the master, neither is a backup of the other, and either may be the place where a given document was written. Nothing else (Dropbox, OneDrive, Syncthing, SMB) replicates these files. Only git does.

Three rules fall out of that picture:

1. **Pull before you write, push after you write.** A clone that is a week behind is not a second copy; it is a fork.
2. **The working tree must be byte-identical on both machines**, or every pull produces noise.
3. **Anything not worth committing does not travel.** Dependencies, generated reading copies, other people's repos, installers.

## How to do it well

- **Both clones track `origin/main` and nothing else.** Work on `main` directly, in small commits with a scoped prefix (`docs:`, `chore:`, `feat:`), one topic per commit. When both machines have moved, `git pull --rebase` replays local commits on top of the remote ones and keeps history linear. Rebase, never merge-commit.
- **Never commit a secret, even to a private repo.** A private repo still gets cloned, forked and eventually shared.
- **Binary reading copies stay outside the repo.** A `.docx` export of a Markdown document is a convenience for one machine, not the record. A binary in history is permanent and unmergeable, so each machine regenerates its own copies and they never travel through git. The Markdown is the record.
- **Run `git` inside the clone, never from a parent folder.** When the clone sits inside a larger working area that is itself a repo (or an empty one), `git status` from the parent shows nothing and `git add .` from the parent stages nothing. The two never fight, but nobody tracks the clone for you.
- **Keep the clone root short** on Windows. Deep paths plus the default 260-character limit break builds.
- **Tooling is machine-local; knowledge is portable.** Scripts may need an interpreter path that differs per machine; that difference lives in per-machine config, never in the documents.

## When one clone sits on a volume without ownership metadata

An exFAT or FAT-class volume (common for a USB drive, sometimes for a Windows data drive) records no file ownership, no symlinks, no executable bits, and is case-insensitive. Each of those has a git consequence and a one-time or per-commit fix:

| Constraint | Consequence | What to do |
| --- | --- | --- |
| No ownership metadata | `fatal: detected dubious ownership` | one-time `git config --global --add safe.directory <path-to-clone>` |
| No symlinks | links become plain files | no symlinked docs or scripts in the repo |
| No executable bits | `100755 -> 100644` mode changes appear in `git diff` | do not commit the mode change; check `git diff` before `git add`; run scripts as `python script.py`, not `./script.py` |
| Case-insensitive paths | a case-only rename is invisible | rename through a temp name: `git mv a.md tmp && git mv tmp A.md`; prefer lowercase hyphenated slugs so it never comes up |

## Symptoms and fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Every file is "modified" after checkout on Windows | CRLF conversion (`core.autocrlf=true` is a common Windows default) | keep `.gitattributes` with `eol=lf`; run `git add --renormalize .` once |
| Merge conflict in the index file on every pull | every new document edits the same table | accept both lines; it is the one file that conflicts by design |
| A reading copy is missing after a pull | binaries never travel through git | regenerate it from the Markdown on that machine |
| A 200 MB installer appears in `git status` | `git add .` in a hurry | `.gitignore` blocks `*.dmg`, `*.iso`, `*.pkg`, `*.zip`; if one is already committed, history must be rewritten, because git never forgets a blob |

## The loop, as commands

```bash
cd <clone>
git status                       # expect clean, otherwise finish or stash first
git pull --rebase origin main    # take the other machine's work first
# write
git add <files> INDEX.md
git commit -m "docs(<topic>): add <slug>"
git push origin main
```

On the other machine, next session: `git pull --rebase`, and the document is there, with its history.

## See also

- [Principles](../../docs/principles.md), especially "Machine-neutral by construction"
- [Using a Mac-formatted USB-C dev drive on Windows](usbc-dev-drive-on-windows.md)
