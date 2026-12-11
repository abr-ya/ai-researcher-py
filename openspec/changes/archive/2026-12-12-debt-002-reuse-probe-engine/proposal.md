# Proposal

## Why

The readiness probe builds a fresh SQLAlchemy engine on every call, so every health check pays
the PostgreSQL dialect initialisation — three catalog queries on first connect — instead of a
single round trip. Measured against the development database on 2026-12-11, a probe through a
new engine took 2.3–2.9 s while a raw connection answered in 1.3 s, and the probe deadline is
5 s: a waking database can push a healthy service into `503` for no reason. The same design
also means the engine object, its dialect and its connection work are thrown away after every
check.

## What Changes

- Keep one probe engine per connection string for the life of the process instead of building
  one per call, and stop disposing it after a single use. The engine keeps `NullPool`, so no
  connection is held between probes: only the dialect initialisation is reused.
- Keep the deadline over the whole attempt, the empty-URL answer and the return value of
  `check_database` unchanged.
- Add a test that proves repeated probes of the same connection string do not build a new
  engine, next to the existing deadline test.

**Out of scope**: request timeouts and the transaction bound (`debt-001-bounded-database-calls`);
readiness response bodies, status codes and the probe deadline; the isolated test database
(`feature-007`); moving the probe off SQLAlchemy or off psycopg.

**Affected layers**: `db`.

## Capabilities

### New Capabilities

None. The change is internal: the readiness endpoint keeps its paths, status codes and bodies.

### Modified Capabilities

None. `service-health` describes observable behavior — `200` ready, `503` not ready — and this
change does not alter it. The `.openspec.yaml` of this change sets `skip_specs: true` for that
reason; no requirement is invented to satisfy validation.

## Impact

- `app/core/database.py`: the probe engine becomes cached; `check_database` keeps its signature
  and semantics.
- `tests/test_database.py` and `tests/conftest.py`: a test of engine reuse and cache isolation
  between tests.
- No API change, no dependency change, no migration, no change to the readiness contract.
