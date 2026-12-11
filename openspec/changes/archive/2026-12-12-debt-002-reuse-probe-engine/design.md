# Design

## Context

See `proposal.md` — Why. Existing state: `app/core/database.py` builds a `NullPool` engine in
`_create_probe_engine` for every call of `check_database`, runs `SELECT 1` through it and
disposes it. `check_database` runs the attempt in a worker thread so that `timeout` can be
shorter than the driver's own `connect_timeout`, and the readiness route passes the URL from
the settings. The tests pass arbitrary URLs and a deadline of one second against a silent
socket.

## Goals / Non-Goals

**Goals**

- One probe engine per connection string for the life of the process.
- The probe deadline and the answer `True` / `False` unchanged.
- No connection held between probes and no worker thread left running after the deadline.

**Non-Goals**

- Request timeouts and the transaction bound (`debt-001-bounded-database-calls`).
- Reusing the engine of the request path for the probe.
- The readiness contract (`service-health` stays as published).

## Decisions

**Cache the probe engine by connection string, keep `NullPool`.**

`_probe_engine(database_url)` is `lru_cache`d. The cached object holds the dialect whose
initialisation is the expensive part; `NullPool` still closes the socket when the probe
returns, so no connection is kept between checks and a sleeping Neon compute is not pinned
open. *Alternative:* reuse `get_engine()` of the request path. Rejected — it reads the
settings itself, while `check_database` takes the URL as an argument (the tests and the
readiness route depend on that), and it keeps a real pool with pre-ping, which is the wrong
lifecycle for a probe.

**One cache and an explicit way to clear it.**

`clear_probe_engines()` calls `_probe_engine.cache_clear()`. The autouse fixture of the test
suite calls it next to `get_engine.cache_clear()`, so no test inherits an engine built by
another test and the cache cannot grow with the URLs of the suite. In the process the URL is
one value from the settings, so the cache holds one entry.

**Bound the post-connect work of the probe, not only the connect.**

The worker thread still enforces the deadline, because it must be able to end an attempt
before the driver's `connect_timeout`. Reuse alone does not stop a database that accepts the
connection and never answers the query from pinning the worker, so the probe session sets
`statement_timeout` to `PROBE_STATEMENT_TIMEOUT_MS` before running `SELECT 1`. The value stays
below `PROBE_TIMEOUT_SECONDS`, so the worker ends on its own shortly after the deadline instead
of living until the database recovers.

The timeout is set with a statement rather than as a startup parameter of the connection:
the Neon pooler rejects `statement_timeout` in the startup `options` package with
`unsupported startup parameter in options` (observed on 2026-12-12), so a connection that
carries it never opens at all. *Alternative:* drop the thread and rely on driver timeouts.
Rejected — the driver bounds the connection phase, not the query, and the existing deadline
test depends on a deadline shorter than `connect_timeout`.

## Risks / Trade-offs

- [A stale engine survives a change of `DATABASE_URL` inside one process] → the cache is keyed
  by the URL, and the settings are cached per process anyway; tests clear the cache explicitly.
- [`statement_timeout` applies to the dialect's catalog queries too] → it is set after the
  connection is open, so it covers `SELECT 1` and any later statement of the session, and the
  value is far above the normal latency of both (milliseconds).
- [The database rejects a startup parameter in one environment but not another] → no startup
  parameter is added: the timeout travels as a statement, which the pooler accepts.
- [A cached engine is shared by concurrent readiness calls] → SQLAlchemy engines are
  thread-safe, and `NullPool` hands out a separate connection per checkout.
- [The cache hides a broken URL after the first failure] → failures are not cached: a raising
  `create_engine` propagates each call and is answered `False` as before.

## Migration Plan

No data, configuration or API migration. The service can be rolled back by reverting the
commit; the probe returns to building an engine per call, with the same answers.

## Open Questions

None.
