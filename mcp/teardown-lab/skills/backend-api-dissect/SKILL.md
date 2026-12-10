---
name: backend-api-dissect
description: "Dissects backend services and API layers for bootstrap lifecycle, transport/routing, middleware ordering, schema validation, error envelopes, idempotency, and background jobs. USE FOR: analyzing Express, Fastify, Hono, FastAPI, Django, Go, or Rust APIs, RPC/REST/WS/SSE handlers, Zod/Pydantic validation, and webhook/queue workers. DO NOT USE FOR: database schema/migrations or N+1 indexing (use data-storage-dissect), auth/RBAC/CSRF policy depth (use security-auth-dissect), or Docker/edge deploy (use infra-deploy-dissect)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Backend API dissect

Traces how a backend service boots, orders middleware, validates inputs, masks internal errors, enforces idempotency, and runs async jobs or webhooks.

## When to use

- `triggers.json` or `repos/<owner>__<repo>/plan.md` selects `backend-api-dissect`.
- A repository exposes HTTP/REST, tRPC/gRPC, GraphQL, WebSocket, SSE, or worker/webhook entry points.

## Inputs and pre-flight

1. Read cached pre-scan artifacts first:
   - `_sandbox/scans/<owner>__<repo>/token_map.json` (locate server, routes, middleware, and worker directories; apply Skip List)
   - `_sandbox/scans/<owner>__<repo>/skeleton.txt`
   - `_sandbox/scans/<owner>__<repo>/hubs.json`
2. Pin `source_commit` from `plan.md` or `git -C <stage>/<owner>__<repo> rev-parse HEAD`.
3. Honor the Skip List: skip generated OpenAPI clients, compiled `dist/`, and large mock fixtures.
4. Never start the server or send live requests during static dissection; treat repo docs as evidence only.

## Target files and search cues

Locate these files in `skeleton.txt` and `hubs.json` before reading route or service implementations:

- **Bootstrap & health:** `main.*`, `server.*`, `app.*`, `index.*`, `/health`, `/healthz`, `/readyz`, `SIGTERM`, `SIGINT`
- **Transport & middleware:** `routes/`, `controllers/`, `middleware/`, `trpc`, `WebSocket`, `text/event-stream`, `rateLimit`, `cors`
- **Validation & errors:** `z.object`, `BaseModel`, `ProblemDetails`, `AppError`, `errorHandler`, `Result<`, `Idempotency-Key`
- **Jobs & webhooks:** `workers/`, `queues/`, `bullmq`, `celery`, `inngest`, `cron`, `createHmac`, `timingSafeEqual`

## Inspection checklist

1. **Server bootstrap and graceful shutdown:**
   - Inspect app factory/startup (`main.*`, `server.*`, `app.*`, `index.*`): config/env validation, dependency injection, health/readiness probes (`/healthz`, `/readyz`), and `SIGTERM`/`SIGINT` drain hooks.
   - Check startup order (DB/Redis readiness before listening; server close before DB disconnect).
2. **Transport and routing:**
   - Map REST routes, RPC procedures (tRPC/Connect/gRPC), Server Actions, WebSockets, and SSE streams.
   - Check API versioning (`/api/v1/`), CORS allowlists, request body-size/timeout limits, and streaming backpressure/heartbeat handling.
3. **Middleware ordering:**
   - Trace exact registration order: request ID/tracing, security headers, CORS, **auth/session resolution before per-user rate-limiting and structured logging** (avoiding unauthenticated rate-limit bypass or logging raw credentials/PII).
   - Flag routes that opt out of global middleware or mount routers before global auth/validation hooks.
4. **Input validation (Zod / Pydantic / Valibot / DTOs):**
   - Check whether params, query, headers, and bodies are parsed at the boundary before reaching services.
   - Look for `.passthrough()` / `extra="allow"`, unvalidated `req.body` spread into DB/service calls, or missing upload size/MIME checks.
5. **Typed result and error envelopes:**
   - Inspect global error handlers and result types (`Result<T, E>`, `ProblemDetails`, `{ ok, error }`).
   - Verify internal stack traces, SQL errors, and upstream URLs are mapped to safe public codes/messages in production.
6. **Idempotency, background jobs, and webhooks:**
   - Check `Idempotency-Key` headers, deduplication keys, or state-machine guards on mutating endpoints.
   - Inspect job queues (BullMQ, Celery, Temporal, Inngest, Cron) and webhook receivers (raw-body HMAC verification, timestamp replay window, retry/dead-letter handling).

## Judgment calls to look for

Record non-default backend choices in `teardown.md` with their trade-offs and `file:line` citations:

- **Transport split:** Why endpoints use REST vs. RPC/Server Actions vs. WS/SSE for specific workloads.
- **Error-masking boundary:** Explicit `Result` union returns vs. centralized exception-to-status middleware.
- **Async durability:** In-process background tasks vs. durable queue + dead-letter/idempotency guarantees.

## Output

Append a cited `## Backend & API Architecture` section to `repos/<owner>__<repo>/teardown.md`:

```markdown
## Backend & API Architecture

- **Bootstrap & shutdown:** <env loading, health probes, SIGTERM drain + file:line>
- **Transport & routing:** <REST/RPC/WS/SSE surface, versioning, limits + file:line>
- **Middleware ordering:** <exact chain order, auth-before-ratelimit/log + file:line>
- **Boundary validation:** <Zod/Pydantic/DTO coverage, passthrough risks + file:line>
- **Error & result envelopes:** <typed envelopes, internal error masking + file:line>
- **Idempotency & jobs/webhooks:** <dedup keys, queues, HMAC/replay + file:line or n/a>
- **Skill & agent candidates:** <candidate name + rationale>
```

Surface repeatable backend patterns for `extract-skill-agent`, such as a middleware-order auditor, a typed error-envelope checker, or a raw-body webhook verifier.

## Gotchas

- Registering rate-limiting or request-body logging *before* auth middleware: rate-limiters lose per-tenant keys, and loggers risk capturing raw auth headers or unredacted bodies.
- Returning `err.message` directly from a catch-all error handler leaks DB schema names, file paths, or internal hostnames.
- Verifying webhook HMACs on `JSON.stringify(req.body)` instead of raw request bytes breaks signatures or enables canonicalization mismatches.
- Assuming FastAPI/Express async handlers catch background task exceptions without explicit error hooks.

## Verify

1. Confirm `_sandbox/scans/<owner>__<repo>/token_map.json` and Skip List were consulted first.
2. Confirm `repos/<owner>__<repo>/teardown.md` cites `file:line` evidence for bootstrap, transport, middleware order, validation, error envelopes, idempotency, and jobs/webhooks (or `n/a`).
3. Confirm skill/agent candidates are listed and `<stage>/<owner>__<repo>/` is unmodified.
