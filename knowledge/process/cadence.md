---
title: Cadence
kind: guide
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - shinjuterasu/AGENTS.md (section "Recurring Cadence")
tags: [cadence, process, audit, review]
---

# Cadence

The recurring rhythm that keeps a solo engineering practice honest: a few fixed moments at which you look at the whole instead of the ticket in front of you. Each item names the trigger, the action, and where the result goes.

## How it works

- **Weekly: a glance at your tracker.** Anything "In Review" older than 3 days gets the review gate run on it, with one of two outcomes: promote or park. See [Solo review gate](solo-review-gate.md).
- **Monthly: audit your most active project.** Run a tech-debt audit and a code-reality check (does the tracker match what is actually on disk and deployed?). The closure note goes in that project's private `audits/` folder.
- **Per surprise or incident:** turn it into a guide or a guardrail the same day. A knowledge gap becomes a guide; a security gap becomes a check or a checklist item. Deeper topics you cannot cover now go on a learning backlog.
- **Quarterly: prune.** Remove stale guides from the index and confirm skills still match the active agent tooling. Paths and tool names drift when tooling changes.

## How to do it well

- Put the weekly and monthly items on a calendar. A cadence that lives only in a document is a wish.
- Every cadence item produces a file: a note, a changelog line, an audit closure. If it left no trace, it did not happen.
- The monthly audit is for the *most active* project, not the most neglected. Neglected projects get the repo baseline applied when you next touch them.

## Worked example

A data-backed app has been the week's focus. Monday: the tracker shows two tickets in review since last Tuesday; both get the gate, one is promoted and one is split. First of the month: the audit finds that the branch flow in the conventions file no longer matches the deploy, and the closure note records the fix. Mid-month a forged-header bug is found in review; by evening there is a guide on trust boundaries and a negative test in the suite.

## Pitfalls

- Letting "In Review" become a holding pen. The 3-day rule exists so that the column is always short.
- Skipping the quarterly prune. Stale skills with dead paths are worse than none: an agent follows them.

## See also

- [Definition of done](definition-of-done.md)
- [Repo baseline](repo-baseline.md)
