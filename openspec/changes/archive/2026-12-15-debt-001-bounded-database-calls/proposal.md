# Proposal

## Why

Every database call made while serving a request is unbounded in time. The driver bounds
only the TCP connect (10 s); once a connection exists, a query may run forever and a pool
acquisition may wait forever. This was observed in production on 2026-12-11: while the
database was degraded, `GET /api/v1/research` was still unanswered after 20 seconds — the
request hung instead of failing, so the client and the readiness story both lost the
promise the error contract makes ("the database cannot be reached ⇒ `503`").
The unreachable-database case is already handled (`OperationalError` ⇒ `503`); the
stalled-database case is not, because it never raises anything.

## What Changes

- Every statement the request engine sends is bounded by a server-side
  `statement_timeout`, delivered as a transaction-local `SET LOCAL` at the start of each
  transaction — the production endpoint is a transaction-mode pooler and rejects the same
  setting passed as a startup option (verified 2026-12-15). A statement that exceeds the
  bound is cancelled by the server and the request fails.
- Acquiring a connection from the pool is bounded by a pool timeout; a request that
  cannot get a connection within the bound fails instead of queueing indefinitely.
- Both failure paths, together with the existing connect failure, answer the client with
  the published `503` / `service_unavailable` envelope and its fixed sentence, and log a
  warning on the server that carries no internals in the answer.
- The bounds are code-level constants of the database layer, next to the existing
  probe constants; no new environment variable is introduced.
- `docs/api-contract.md` is updated to say `503` covers a database that is unreachable
  **or does not answer within the time bound**.

Out of scope: retries, back-off or circuit breakers; an async database stack; bounding
whole transactions (`idle_in_transaction_session_timeout`); bounding the pre-ping and
connection handshake separately; any change to the readiness
probe (already bounded); background work (does not exist yet); new configuration
variables.

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `database-access`: a new requirement — every database call of a request is bounded in
  time, so a stalled database fails the request within a known limit instead of hanging.
  The existing requirements (connection string, session-per-request, rollback,
  migrations-only) are unchanged.
- `error-contract`: the requirement mapping status codes to stable codes gains one
  scenario — a database that accepts work but does not answer within the bound is the
  same `503` / `service_unavailable` answer as an unreachable database.

## Impact

- Affected layer: **db** (engine configuration in `app/core/database.py`), **api**
  (exception-to-503 mapping in `app/api/errors.py`), **docs** (`docs/api-contract.md`).
- No change to endpoints, schemas, migrations or the published envelope shape; the
  status code and sentence for an unavailable database are already published and stay.
- Tests: the suite gains cases that assert a stalled/timeout database call results in
  `503` within the bound; they use the disposable test database, as always.
- No new dependency: `statement_timeout` is native PostgreSQL, the pool timeout is native
  SQLAlchemy; both work with the existing synchronous psycopg 3 stack.
