# private/

The overlay: everything that must never be published. Git ignores this folder except for this file. The layout below ships so the shape is known; the contents never do.

```
private/
  INDEX.md                      every private document, linked (same rule as the public index)
  people/
    identities.json             every name and email seen in git → one handle
    <handle>/
      profile.md                on the rubric, with evidence; rewritten, with a snapshot each time
      snapshots/<date>.md
      disciplines/<discipline>.md   dossier entries by discipline, evidence-cited
    teams/<team>/
      profile.md
      snapshots/<date>.md
  projects/
    <project>/
      brief.md                  repo, stack, check command, what the suite holds
      instructions.md           installs as the project's AGENTS.md
      friction.md               what agents keep getting wrong here; evidence for new rules
      changelog.md              shipped work, with ticket and commit references
      progress.md               current state, kept aligned with the tracker and the disk
      decisions/NNNN-<slug>.md  decisions that belong to this project only
      audits/                   threat models, tech-debt plans, audit closures
      skills/ agents/ hooks/ workflows/
      destinations.json         optional: where its files install, if not the default
  xp/
    profile.md                  you, on the rubric
    inventory.md                what you have actually used
    backlog.md                  soft spots and topics to learn, ranked; each resolves into a guide
    snapshots/<date>.md
    growth/<date>__<slug>.md    one growth note per study
  config/
    tool-inventory-<hostname>.md   which agents are on that machine, where each loads files
  scratch/                      anything temporary
```

`python tools/new.py private` creates the folders.

## Rules

- Everything here starts from `templates/`. Same frontmatter, same conventions as the public side.
- History is append-only: snapshots, notes and growth notes are never deleted or rewritten. `profile.md` is the one file that gets rewritten, and it gets a snapshot each time.
- Every score cites evidence: a file, a commit, a PR. No evidence, `n/a`.
- Profiles describe how someone works, never guesses about who they are. Collected in one place, public git history becomes a file about a real person: keep it on your drive.
- No secrets here either. A reference to a secret names where it lives, never the value.
- Back this folder up. It is the part that cannot be rebuilt. To version it: `git init` inside `private/` and push to a private remote. The outer repo never sees a nested one.

## Before sharing the workspace

`git status` and `git ls-files private clones config` should show nothing but READMEs and the example settings. `python tools/check.py` verifies it.
