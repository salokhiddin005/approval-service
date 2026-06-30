# approval-service

A backend service for approving/rejecting content before publication. It owns only the
approval workflow: a request references a `sourceType`/`sourceId` and `reviewerUserIds` that
belong to other services, passed in as opaque identifiers — this service never resolves or
calls out to them.

See [DESIGN.md](DESIGN.md) for the data model, isolation/idempotency/concurrency design, and
known trade-offs.

## Stack

Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL (Docker) / SQLite (local & tests).

## Running with Docker (recommended)

```bash
docker compose up --build
```

This builds the image, starts Postgres, runs `alembic upgrade head`, then starts the API on
`http://localhost:8000`. Override host ports if 8000/5432 are taken locally:

```bash
API_PORT=18000 DB_PORT=15432 docker compose up --build
```

Check it's alive:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready   # also checks DB connectivity
```

## Running locally without Docker

Requires Python 3.12+.

```bash
pip install -r requirements-dev.txt
export DATABASE_URL=sqlite:///./approval_service.db   # or a postgresql+psycopg2:// URL
python -m alembic upgrade head
uvicorn app.main:app --reload
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests run against a temporary SQLite database created per test session (no Docker required)
and reset their tables between tests.

## Auth

There is no real identity provider here — the spec asks for an auth *stub*. The caller is
expected to present three headers (in front of this service would sit a gateway that
authenticates the user and populates them):

| Header | Meaning |
|---|---|
| `X-Workspace-Id` | The workspace the caller is acting in. Must equal the `{workspace_id}` path segment, or the request is rejected (`403`) — this is what enforces tenant isolation at the edge, in addition to every DB query being scoped by workspace. |
| `X-User-Id` | The acting user's id. Required (`401` if missing). Recorded as `createdBy`/`decidedBy` and as the actor on every audit event. |
| `X-User-Actions` | Comma-separated permissions granted to the caller for this request, drawn from the table below. Missing a required action returns `403`. |

| Action | Needed for |
|---|---|
| `approval:read` | `GET` list / get |
| `approval:create` | `POST .../approval-requests` |
| `approval:decide` | `.../approve`, `.../reject` |
| `approval:cancel` | `.../cancel` |

Example:

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_1/approval-requests \
  -H "Content-Type: application/json" \
  -H "X-Workspace-Id: ws_1" \
  -H "X-User-Id: usr_1" \
  -H "X-User-Actions: approval:create,approval:read,approval:decide,approval:cancel" \
  -d '{
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_1", "usr_2"]
  }'
```

## API

```
GET  /health
GET  /ready

POST /api/v1/workspaces/{workspace_id}/approval-requests
GET  /api/v1/workspaces/{workspace_id}/approval-requests        ?status=&sourceType=&limit=&offset=
GET  /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}

POST /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve   { "comment": "..." }
POST /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/reject    { "reason": "..." }
POST /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/cancel    { "reason": "..." }
```

All POST endpoints accept an optional `Idempotency-Key` header — retrying the same request
(same workspace, endpoint, and body) with the same key replays the original response instead
of creating a duplicate or re-deciding an already-decided request. Reusing a key with a
different body returns `409`.

Interactive docs (Swagger UI) are available at `/docs` while the service is running.

Errors use a uniform envelope:

```json
{ "error": { "code": "conflict", "message": "approval request is already in a final state: approved" } }
```
