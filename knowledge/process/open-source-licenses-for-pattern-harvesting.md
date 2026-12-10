---
title: Open-Source Licenses for Pattern Harvesting
kind: guide
status: current
created: 2026-12-10
updated: 2026-12-10
sources:
  - https://spdx.org/licenses/
  - https://opensource.org/licenses
  - https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository
tags: [licensing, open-source, compliance, pattern-harvesting]
---

# Open-Source Licenses for Pattern Harvesting

A practical guide to software licenses when you study public GitHub repositories and extract reusable patterns, prompts, or agent skills. **Note: This is an educational explanation, not legal advice.**

## Public on GitHub does not mean free to copy

Many people assume that any public repository on GitHub is free to reuse. It is not.

Under copyright law, code is protected the moment someone writes it. When a repository has **no `LICENSE` file** (often called **"All rights reserved"**), GitHub's Terms of Service let you view and fork the repository on GitHub, but you do **not** have permission to copy, modify, or redistribute its code, prompts, or rules into your own projects or skill bundles.

An **open-source license** is the author's written permission slip. Most repositories use a standard **SPDX** (Software Package Data Exchange) identifier—such as `MIT` or `GPL-3.0`—so tools can tell at a glance what you are allowed to do.

## Idea vs. Expression

Before looking at license tiers, it helps to separate two things:

- **Abstract ideas and architecture:** Learning *how* a system works (for example, *"validate request payloads before touching the database"*) and writing your own fresh explanation or code from scratch. Copyright generally protects the specific *expression*, not the underlying idea.
- **Expressive code, prompts, and rules:** Copying code snippets, configuration files, system prompts, or rule text verbatim—or closely adapting them. That *is* governed by the repository's license.

Automated pattern-harvesting tools often quote snippets, copy rule structures, or turn repo conventions into reusable skill files. Because tools blur the line between summarizing and copying, your harvester needs clear license rules.

## The three practical tiers for pattern harvesting

### 1. Permissive licenses

Examples: `MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `Unlicense`.

Permissive licenses let you reuse, adapt, and republish patterns into both open-source and proprietary skills or projects, with minimal conditions:

- **Keep attribution:** Preserve the original copyright notice and license text (except `Unlicense`, which dedicates the work to the public domain).
- **Apache-2.0 extras:** `Apache-2.0` includes an explicit **patent grant** (protection against patent claims from contributors) and requires you to note if you modified the original files.

### 2. Copyleft licenses

Copyleft licenses use a **"share-alike"** rule: if you redistribute derivative works based on copyleft code, you must release those derivatives under the same (or compatible) copyleft license.

- **Weak copyleft (`MPL-2.0`, `LGPL-2.1`, `LGPL-3.0`):** File-level or library-level share-alike. Changes to the licensed files themselves must stay under that license, while separate files in a larger bundle can often use another license.
- **Strong copyleft (`GPL-2.0`, `GPL-3.0`):** Project-level share-alike. Combining GPL code or verbatim GPL rules into a larger bundle can require the entire bundle to be licensed under the GPL.
- **Network copyleft (`AGPL-3.0`):** Same as GPL-3.0, plus running modified code as a hosted web service counts as distribution, triggering the source-sharing requirement.

**Why automated harvesters must treat copyleft carefully:** If your tool silently exports a pattern from a `GPL-3.0` or `AGPL-3.0` repository into an `MIT`-licensed skill pack, you create a license conflict. Automated harvesters should flag copyleft sources, stamp explicit attribution and license metadata, and **block silent republication** into permissive or proprietary bundles without human review.

### 3. Unlicensed, proprietary, or unknown custom licenses

Examples: `NOASSERTION`, missing `LICENSE` file, commercial/source-available licenses, or custom prose licenses.

Without a clear OSI-approved (Open Source Initiative) license, you do not have clear permission to redistribute excerpts or derived skills. Automated export gates should **block these by default**—allow local study notes if appropriate, but never export reusable skills or public bundles.

## Quick decision table

Can my tool export a harvested pattern into a reusable skill?

| License Tier | Examples | Auto-Export to Skill? | Required Action |
|---|---|---|---|
| **Permissive** | `MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `Unlicense` | **Yes** | Stamp copyright, source URL/commit, and license metadata; note changes for `Apache-2.0` |
| **Weak Copyleft** | `MPL-2.0`, `LGPL-3.0` | **Flagged** | Stamp license metadata; keep extracted file/snippet separate or review before bundling |
| **Strong / Network Copyleft** | `GPL-2.0`, `GPL-3.0`, `AGPL-3.0` | **Blocked for permissive/private bundles** | Human review required; either write a clean-room original guide from ideas only or keep within a compatible GPL bundle |
| **Unlicensed / Unknown / Proprietary** | No `LICENSE`, `NOASSERTION`, custom | **Blocked** | Study privately only; do not export or republish |

## How to do it well

- **Check the SPDX identifier before harvesting:** Read the repository's root `LICENSE` file (or the hosting platform's license API) at the exact commit you are studying.
- **Enforce an export gate in code:** Never rely on memory. Make your export script refuse to package any card whose source license is `unknown`, `NOASSERTION`, or copyleft when targeting a permissive skill collection.
- **Stamp an attribution block on every exported skill:** Include the source repository, pinned commit, and SPDX license in the exported skill's metadata or footer so attribution travels with the skill.

### What an attribution block looks like

In a Markdown skill file (such as a `SKILL.md` frontmatter + footer), keep attribution machine-readable and human-visible:

```yaml
---
name: safe-retry-pattern
description: Exponential backoff with jitter for HTTP clients.
metadata:
  source_repo: https://github.com/example-org/http-client
  source_commit: a1b2c3d4
  source_license: MIT
---
```

Pair that metadata with a short attribution line at the bottom of the file:

```markdown
## Attribution

Adapted from `example-org/http-client` (commit `a1b2c3d4`), licensed under the MIT License.
```

## Worked example

Suppose an automated pattern harvester scans three public repositories and tries to export skills into an `MIT`-licensed team skill library:

1. **Repo A (`MIT`):** The harvester extracts a structured logging rule, stamps `source_license: MIT` and the commit hash in the skill's attribution block, and exports it cleanly.
2. **Repo B (`GPL-3.0`):** The harvester finds a clever test-fixture pattern. Because the target library is `MIT`, the export gate **blocks** automatic export and flags the card for human review. A developer reads the idea, discards the repo's exact text, and writes an original clean-room guide instead.
3. **Repo C (no `LICENSE` file):** The harvester marks the license as `NOASSERTION` and **blocks** export completely. The developer can still read the code on GitHub to learn, but no snippets or derived skills leave the study scratchpad.

## Pitfalls

- **Treating "no license" as public domain:** Missing a `LICENSE` file means *all rights reserved*, not `Unlicense`.
- **Stripping attribution during cleanup:** Summarizing or reformatting a permissive file does not remove the duty to keep its copyright and license notice when substantial expression is reused.
- **Mixing licenses in one bundle:** Dropping one `GPL-3.0` skill file into an `MIT` repository without review can create licensing conflicts for anyone who downloads the whole pack.

## See also

- [Repo baseline](repo-baseline.md) — The baseline files and conventions every owned repository should carry.
- [0013 — The public workspace is MIT licensed, documents included](../../decisions/0013-mit-license-for-the-public-workspace.md) — Why this workspace uses `MIT` for both code and documentation.
