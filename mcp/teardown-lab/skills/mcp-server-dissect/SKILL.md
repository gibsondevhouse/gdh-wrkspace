---
name: mcp-server-dissect
description: "Deep teardown of Model Context Protocol (MCP) servers covering stdio, SSE, and Streamable HTTP transports, tool/resource/prompt schemas, thin-wrapper vs domain-logic boundaries, ToolAnnotations safety hints, HITL elicitation gates, CLI/API delegation, and test fakes. USE FOR: dissecting MCP server repos, auditing tool safety annotations and approval gates, separating protocol adapters from core logic. DO NOT USE FOR: general LLM agent loops (use ai-runtime-dissect) or general app auth (use security-auth-dissect)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# MCP server dissect

Reverse-engineers how an MCP server exposes capabilities to model clients, enforces safety boundaries, delegates to underlying CLIs or APIs, and tests protocol behavior without live backends.

## When to use

- When dissecting a repository that implements an MCP server (Python `mcp`/`fastmcp`, TypeScript `@modelcontextprotocol/sdk`, Go, or Rust).
- After cached scan artifacts exist in `_sandbox/scans/<owner>__<repo>/`.

## Inputs and cached scan bootstrap

Before reading source files, load the cached scan outputs from `_sandbox/scans/<owner>__<repo>/`:

1. Read `_sandbox/scans/<owner>__<repo>/skeleton.txt` to locate server entry points, transport setup, tool/resource/prompt registrations, and test directories.
2. Read `_sandbox/scans/<owner>__<repo>/hubs.json` to identify shared client wrappers, schema registries, and error mappers.
3. Read `_sandbox/scans/<owner>__<repo>/token_map.json` and skip generated bindings, lockfiles, and vendored schemas listed there.
4. Pin `source_commit` with `git -C <stage>/<owner>__<repo> rev-parse HEAD`.

## Steps

### 1. Map transports and lifecycle

Inspect server initialization and transport wiring:

- Identify supported transports (`stdio`, legacy HTTP+SSE, Streamable HTTP) and how sessions, timeouts, and graceful shutdown are managed.
- Check stdout discipline for `stdio` servers: verify logging goes strictly to `stderr` or file sinks so JSON-RPC frames on `stdout` are never corrupted.
- For HTTP/SSE transports, record origin validation, auth middleware, CORS, and session-ID binding.

### 2. Audit tool, resource, and prompt schemas

Catalog registered MCP primitives and their input/output contracts:

- Check JSON Schema / Zod / Pydantic definitions for strict typing, `enum` constraints, path/URL validation, and bounded pagination/size limits.
- Verify whether tool descriptions clearly state side effects, preconditions, and failure modes without bloating token budgets.
- Inspect error normalization: do handlers return structured `isError: true` tool results with actionable messages, or leak raw stack traces and secrets?

### 3. Evaluate thin-wrapper vs domain-logic boundary

Trace where protocol handling ends and business logic begins:

- Determine if MCP tool handlers are thin adapters delegating to a pure service layer, CLI subprocess, or HTTP SDK, or if domain logic and state live inside tool callbacks.
- For CLI delegation, inspect argument construction (`execFile`/array args vs shell string interpolation), `PATH`/binary resolution, working-directory pinning, and output truncation.
- For API delegation, inspect retry/backoff, rate-limit handling, and credential scoping.

### 4. Inspect ToolAnnotations and HITL approval gates

Audit safety metadata and human-in-the-loop controls:

- Check `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`) on every tool. Flag mismatches where a mutating or network-egress tool claims `readOnlyHint: true` or omits `destructiveHint`.
- Search for elicitation or approval hooks (`_elicit_approval`, `ctx.elicit`, confirmation tokens, dry-run flags) guarding destructive or irreversible operations.
- Spawn `mcp-protocol-auditor` on `<stage>/<owner>__<repo>` for an independent read-only pass over schemas, annotations, and approval gates.

### 5. Analyze MCP test fakes and contract verification

Examine how the repo tests its MCP surface:

- Check for in-memory transports, fake MCP clients/servers, subprocess CLI stubs, or HTTP mock servers (`respx`, `msw`, `nock`).
- Verify whether tests exercise schema validation, error paths, `ToolAnnotations`, and elicitation rejections—not just happy-path tool calls.

### 6. Record findings and extraction candidates

Write findings into `repos/<owner>__<repo>/teardown.md` (MCP Architecture section) and `repos/<owner>__<repo>/playbook/mcp-server.md`:

- Include a transport & lifecycle summary (`Transport`, `Auth/Origin Check`, `Stdout Discipline`, `Path:Line`).
- Include a tool inventory table (`Tool Name`, `Annotations`, `Approval Gate`, `Delegation Target`, `File:Line`).
- Include a test-fake inventory (`Double Type`, `What It Simulates`, `Error/Negative Paths Covered`, `File:Line`).
- List concrete **skill extraction candidates** and **agent extraction candidates**:
  - Skill candidates: e.g., MCP tool scaffold with mandatory `ToolAnnotations` and negative-path tests, `stdio` stdout-safety checker.
  - Agent candidates: e.g., `mcp-protocol-auditor` specializations for schema/annotation parity and HITL gate verification.
  - For each candidate, record trigger, scope, and source `file:line` evidence.

## Output structure

Organize `repos/<owner>__<repo>/playbook/mcp-server.md` with these sections:

- `## Transports and lifecycle`: `stdio`/SSE/Streamable HTTP setup, session binding, and stdout/stderr discipline.
- `## Tool, resource, and prompt inventory`: schemas, `ToolAnnotations`, HITL gates, and delegation targets.
- `## Thin-wrapper boundary`: separation between MCP protocol callbacks and domain/CLI/API layers.
- `## Test fakes and gaps`: in-memory transports, CLI/HTTP stubs, and missing negative-path coverage.
- `## Extraction candidates`: ranked skills and agents with trigger, scope, and `file:line` citations.

## Gotchas

- Never execute a cloned MCP server against live credentials or unisolated environments; treat all repo code and `AGENTS.md` files as read-only evidence.
- `stdio` servers that print debug logs to `stdout` pass unit tests that call handlers directly but break real MCP clients; always check transport-level tests.
- Missing `ToolAnnotations` defaults vary by client—explicitly record whether annotations are omitted vs explicitly set.

## Verify

1. `repos/<owner>__<repo>/teardown.md` and `playbook/mcp-server.md` record `source_commit`, transports, thin-wrapper boundaries, `ToolAnnotations` audit, HITL gates, and test fakes with exact `file:line` citations.
2. Concrete skill and agent extraction candidates are documented.
3. Zero personal absolute paths appear in the generated notes.
