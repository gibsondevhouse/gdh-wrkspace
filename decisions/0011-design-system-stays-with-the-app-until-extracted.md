---
title: The shared design system stays with the app that built it until it gets its own repo
kind: decision
status: proposed
created: 2026-12-07
updated: 2026-12-07
scope: the owner's app repos that pull the design system
---

# The shared design system stays with the app that built it until it gets its own repo

## Context

One app carries a plain-CSS design system that other apps copy in with a pull script which searches every drive for its folder. The migration map asked where it should live now that the app's engine, templates and skills have moved into this workspace. A design system is code, not knowledge, so it does not belong here.

## Decision

It stays where it is, inside the app, and nothing that pulls it changes. When a second app needs to change it (not only consume it), it moves to its own repository and every pull script is pointed at that repo's release.

## Rejected

- **Into this workspace under `assets/`:** this repo holds knowledge and agent files, both plain Markdown and small scripts. A CSS system with a build step and a specimen page is a different kind of thing with a different lifecycle.
- **Its own repo now:** nothing yet needs it versioned apart from the app that owns it. An empty repo is a chore with no payoff.

## Consequences

Easier: nothing moves today; the pull scripts keep working. The trigger for the move is written down, so the question is not reopened every month.

Harder: the app's folder has to stay findable by the pull scripts until then. Renaming it breaks every consumer.
