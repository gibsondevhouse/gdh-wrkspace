---
title: The system
kind: guide
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - gdh-dev/docs/the-system.md
tags: [agents, rulebook, checks, skills, memory, loop]
---

# The system

Why some repos come out so well built, and the six parts that make a casual request to a coding agent produce careful work.

## The idea

A well-built repo is not the work of people who type better prompts. It is the work of a **system** built around the coding agents, so that a casual request in plain language still produces careful work. You keep talking normally. The system holds the standard.

That is why the promise holds for vibe coders (people who build by talking to coding agents): the system is made of plain files and small scripts, and an agent can build every part of it for you.

## The six parts

| # | Part | What it is | The plain-language way to ask for it |
|---|---|---|---|
| 1 | **Rulebook** | One instruction file every agent reads at the start of every session. Rules are specific enough to check: not "handle errors well" but "an error is never swallowed without saying why". | "Add a rule for this to the instructions file." |
| 2 | **Checks** | Scripts that enforce the rules, so nobody has to remember them. One command runs them all. A git hook (a script git runs by itself) runs that command before every commit. | "Make one command that runs every check." |
| 3 | **Proof of done** | "Done" means the check command passed and its output was shown. An agent's word is not proof. | "Run the checks and show me the output." |
| 4 | **Skills** | Written instructions for a job that repeats: reviewing a change, preparing a release. An agent loads one only when that job comes up, so the rulebook stays short. | "Turn this into a skill." |
| 5 | **Memory** | Agents forget everything between sessions, so the repo remembers: a short note for each real decision, including the ideas that were rejected. | "Write a decision note: what we chose, what we rejected, why." |
| 6 | **The loop** | Every repeated mistake becomes a rule, and every rule that can be checked becomes a check. This is the part that makes the other five grow. | "That happened twice. Add a rule and a check so it can't happen again." |

## The part a system cannot hold: judgment

The six parts make an agent careful. They do not make it wise. Experienced teams also make calls no rule covers: what to refuse, what to leave untested, when the easy fix is the wrong one.

Those calls leave traces in what a team rejected, corrected and reverted. A study of a repo collects them into `playbook/judgment.md`: the situation, what an agent does by default, what the team does, what it costs them, and the sentence that asks for it. Over many studies, the same calls keep showing up. Those are the ones worth making your own.

## Why it is efficient

- **You install one part at a time.** A project with a rulebook and one check command is already ahead of most. Add the next missing part and stop.
- **You never start from a blank page.** A study shows how a real repo does each part, with file paths. Your agent adapts that to your project.
- **The system grows from your own mistakes.** You do not write a hundred rules up front. The repos worth copying did not either: their rulebooks are the result of their history, not where they started.
- **Your next step is always small.** Every review of your own work ends with at most three next moves.
- **Progress is measured, not felt.** Your scores move only on evidence in your own commits (see [the rubric](rubric/rubric.md)).

## What not to do

- **Do not paste another repo's rulebook into yours.** Its rules are about its code. Copy the shape of the system, and let your own project fill it in.
- **Do not build all six parts in one sitting.** Rules nobody needed yet are noise, and agents start ignoring a noisy rulebook.

## See also

- [Rubric](rubric/rubric.md): scores all six parts as one dimension, `agent-system`.
- [Repo baseline](../process/repo-baseline.md): the standard that makes the rulebook and checks mandatory per repo.
- [Definition of done](../process/definition-of-done.md): proof of done, as a rule.
