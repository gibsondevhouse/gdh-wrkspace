---
title: The public workspace is MIT licensed, documents included
kind: decision
status: proposed
created: 2026-12-07
updated: 2026-12-07
scope: this repository
---

# The public workspace is MIT licensed, documents included

## Context

The workspace is published so other people can fork the shell and read the knowledge. It holds both code (the tools) and writing (guides, standards, decisions). The migration map asked whether the writing should carry a different license from the code.

## Decision

One license, MIT, for everything in the repository. Forking the shell, copying a guide into your own workspace, and adapting a skill are all the intended uses, and MIT allows all of them with attribution.

## Rejected

- **CC BY 4.0 for the documents, MIT for the code:** two licenses in one repo is a question every forker has to answer, for no gain the owner wants.
- **A share-alike license for the writing:** it would stop someone from folding a guide into a private workspace, which is exactly what the shell is for.

## Consequences

Easier: one `LICENSE` file, one answer. Anyone may fork the empty shell or the full one.

Harder: nothing meaningful. Attribution is the only requirement.
