# Repo X-Ray & Trick Library (`teardown-lab`)

> **Looking for technical specs or the build roadmap?**
> - [Developer & Architecture README (DEV_README.md)](DEV_README.md) — system layout, code modules, 9 MCP tool schemas, and CLI internals.
> - [Comprehensive Phased Build Plan](notes/mcp-harvester-build-plan.md) — Phase 1–5 shipped engine + Phase 6 (`gibstradamus`) roadmap.
> - [ADR 0004: Dual-Mode Judge, Trust & Plugin Packaging](decisions/0004-judge-trust-and-self-contained-plugin.md) — how judging, `git show` citation proof, licenses, and `./plugin` work.

## Run it from this checkout

```bash
uv sync
./bin/lab doctor --json
claude mcp add --scope user teardown-lab -- "$PWD/bin/lab-mcp"
```

`uv sync` builds `.venv` with Python 3.12 and the four dependencies. The server keeps its library in `~/.teardown-lab` unless `TEARDOWN_LAB_HOME` points at a workspace root. On a fresh clone `doctor` reports `workspace: false`; that is expected, because no library exists yet.

---

## What Is This?

Think of **teardown-lab** as a **local Repo X-Ray & Trick Library**.

When you see an open-source app that does something really well — smooth streaming chat, rock-solid login, clean error handling — you shouldn't have to read thousands of lines of code or risk running strangers' code on your computer just to learn their secret.

Instead, this tool **X-rays open-source repos safely without running any untrusted code** and turns their best engineering habits into **Two-Sided Cards** (each with a permanent `card-<12hex>` ID that never shifts when the repo updates):

- **The Front** is written in plain English for **you** (what problem it solves, what breaks without it, when to ask for it, and a one-sentence prompt you can paste straight into your AI coding assistant).
- **The Back** is written for **your AI agent** (the exact technical rules, real `git show` proof from >= 2 independent files or commits, and a check command to prove it worked).

---

## Example: What a Two-Sided Card Looks Like

### Front (For You)

**Card:** Stop streaming chat text from flickering (`card-a1b2c3d4e5f6`)

- **What it solves:** Keeps AI replies smooth as words stream in, instead of jumping, flashing, or resetting the scroll bar while you read.
- **What breaks without it:** Every new word re-renders the whole chat box, causing screen flicker, lost text selection, and jerky scrolling.
- **When to ask for it:** Anytime you are building a chat UI, live log viewer, or streaming AI response panel.
- **Copy-paste prompt for your agent:**
  > *"Use the 'Stop streaming chat text from flickering' card from my Trick Library when building this chat box, and run its check before you finish."*

### Back (For Your AI Agent)

- **Technical rules:**
  1. Buffer incoming token chunks on a `requestAnimationFrame` cadence (or ~16–32ms batch) instead of committing state on every raw SSE/WebSocket chunk.
  2. Memoize completed message bubbles by stable message ID so only the active streaming tail re-renders.
  3. Lock auto-scroll only when the user is already near the bottom; release immediately on upward wheel/touch input.
- **Proof (Rule Provenance):** Extracted from a verified open-source AI chat app's streaming renderer and its regression test added after a scroll-jump bug fix (verified at `source_commit` via `git show`).
- **Check command:** Run the component's render-count and scroll-stickiness test suite and confirm zero full-list re-renders during a simulated 50-chunk stream.

---

## Gold Shelf vs. Versioned Back-Archive

Every X-ray gives you two layers so your library stays clean **and** never forgets:

1. **The Gold Shelf (Your Top Picks):**
   After X-raying a repo, you get the **top 3–5 best pitches** in plain English. When you say **"keep"**, `keep_card` verifies the license and at least 2 independent `git show` citations, then saves it as a polished Two-Sided Card on your **Gold Shelf** (and optionally exports a `SKILL.md`).
2. **The Versioned Back-Archive (Full Memory):**
   Every X-ray stamps the repo's exact **commit + date (`xrayed_at`)** and stores detailed findings in a **Back-Archive** (`repos/<repo_slug>/archive/cards.jsonl`).
   - **Ask new questions months later:** Your agent can search the Back-Archive (`search_repo_archive`) without re-downloading or re-scanning anything.
   - **Ask "What's new since last time?":** Run `xray_repo_updates` to inspect only the changed files between `old_commit..new_commit` without a full re-mine.
   - **Dismiss noise:** Tell your agent to `dismiss_card` on any pitch you don't want so it stays out of future top pitches.

---

## How Cards Get Written (Dual-Mode Judge)

Deterministic code scanners are great at finding *where* a pattern lives without making things up, while an AI judge is needed to explain *why* it matters in plain English. You have two ways to judge cards:

1. **Host-Agent Mode (Zero Extra API Keys):** Your already-connected AI assistant calls `get_card` to read the real code & test excerpts, then saves the plain-English Front and technical Back via `judge_card`.
2. **Local Batch Mode (Ollama):** Run `lab judge <repo_slug>` (or `xray_repo` with `auto_judge_ollama=True`) to judge cards offline using a local Ollama model.

Either way, deterministic `git show` citation checks still verify every file path and line range so no AI can invent fake citations.

- **Learn more (plain-English guide):** [Deterministic Miners and LLM Judges](../../knowledge/ai-agents/deterministic-miners-and-llm-judges.md)

---

## Open-Source License Safety (Tiered Policy)

Not every public GitHub repo grants permission to reuse its patterns:

- **Permissive (`MIT`, `Apache-2.0`, `BSD-*`, `ISC`, `Unlicense`, `0BSD`):** Allowed onto the Gold Shelf with attribution metadata.
- **Copyleft (`AGPL-3.0`, `GPL-*`, `LGPL-*`, `MPL-2.0`):** Blocked if `allow_copyleft=False`. When `allow_copyleft=True`, `keep_card` emits an explicit copyleft warning, marks the card as blocked from public upstream graduation, and stamps `license` + `## License & Attribution` (with `source_repo` and `source_commit`) into exported `SKILL.md` files.
- **Blocked (`missing`, `unknown`, `Proprietary`, `"All rights reserved"`):** Refused at `keep_card` automatically.

- **Learn more (plain-English guide):** [Open-Source Licenses for Pattern Harvesting](../../knowledge/process/open-source-licenses-for-pattern-harvesting.md)

---

## The 9 Actions & Safety Split (MCP Plug)

Your AI tools connect to this library through a shared **MCP plug** (`./plugin`) that exposes **9 canonical tools** and **1 thin driver skill** (`teardown-harvester`), keeping the 21 internal dissect skills hidden from your chat context.

Read-only lookups run automatically (and **never** write files or download models when your library hasn't been built yet — if `pool.sqlite` doesn't exist, `search_library` cleanly tells you to run `xray_repo` or `lab pool rebuild` first). Anything that clones, scans, judges, dismisses, or saves **asks you first**:

| Action | Mode | Key Parameters | What It Does (Plain English) |
|---|---|---|---|
| `search_library` | **Auto (read-only)** | `query`, `top_k`, `scope`, `offset`, `compact` | Searches your **Gold Shelf** (or `archive`/`all`) by meaning or keyword. Strictly read-only; returns `pool_not_built` if no pool exists yet. |
| `search_repo_archive` | **Auto (read-only)** | `repo_slug`, `query`, `top_k`, `offset`, `compact` | Searches unpromoted **Back-Archive** findings for a specific repo. |
| `list_xrayed_repos` | **Auto (read-only)** | `filter` | Lists every X-rayed repo with its `source_commit`, `license`, `xrayed_at`, and card counts. |
| `get_card` | **Auto (read-only)** | `card_id`, `repo_slug` | Fetches a full Two-Sided Card plus its real `code_excerpt`, `test_excerpt`, citations, and license tier. |
| `dismiss_card` | **Ask-first** | `repo_slug`, `card_id` | Marks a pitched card as dismissed so it won't clutter future pitches. |
| `judge_card` | **Ask-first** | `repo_slug`, `card_id`, `title`, `what_it_solves`, `what_breaks_without_it`, `when_to_ask_for_it`, `ask_your_agent_prompt`, `technical_summary`, `implementation_rules`, `verify_command`, `verify_cases`, `judge_model` | Saves AI-judged plain-English Front and technical Back fields onto a card and updates the search index. |
| `xray_repo` | **Ask-first** | `repo_url_or_slug`, `max_pitches`, `stage`, `refresh`, `auto_judge_ollama` | Safely clones (hooks off) or refreshes a repo at `HEAD`, X-rays it without running untrusted code, rebuilds the search pool, and pitches the top cards. |
| `xray_repo_updates` | **Ask-first** | `repo_slug`, `max_pitches`, `since_commit`, `fetch_remote` | Diffs an already-X-rayed repo (`old_commit..new_commit`), persists new cards, updates the search pool, and pitches new tricks. |
| `keep_card` | **Ask-first** | `repo_slug`, `card_id`, `export_skill`, `allow_copyleft`, `allow_tainted` | Verifies license + `>= 2` independent `git show` citations, promotes the card to your **Gold Shelf**, and optionally exports a `SKILL.md`. |

---

## Copy-Paste Chat Examples

> **Important boundaries:**
> - **External repos stay 100% separate from your own projects.** Cloned open-source repos live in their own quarantined workspace and are never mixed into or run inside your own app folders.
> - **`gibstradamus` stays pure chat until Phase 6**, when it will plug into the exact same MCP plug as the tools below.

### Hermes Agent
```text
List the repos I've already X-rayed, then search my Gold Shelf for any card about keeping streaming chat smooth.
```

### Claude Code
```text
X-ray <owner/repo> safely without installing or running anything, inspect the top cards with get_card, judge them into plain English with judge_card, and wait for me to say which ones to keep.
```

### Antigravity
```text
Check my Back-Archive for <owner/repo> to see if it has any patterns for handling API rate limits, and if not, check what's new since my last X-ray.
```

### DeepSeek Harness
```text
Search my library for a Two-Sided Card on safe form validation, apply the Back rules to this component, and run its check command.
```

---

## Plain-English Glossary

- **MCP plug:** A standard "USB port" for AI assistants. Once plugged in, different AI tools (Hermes Agent, Claude Code, Antigravity, DeepSeek Harness, and later `gibstradamus`) can all use the same 9 library actions.
- **Content-addressed Card ID (`card-<12hex>`):** A permanent fingerprint for each trick based on its code signature, so keeping or referencing a card never breaks when a repo adds new commits.
- **Commit / Version stamp:** A permanent snapshot ID (`source_commit` + `xrayed_at` date) recording *which exact version* of a repo an X-ray came from.
- **Gold Shelf:** Your curated collection of kept Two-Sided Cards — only the top tricks you explicitly chose to save and that passed license + `git show` proof checks.
- **Back-Archive:** The deep, searchable drawer holding findings per X-rayed repo so you can ask new questions months later or compare `old_commit..new_commit` updates.
- **Meaning Search:** Searching by *what you're trying to solve* (for example, "stop chat flicker") rather than having to guess the exact code word a developer used.

---

## Current Status

### Built and tested on disk (Phases 1–5)
- **Safe local X-ray & Dual-Mode Judge (`core/` & `bin/lab`):** Tree-sitter + regex extraction, `card-<12hex>` IDs, `git show` citation verification, tiered license gates, and Dual-Mode Judging (`lab judge` / Ollama + MCP `judge_card`).
- **Hybrid Search Pool (`core/pool.py`):** Strictly read-only cold search (`pool_not_built` when unindexed), SQLite FTS5 + FastEmbed vector search (`BAAI/bge-small-en-v1.5`) with Reciprocal Rank Fusion and out-of-domain negative-query filtering.
- **9-Tool MCP Server & Scoped `./plugin`:** `bin/lab-mcp` (`core/mcp_server.py`) and self-contained wheel + `./plugin` package exposing 1 driver skill (`teardown-harvester`) and 0 internal agents.

### Next (Deferred / Opt-In)
- **Phase 6 (`gibstradamus`):** Opt-in Node stdio MCP bridge inside `gibstradamus` with tool-approval UI cards.

### Deeper Reading
- [Developer & Architecture README (DEV_README.md)](DEV_README.md)
- [Comprehensive Phased Build Plan](notes/mcp-harvester-build-plan.md)
- [ADR 0003: Two-Sided Cards & Versioned Back-Archive](decisions/0003-mcp-harvester-two-sided-cards-and-versioned-archive.md)
- [ADR 0004: Dual-Mode Judge, Trust & Plugin Packaging](decisions/0004-judge-trust-and-self-contained-plugin.md)
