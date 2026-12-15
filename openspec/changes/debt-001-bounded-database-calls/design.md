# Design

## Context

See `proposal.md` — Why, for the incident and the gap. What exists today:

- `app/core/database.py` builds one engine per process with `pool_pre_ping=True` and a
  driver `connect_timeout` of 10 s. Nothing bounds what happens after the TCP connect:
  no `statement_timeout`, no pool-acquisition bound, no transaction bound.
- `app/api/errors.py` already maps `sqlalchemy.exc.OperationalError` to the published
  `503` / `service_unavailable` envelope. A connection refused or a failed login therefore
  behaves correctly; a query that hangs raises nothing at all, so no handler runs.
- The readiness probe is already bounded (`CONNECT_TIMEOUT_SECONDS`,
  `PROBE_STATEMENT_TIMEOUT_MS`, `PROBE_TIMEOUT_SECONDS`) and is not touched by this change.
- `tests/conftest.py` already passes psycopg startup options (`-c timezone=UTC`) through
  `connect_args` for the test engine, so the channel used below is proven in this codebase.

## Goals / Non-Goals

**Goals:**

- Every database statement issued while serving a request is cancelled by the server
  after a fixed time; the request then answers `503` with the published envelope.
- Acquiring a pooled connection is bounded the same way, so pool saturation cannot queue
  requests forever.
- The failure is visible in the server log (warning, with the exception) and invisible in
  the client answer (fixed sentence, no driver detail).

**Non-Goals** (beyond the proposal's out-of-scope list, at design level):

- No whole-request deadline and no transaction-level bound
  (`idle_in_transaction_session_timeout`): MVP 0.1 repositories run single statements per
  operation, so a per-statement bound plus a pool bound already caps the request.
- No retry, back-off or circuit breaker: the client of an MVP 0.1 service can retry.
- No change to the probe engine, the error envelope shape or any endpoint.

## Decisions

### D1 — Server-side `statement_timeout`, delivered as a startup option

The request engine is built with
`connect_args={"connect_timeout": 10, "options": "-c statement_timeout=5000"}` (value:
`REQUEST_STATEMENT_TIMEOUT_MS = 5000`).

Why this channel:

- The server itself cancels the statement, so the client connection is freed even when
  the pooler is the thing that stalls — the exact shape of the 2026-12-11 incident.
  Client-side deadlines cannot cancel a synchronous psycopg query.
- It covers every connection of the engine, including the `pool_pre_ping` round-trip, with
  no per-session bookkeeping.
- The suite already uses this exact channel (`-c timezone=UTC`), so no new mechanism is
  introduced.

Alternatives rejected:

- A SQLAlchemy `connect` event running `SET statement_timeout` per physical connection:
  more moving parts for the same effect, and equally dependent on pooler behaviour.
- A worker thread with a deadline, like the readiness probe: the probe may abandon a
  thread because it answers one boolean; per-request use would leak threads and
  connections under load, the very saturation we are guarding against.
- psycopg `options` in the DSN string: would edit the user-supplied connection string,
  which the `database-access` capability forbids.

### D2 — Pool acquisition gets `pool_timeout`

The request engine is built with `pool_timeout=10`
(`REQUEST_POOL_TIMEOUT_SECONDS = 10`). SQLAlchemy then raises
`sqlalchemy.exc.TimeoutError` instead of waiting the default 30 s. This is a backstop
against pool saturation, not the primary bound, so it is deliberately looser than the
statement bound. The existing `connect_timeout` of 10 s stays.

### D3 — Both timeout classes reach the 503 handler

- A cancelled statement arrives from psycopg as SQLSTATE `57014`
  (`QueryCanceled`), which SQLAlchemy surfaces as `OperationalError` — the existing
  `_database_error_handler` in `app/api/errors.py` already answers `503`. No new mapping is
  needed for it.
- The pool timeout raises `sqlalchemy.exc.TimeoutError`, which is *not* an
  `OperationalError`; today it would fall through to the `500` handler. The handler
  registration is extended so that class reaches the same `503` answer and the same
  warning log. The log keeps `exc_info` (the operator must see the real reason) while the
  answer keeps the fixed sentence.

### D4 — Constants, not settings

The two new bounds are module constants beside the existing probe constants in
`app/core/database.py`. No environment variable is added, so `.env.example`, the
settings class and `docs/MVP_0.1.md` §8 stay untouched — the smallest change that closes
the gap. If a future stage needs to tune them per environment, promoting a constant to a
setting is a backward-compatible addition.

### D5 — Test strategy against the disposable database

- The full-stack case uses a lock, not a clock: one session holds
  `LOCK TABLE research IN ACCESS EXCLUSIVE MODE` while a request reads the table through
  the production engine path. The request's statement blocks, the (temporarily small)
  `statement_timeout` cancels it, and the test asserts a `503` envelope with
  `service_unavailable` — the same observable behaviour as the incident, without
  pretending 5 s in a test. The test monkeypatches `REQUEST_STATEMENT_TIMEOUT_MS` to a
  small value before the engine is built and restores everything afterwards.
- The pool-timeout case is covered at the handler level: the test asserts that a
  `sqlalchemy.exc.TimeoutError` reaches the `503` / `service_unavailable` answer, which is
  the only behaviour this change adds for it.
- The healthy path is already covered by the existing CRUD suite, which must keep
  passing unchanged (the bound must not fire on normal queries).

## Risks / Trade-offs

- [The production endpoint is a transaction pooler; some poolers drop or do not track
  startup options like `statement_timeout`.] → The suite proves the mechanism against
  plain PostgreSQL; the production check is a release-gate smoke added to the manual
  testing backlog: through the deployed engine, confirm a deliberately slow statement is
  cancelled within the bound. If the pooler swallows the option, the fallback is D1's
  rejected alternative (a `connect` event running `SET statement_timeout`), a one-place
  change with no spec or contract impact.
- [5 s may cancel a legitimately slow query in a later stage.] → MVP 0.1 statements are
  single-row CRUD; the value is a constant and revisited when a real workload exists.
- [The lock-based test can wedge the suite if it does not release the lock.] → The lock
  lives inside a context manager that always rolls back; the test is marked and written
  so the lock is released even when the request under test fails.
- [Fail-fast 503 replaces a request that might have succeeded at 20 s.] → Accepted: an
  answer within a known bound is the contract; the client can retry.

## Migration Plan

Configuration-only change: no migration, no new setting, no contract change. Deploy with
the normal release procedure; rollback is `git revert` of the one commit and a rebuild.
The first release that carries the change should run the smoke check from the manual
testing backlog to confirm the pooler honours the option.
