---
name: data-storage-dissect
description: "Dissects database schemas, migrations, transaction boundaries, query parameterization, indexing/N+1 patterns, and local-first sync logic from cached pre-scans. USE FOR: analyzing Drizzle, Prisma, SQLAlchemy, SQLite/FTS5, Mongoose, Dexie/IndexedDB, or Redis layers, migration safety, and conflict resolution. DO NOT USE FOR: HTTP route/middleware design (use backend-api-dissect) or native keychain/FS IPC (use desktop-mobile-shell-dissect)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Data and storage dissect

Audits persistence schemas, migration discipline, transaction boundaries, query safety, indexing, and local-first sync contracts without executing live database code.

## When to use

- `triggers.json` or `repos/<owner>__<repo>/plan.md` selects `data-storage-dissect`.
- A repository contains `drizzle/`, `prisma/`, `alembic/`, `migrations/`, SQLite/FTS5 setup, Mongoose models, Dexie/IndexedDB stores, or Redis/cache adapters.

## Inputs and pre-flight

1. Read cached pre-scan artifacts first:
   - `_sandbox/scans/<owner>__<repo>/token_map.json` (locate schema, migration, repository/DAO, and sync files; apply Skip List)
   - `_sandbox/scans/<owner>__<repo>/skeleton.txt`
   - `_sandbox/scans/<owner>__<repo>/hubs.json`
2. Pin `source_commit` from `plan.md` or `git -C <stage>/<owner>__<repo> rev-parse HEAD`.
3. Honor the Skip List: skip local `.sqlite`/`.db` binary fixtures, seed dumps, and generated Prisma/ORM client binaries.
4. Never run migrations or connect to databases during static dissection.

## Target files and search cues

Locate these files in `skeleton.txt` and `hubs.json` before reading repository/DAO code:

- **Schemas & migrations:** `drizzle/`, `prisma/schema.prisma`, `alembic/`, `migrations/`, `schema.*`, `FTS5`, `PRAGMA`, `Dexie`, `mongoose.Schema`
- **Transactions & safety:** `db.transaction`, `BEGIN`, `FOR UPDATE`, `sql.raw`, `queryRawUnsafe`, `$where`, `MATCH`
- **Indexing & sync:** `index(`, `@@index`, `CREATE INDEX`, `outbox`, `lastSyncedAt`, `hlc`, `Y.Doc`, `conflict`

## Inspection checklist

1. **Schema and migrations:**
   - Inspect ORM/DDL definitions (Drizzle, Prisma, SQLAlchemy, raw SQL, SQLite `FTS5` virtual tables, Mongoose, Dexie, Redis keyspaces).
   - Check migration workflow: forward-only vs. reversible, expand/contract discipline for destructive drops/renames, and whether `PRAGMA foreign_keys = ON` / `journal_mode = WAL` / `busy_timeout` are set for SQLite.
   - Check soft-delete (`deleted_at`), multi-tenant isolation keys (`tenant_id`/`org_id`), and cascade rules.
2. **Transaction boundaries:**
   - Trace multi-step writes (debit/credit, parent+children, outbox+entity) for explicit `db.transaction` / `BEGIN ... COMMIT` scopes.
   - Flag read-modify-write races lacking transactions, optimistic version columns, or `SELECT ... FOR UPDATE` / atomic conditional updates.
   - Check that external HTTP/LLM calls are not held inside open DB transactions.
3. **Query parameterization and injection safety:**
   - Search for string interpolation in SQL/Cypher/NoSQL (`sql.raw`, `f"SELECT ... {x}"`, `$where`, `queryRawUnsafe`, `FTS5` `MATCH` unescaped operators).
   - Verify dynamic `ORDER BY`, `LIMIT`, or filter column names use strict allowlist maps rather than user strings.
4. **N+1 queries and indexing:**
   - Look for queries inside `for`/`map`/`Promise.all` loops without batching (`WHERE id IN (...)`, DataLoader, eager joins).
   - Cross-check hot `WHERE`, `JOIN`, and `ORDER BY` predicates against declared indexes, composite index column order, and unique constraints.
5. **Local-first sync and conflict resolution:**
   - If using IndexedDB/Dexie, SQLite local replicas, CRDTs (Yjs, Automerge), or Electric/PowerSync/Zero: trace dirty-tracking, outbox queues, cursor/HLC watermarks, and conflict resolution rules (LWW, field-level merge, server-wins).

## Judgment calls to look for

Record non-default storage choices in `teardown.md` with their trade-offs and `file:line` citations:

- **ORM vs. raw SQL:** Where the team drops to raw SQL/FTS5 for performance or search semantics and how it guards parameterization.
- **Migration safety:** Expand/contract two-step migrations vs. lock-acquiring destructive alters.
- **Sync conflict policy:** Last-write-wins vs. field-level merge or CRDTs for offline edits.

## Output

Append a cited `## Data & Storage` section to `repos/<owner>__<repo>/teardown.md`:

```markdown
## Data & Storage

- **Schemas & migrations:** <engines, FTS5/Redis roles, PRAGMAs, migration discipline + file:line>
- **Transaction boundaries:** <multi-write atomicity, locking/versioning, race risks + file:line>
- **Query parameterization:** <raw-query audit, FTS5/dynamic-sort allowlists + file:line>
- **N+1 & indexing:** <loop-query hotspots, index coverage + file:line>
- **Local-first sync & conflicts:** <outbox, watermarks, conflict policy + file:line or n/a>
- **Skill & agent candidates:** <candidate name + rationale>
```

Surface repeatable persistence patterns for `extract-skill-agent`, such as an FTS5 query sanitizer, a migration-safety linter, or an N+1 loop reviewer.

## Gotchas

- Enabling SQLite `WAL` mode without setting `PRAGMA foreign_keys = ON` per connection: SQLite disables foreign keys by default on every new connection.
- Passing raw user search strings directly into SQLite `FTS5` `MATCH`: unquoted operators (`AND`, `OR`, `NEAR`, `*`, `-`) throw syntax errors at runtime unless sanitized or phrase-quoted.
- Assuming ORM `sql` template tags are always safe when `sql.raw(...)` is nested inside for dynamic table/column names.
- Reviewing schema files without checking generated SQL migrations: manual edits or missing indexes often appear only in migration `.sql` files.
- Ignoring connection-pool exhaustion from holding DB transactions open across external HTTP or LLM calls.
- Overlooking missing composite index column order (`(tenant_id, created_at)` vs `(created_at, tenant_id)`) on multi-tenant queries.

## Verify

1. Confirm `_sandbox/scans/<owner>__<repo>/token_map.json` and Skip List were consulted first.
2. Confirm `repos/<owner>__<repo>/teardown.md` cites `file:line` evidence for schema/migrations, transactions, parameterization, N+1/indexing, and local-first sync (or `n/a`).
3. Confirm skill/agent candidates are recorded and `<stage>/<owner>__<repo>/` is unmodified.
