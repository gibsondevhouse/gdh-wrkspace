---
title: Deterministic Miners and LLM Judges
kind: guide
status: current
created: 2026-12-10
updated: 2026-12-10
sources:
  - https://modelcontextprotocol.io/docs/getting-started/intro
  - https://tree-sitter.github.io/tree-sitter/
  - https://ollama.com/
  - https://git-scm.com/docs/git-show
tags: [ai-agents, mcp, ast, evaluation, code-analysis]
---

# Deterministic Miners and LLM Judges

A two-stage pattern for AI code-analysis tools: use fast, rule-based **deterministic miners** to find exact code locations, and use a **Large Language Model (LLM) judge** to explain why those patterns matter. Splitting finding from judging keeps costs low, prevents made-up citations, and turns raw search hits into useful engineering notes.

## Finding vs. Judging

When you build an AI tool that studies software repositories, it is tempting to ask an AI model to read every file from top to bottom. That approach is slow, expensive, and prone to error. Instead, separate the job into two distinct roles:

| Role | Tooling | Strengths | Limits |
|---|---|---|---|
| **Finder (Miner)** | **AST** (Abstract Syntax Tree, a structured map of code) parsers, **regex** (pattern-matching text search), and `git blame` (commit history per line) | Fast, cheap, repeatable, and **hallucination-free** — it never invents a file path or line number | Cannot understand *why* a pattern matters or summarize trade-offs |
| **Judge (LLM)** | A language model reading only the extracted code spans, tests, and commit messages | Understands intent, spots design trade-offs, and writes clear, reusable engineering cards | Slow on whole repos and can invent details if not pinned to real files |

If you skip the judge and ask a deterministic miner to write documentation on its own, you get hollow fill-in-the-blank templates (for example: *"Function `handleAuth` is called in 3 places"*). It tells you *what* exists, not *why* a developer wrote it that way or when you should copy it.

If you skip the miner and ask an LLM to search a whole codebase, you burn tokens reading boilerplate and risk the model guessing file paths from memory.

## How it works

The miner scans the repository first and hands a compact evidence bundle to the judge. After the judge writes a card, a deterministic verifier checks every cited file and commit against git before saving.

```text
+--------------------+     exact spans,      +-------------------+     draft card      +------------------------+
| Deterministic      |     tests & blame     | LLM Judge         |     with citations  | Citation Verifier      |
| Miner (AST/regex)  | --------------------> | (reads evidence)  | ------------------> | (git show commit:path) |
+--------------------+                       +-------------------+                     +------------------------+
                                                                                                    |
                                                                                         verified?  v
                                                                                         Save reusable card
```

### Three LLM Judge architectures

Once your miner extracts candidate code spans, you have three ways to run the LLM judge. Each fits a different workflow and budget.

#### 1. Host-Agent MCP Judging (zero API keys)

**Model Context Protocol (MCP)** is an open standard that lets an AI chat app call local tools. In this setup, an MCP server runs your deterministic miner and returns exact code spans, related tests, and commit history. The chat agent already talking to the user reads that evidence and writes the finished card back through a `judge_card` tool.

- **Pros:** Zero extra API keys or billing setup; reuses the chat subscription or model session you already have open; easy for a human to steer in conversation.
- **Cons:** Interactive rather than **headless** (running automatically without a user present); throughput depends on the chat host's turn speed.

#### 2. Local Model Judging (Ollama)

**Ollama** runs open-weight language models locally on your own machine and serves them over **localhost** (your computer's local network address, without sending data to the internet). A batch script feeds each mined bundle to the local model and collects structured cards.

- **Pros:** Works completely offline; zero cloud API bills; suitable for unattended batch runs and private codebases that cannot leave your machine.
- **Cons:** Requires local RAM/GPU capacity; smaller local models need tighter prompts and stricter output schemas to match frontier reasoning quality.

#### 3. Direct Cloud API Judging

A script calls a cloud LLM provider's API directly for every mined candidate, often running dozens of requests in parallel.

- **Pros:** Highest throughput and strongest reasoning for large-scale, headless **CI** (Continuous Integration, automated checks that run on every code change) pipelines.
- **Cons:** Requires managing, securing, and paying for separate API keys; costs scale directly with repository size and re-run frequency.

| Architecture | API Keys Needed | Offline / Private | Best For |
|---|---|---|---|
| **Host-Agent MCP** | None | Depends on host | Interactive study alongside a chat agent |
| **Local Model (Ollama)** | None | Yes | Batch judging on local hardware with no cloud bill |
| **Direct Cloud API** | Yes | No | High-throughput headless CI pipelines |

### Keeping the judge honest with citation verification

Even when an LLM reads real code, it can still misquote a line number or blend two files together. A deterministic **citation verifier** closes this gap before any card is saved:

1. **Pin the commit:** Record the exact git commit hash (`HEAD`) when the miner runs.
2. **Verify every file path:** Run `git show <commit>:<path>` to prove the cited file actually existed at that exact commit.
3. **Verify line spans and snippets:** Confirm that the cited start and end lines are within the file's length and that any quoted snippet appears in that range.
4. **Reject unverified cards:** If any citation fails, return the error to the judge (or drop the card) rather than saving ungrounded claims.

## How to do it well

- **Mine structure, not raw text:** Prefer AST queries (such as Tree-sitter) over loose regex whenever language syntax matters, so comments and strings do not trigger false matches.
- **Include context in the bundle:** Always pass the surrounding function, its unit tests, and the latest `git blame` commit message to the judge; code without tests or commit intent is hard to judge accurately.
- **Enforce structured output:** Require the judge to return a strict schema (title, problem solved, trade-offs, and exact `commit:path#Lstart-Lend` citations) so the verifier can check it automatically.
- **Never trust a citation on faith:** Run the `git show <commit>:<path>` check in code after the LLM responds, even if the model sounds confident.

## Worked example

Suppose you are building a pattern-harvesting CLI that scans a TypeScript web app for retry logic.

1. **Mine:** A Tree-sitter query finds three functions containing `while` loops with `setTimeout` backoff. For each match, the miner packs the function body, its matching `.test.ts` file, and the `git blame` summary into a JSON bundle.
2. **Judge (Host-Agent MCP):** You ask your chat agent to review the candidates. The agent calls the MCP server's `get_candidates` tool, reads the three bundles, spots that only one function handles jittered exponential backoff with a max-retry cap, and calls `judge_card` to submit a pattern card explaining why that implementation avoids thundering-herd retries.
3. **Verify:** Before writing the card to disk, the tool runs `git show a1b2c3d:src/net/retry.ts` and checks lines `14-42`. The lines match, so the card is saved as verified.

## Pitfalls

- **Asking the miner to write prose:** Template-based summaries look consistent at a glance but carry no engineering judgment. Always pair deterministic extraction with an LLM judge when you need *why*, not just *where*.
- **Unbounded context bundles:** Dumping entire 2,000-line files into the judge dilutes attention and inflates token cost. Extract the target symbol, its callers or tests, and the commit message.
- **Skipping the commit pin:** Citing `src/auth.ts#L10-L20` without a commit hash breaks as soon as the repository moves forward. Always pin citations to a commit SHA.

## See also

- [The system](the-system.md) — How rules, checks, and proof-of-done keep AI agent work reliable.
- [Rubric](rubric/rubric.md) — Scoring codebases and practices with cited evidence.
