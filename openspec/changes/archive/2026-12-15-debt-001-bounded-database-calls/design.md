# Design

## Context

See `proposal.md` — Why, for the incident and the gap. What exists today:

- `app/core/database.py` builds one engine per process with `pool_pre_ping=True` and a
  driver `connect_timeout` of 10 s. Nothing bounds what happens after the TCP connect:
  no `statement_timeout`, no pool-acquisition bound, no transaction bound.
- The production connection string points at Neon's **transaction-mode pooler** (the
  `-pooler` host). That matters for the mechanism chosen below: the pooler rejects a
  `statement_timeout` passed as a startup option.
- `app/api/errors.py` already maps `sqlalchemy.exc.OperationalError` to the published
  `503` / `service_unavailable` envelope. A connection refused or a failed login therefore
  behaves correctly; a query that hangs raises nothing at all, so no handler runs.
- The readiness probe is already bounded (`CONNECT_TIMEOUT_SECONDS`,
  `PROBE_STATEMENT_TIMEOUT_MS`, `PROBE_TIMEOUT_SECONDS`) and is not touched by this change;
  it sets `statement_timeout` with SQL on its own short-lived connection.
- `tests/conftest.py` already passes psycopg startup options (`-c timezone=UTC`) through
  `connect_args` for the test engine — but that engine is the local PostgreSQL of the suite,
  which accepts what the production pooler refuses.

## Goals / Non-Goals

**Goals:**

- Every database statement issued while serving a request is cancelled by the server
  after a fixed time; the request then answers `503` with the published envelope.
- Acquiring a pooled connection is bounded the same way, so pool saturation cannot queue
  requests forever.
- The failure is visible in the server log (warning, with the exception) and invisible in
  the client answer (fixed sentence, no driver detail).
- The mechanism works through the transaction-mode pooler the production endpoint uses.

**Non-Goals** (beyond the proposal's out-of-scope list, at design level):

- No whole-request deadline and no transaction-level bound
  (`idle_in_transaction_session_timeout`): MVP 0.1 repositories run single statements per
  operation, so a per-statement bound plus a pool bound already caps the request.
- No retry, back-off or circuit breaker: the client of an MVP 0.1 service can retry.
- No change to the probe engine, the error envelope shape or any endpoint.

## Decisions

### D1 — Server-side `statement_timeout`, delivered as a transaction-local `SET LOCAL`

The request engine runs `SET LOCAL statement_timeout = '<REQUEST_STATEMENT_TIMEOUT_MS>ms'`
at the start of every transaction (a SQLAlchemy `after_begin` event on the engine), where
`REQUEST_STATEMENT_TIMEOUT_MS = 5000`.

Why this channel:

- **The production pooler refuses the startup option.** Verified on 2026-12-15 against the
  production database: connecting with
  `connect_args={"options": "-c statement_timeout=5000"}` fails with
  `ERROR: unsupported startup parameter in options: statement_timeout. Please use unpooled
  connection or remove this parameter from the startup package`. Every request-engine
  connection would fail while the local PostgreSQL of the suite accepts `options` and stays
  green — a false green on a change whose whole point is the production database.
- **Server-side cancellation.** The server cancels the statement when the bound elapses,
  which frees the connection even when the pooler stalls — the shape of the 2026-12-11
  incident. Client-side deadlines cannot cancel a synchronous psycopg query.
- **Transaction-local scope is safe with transaction pooling.** `SET LOCAL` ends with the
  transaction and cannot leak to the next client sharing the same server connection.
  Verified through the production pooler on 2026-12-15: inside the transaction
  `SHOW statement_timeout` returned `200ms` for a test value, after the transaction it was
  back to `0`, and a stalled statement raised `OperationalError` with SQLSTATE `57014`
  (`QueryCanceled`) — the class the existing `503` handler already maps.
- **Same idea as the probe**, which sets `statement_timeout` with SQL on its NullPool
  connection; here it is scoped per transaction instead of per connection.

Trade-off: a statement-scoped setting does not cover what happens before the transaction
begins — connection establishment (bounded by `connect_timeout`, 10 s) and the
`pool_pre_ping` round-trip. A pooler that accepts the TCP connection and then never answers
the pre-ping remains bounded only by the OS TCP settings, as today; that is not the
2026-12-11 incident (statements blocked after connect) and is recorded under Risks as a
known limit.

Alternatives rejected:

- **Startup `options` in `connect_args`** — rejected outright by the production pooler
  (verified above).
- **`SET statement_timeout` once per physical connection in a `connect` event** — session
  scope: under transaction pooling it outlives the transaction on a shared server
  connection and leaks into other clients' work.
- **`ALTER ROLE` / `ALTER DATABASE ... SET statement_timeout`** — works through the pooler
  but lives on the server outside the repository and the configuration; it would be an
  undocumented deployment step repeated per environment (a candidate for `ops-003` if a
  server-wide default is wanted later).
- **A worker thread with a deadline, like the readiness probe** — the probe may abandon a
  thread because it answers one boolean; per-request use would leak threads and
  connections under load, the very saturation we are guarding against.
- **psycopg `options` in the DSN string** — would edit the user-supplied connection
  string, which the `database-access` capability forbids, and the pooler rejects it anyway.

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
  needed for it; the pooler path was verified to produce exactly this class.
- The pool timeout raises `sqlalchemy.exc.TimeoutError`, which is *not* an
  `OperationalError`; today it would fall through to the `500` handler. The handler
  registration is extended so that class reaches the same `503` answer and the same
  warning log (imported under an alias so it does not shadow the builtin `TimeoutError`).
  The log keeps `exc_info` (the operator must see the real reason) while the answer keeps
  the fixed sentence.

### D4 — Constants, not settings

The two new bounds are module constants beside the existing probe constants in
`app/core/database.py`. No environment variable is added, so `.env.example`, the
settings class and `docs/MVP_0.1.md` §8 stay untouched — the smallest change that closes
the gap. If a future stage needs to tune them per environment, promoting a constant to a
setting is a backward-compatible addition.

### D5 — Test strategy against the disposable database

- **The full-stack case uses a lock, not a clock**: one session of the test engine holds
  `LOCK TABLE research IN ACCESS EXCLUSIVE MODE` while a request reads the table through the
  production engine path. The request deliberately does **not** use the `database_client`
  fixture, which overrides `get_session` with conftest's `test_engine` (an engine without
  the production bounds): it overrides only `get_settings` to point at
  `TEST_DATABASE_URL`, so the real `get_session` → `get_engine()` builds the engine against
  the test database. The constant is monkeypatched to a small value before the engine is
  built (`get_engine.cache_clear()`), and the lock lives in a context manager that always
  rolls back. The test asserts a `503` envelope with `service_unavailable`, within a few
  seconds.
- **The per-transaction scoping is asserted directly**: inside a fresh transaction through
  `get_engine()` the server reports the configured bound (PostgreSQL normalizes `5000ms` to
  `5s`), and after the transaction `SHOW statement_timeout` is back to `0` — the property
  that makes the mechanism safe with pooling.
- **The pool-timeout case is covered at two levels**: the handler test asserts that a
  `sqlalchemy.exc.TimeoutError` reaches the `503` / `service_unavailable` answer, and the
  engine test asserts that the built engine actually carries the pool timeout (an existing
  passing suite alone would not prove that).
- **The healthy path** is covered by the existing CRUD suite, which keeps passing
  unchanged (the bound must not fire on normal queries).

## Risks / Trade-offs

- [The production endpoint is a transaction pooler, and client-side mechanisms behave
  differently there.] → Startup `options` are rejected by the Neon pooler (verified
  2026-12-15), so the bound is a transaction-local `SET LOCAL`; that path was verified
  through the pooler as well (inside the transaction 200ms, back to 0 after it, stalled
  statement → `OperationalError` 57014). The release-gate manual check still confirms a
  deliberately slow statement is cancelled on the deployed service.
- [Work that happens before the transaction begins is not covered by the statement bound:
  TCP connect and the `pool_pre_ping` round-trip.] → Both are outside the bound, as they
  are today; a pooler that accepts the connection and then stalls the pre-ping would hang
  the request. Accepted for this change and recorded; it is a different failure mode from
  the 2026-12-11 incident.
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
testing backlog to confirm a stalled statement is cancelled within the bound on the
deployed service.
