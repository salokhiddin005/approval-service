# DESIGN.md

## Scope

This service owns only the approval workflow. Publications, scenarios, edits, users, and
workspaces live in other services; they're referenced here as opaque strings
(`sourceType`/`sourceId`, `reviewerUserIds`, `createdBy`/`decidedBy`/`X-User-Id`). This service
never resolves, validates against, or calls those other services — it just stores the
identifiers it's given and tracks a decision against them.

## Data model

- **`approval_requests`** — the request itself: `workspace_id`, `source_type`, `source_id`,
  `title`, `description`, `reviewer_user_ids` (JSON list), `status`, `created_by`/`created_at`,
  `decided_by`/`decided_at`/`decision_note`. IDs are UUID4 strings rather than a DB-native UUID
  type, and `status`/`source_type` are stored as plain `VARCHAR` (`native_enum=False`) rather
  than Postgres enum types — both choices keep the schema identical across Postgres and SQLite,
  which matters because tests run against SQLite while the shipped deployment runs Postgres.
- **`approval_events`** — one row per successful state change (`created`, `approved`,
  `rejected`, `cancelled`), with `actor_user_id`, `from_status`/`to_status`, and `note`. This is
  both the audit trail required by the spec ("every successful change must leave a trace of who
  changed what") and the integration seam for other services (see Events below).
- **`idempotency_keys`** — see Idempotency below.

## Workspace isolation

`workspace_id` is always taken from the URL path, never trusted from the request body. Every
repository query filters by it, and a request belonging to a different workspace is returned
as `404` (not `403`) so existence isn't leaked across tenants. As a second layer, the auth stub
rejects any request where the `X-Workspace-Id` header doesn't match the path's `workspace_id`.

## State machine & concurrency

`pending -> approved | rejected | cancelled`. All three are terminal — once reached, the spec
requires the request can never move to a different final state. This is enforced with a single
conditional update:

```sql
UPDATE approval_requests SET status = :new, ...
WHERE id = :id AND workspace_id = :ws AND status = 'pending'
```

If it affects zero rows, a follow-up `SELECT` distinguishes "doesn't exist / wrong workspace"
(`404`) from "already decided" (`409`). This pattern avoids needing `SELECT ... FOR UPDATE` row
locks, so the same code path is correct on both Postgres and SQLite under concurrent requests.

## Idempotency

Every `POST` (create, approve, reject, cancel) accepts an `Idempotency-Key` header. The key is
scoped by `(workspace_id, key, method, path)` so the same key string can't accidentally bleed
across workspaces or endpoints.

The request is hashed and a placeholder row is **reserved inside a SAVEPOINT** before any
business logic runs:

1. Try to insert a placeholder `idempotency_keys` row. Success → proceed with the normal
   create/decide logic, then fill in the row with the real response, all inside the same
   outer transaction.
2. Insert fails on the unique constraint → another request already claimed this key. Roll back
   to the savepoint (the connection stays usable) and re-read the row: same payload hash →
   replay its stored `(status, body)` verbatim; different hash → `409` (key reused for a
   different request).

Reserving the slot *before* doing the work — rather than checking-then-acting — is what makes
this safe under concurrent retries, not just sequential ones: a second request with the same
key can't slip past the check before the first one commits, because the unique constraint and
the SAVEPOINT make the race resolve at the database level. This is the standard reason
idempotency keys exist (network retries of a request whose response was lost), so it covers
create, approve, reject, and cancel uniformly rather than special-casing create.

## Events / future integration

`approval_events` rows are written in the same transaction as the state change they describe,
so they can never be missing or out of sync with `approval_requests`. They're not published
anywhere today, but the table is shaped as an outbox: a future worker can poll
`approval_events` (or a Postgres logical-replication/CDC stream off it) and publish to a
message broker without changing this service's write path. Event `type` values are namespaced
(`approval_request.created`, `.approved`, `.rejected`, `.cancelled`) to map directly onto
routing keys/topics later.

## Secret / PII safety

This service never receives tokens, signed URLs, or provider payloads — it only stores opaque
IDs and free-text title/description/reason fields supplied by the client, so there's nothing
provider-shaped to leak by construction. As defense in depth, the structured JSON logger
(`app/logging_config.py`) redacts a fixed set of secret-like key names before serializing any
log line, in case a future change starts threading headers or extra context into logs.

## Known trade-offs / things a real production version would change

- **Auth is a header-stub**, not a verified token. A real deployment would sit behind a
  gateway/service-mesh that authenticates the caller and sets these headers itself (or signs a
  JWT this service would verify).
- **Pagination is offset/limit**, not cursor-based — fine at this scale, but offset pagination
  degrades on very large result sets and isn't stable under concurrent inserts.
- **No real event bus** — the outbox table exists, but nothing drains it yet. Wiring it to
  Kafka/SQS/etc. is a follow-up, not a design dead-end.
- **No row-level locking** — the conditional-`UPDATE` pattern avoids it deliberately (portable
  across Postgres/SQLite), but it does mean a decide request can race with itself enough to
  return `409` instead of the replay in pathological timing without an `Idempotency-Key`; using
  the key is what gives the strict guarantee.
- **SQLite-in-tests vs Postgres-in-prod** is a deliberate simplicity/speed trade for this
  exercise. The schema is restricted to dialect-portable types specifically so this divergence
  doesn't hide bugs, and `docker-compose` exercises the real Postgres + Alembic path.
