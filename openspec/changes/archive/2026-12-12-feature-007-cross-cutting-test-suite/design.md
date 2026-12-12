# Design

## Context

See `proposal.md` — Why. The autouse `isolated_environment` fixture deletes every setting
variable for each test and clears the settings cache, and the existing tests never open a
database: the API tests replace the service, the repository and session tests use SQLite, and
the migration tests render SQL offline. `migrations/env.py` reads the connection string from
`get_settings().database_url`, so the migration path knows one URL source.

## Goals / Non-Goals

**Goals**

- One obvious way to run the suite, and a loud stop when the test database is absent.
- The test schema produced by the production migration path, not by `create_all`.
- A test client that speaks to the test database through the real router, service and
  repository.

**Non-Goals**

- Changing `app/` behavior, the API contract or the schema.
- Parallel test execution and per-worker databases.
- Measuring coverage or adding a coverage threshold.

## Decisions

**The gate is `pytest_configure`, not a fixture.**

`pytest_configure` raises `pytest.UsageError` when `TEST_DATABASE_URL` is missing or empty, so
the run stops before any test is collected and the message names the variable and the compose
command. A session fixture would also stop the run, but only after collection and with a
less clear exit. The gate never reads `DATABASE_URL`. *Alternative:* skip the database tests
when the variable is absent. Rejected — a skipped test run would look green while the contract
is unchecked, and the MVP forbids a silent fallback.

**Migrations run through Alembic with a temporary `DATABASE_URL`.**

`migrations/env.py` reads the settings, so the session fixture sets `DATABASE_URL` to the test
URL, clears the settings cache, upgrades to `head`, then restores the previous value and clears
the cache again. *Alternative:* teach `env.py` to accept a URL parameter. Rejected — it would
add a second configuration path to the production migration for the sake of tests. *Alternative:*
build the schema with `Base.metadata.create_all`. Rejected — the suite must prove the
migrations, and the MVP says the test schema comes from them.

**The application under test is configured by dependency overrides, not by the environment.**

The integration client overrides `get_settings` with `Settings(database_url=<test url>,
api_key=<test key>)` and `get_session` with sessions bound to the test engine. Requests
therefore hit the test database while the process environment keeps pointing wherever it
pointed before, so a mistake cannot silently send a request to production. *Alternative:* set
`DATABASE_URL` for the whole session. Rejected — it would also affect any code path that reads
the settings outside the overridden dependency.

**The research table is truncated before and after each test.**

`TRUNCATE TABLE research` keeps `alembic_version` and gives every test an empty table in both
directions, so file order and an earlier failure cannot leak state. *Alternative:* roll back a
transaction per test. Rejected — the repository commits inside the request, so a wrapping
transaction would not see those commits without restructuring production code.

**The container keeps its data in `tmpfs`.**

`docker/compose.test.yml` maps port `5433` (so a local `5432` does not clash), declares a
`pg_isready` health check, and stores the cluster in `tmpfs`, so `docker compose down` leaves
nothing behind. *Alternative:* a named volume. Rejected — stale data between runs is a source
of flaky failures, and the suite migrates from scratch every session anyway.

**Unit tests stay.**

The SQLite and fake-service tests remain: they are fast and they localize a failure to a layer.
They are not a database-free path, though — the gate and the truncation fixture apply to every
test, so even one unit test needs the test database. That is the deliberate price of the MVP
rule that a run without `TEST_DATABASE_URL` must not start. The integration suite adds
PostgreSQL behavior on top, it does not replace the unit level.

**The test sessions run in UTC.**

PostgreSQL renders a `timestamptz` in the time zone of the session, so the first run against a
local cluster answered `…Z` on a create and `…+03:00` on the read of the same record.
Production (Neon) and the container of `docker/compose.test.yml` run in UTC, and the published
contract shows the timestamps in UTC, so the test engine pins `timezone=UTC` through a
connection option. The suite then checks the documented form instead of inheriting the zone of
the host. *Alternative:* serialize every timestamp in UTC in the response schema. Rejected for
this change — it is an application change outside the test environment, and production already
answers in UTC.

## Risks / Trade-offs

- [No Docker daemon on the machine] → the gate stops the run with a message; the compose file
  is checked by a manual row in `docs/manual-testing-backlog.md` on a machine with Docker.
- [The suite and a developer share one test database] → the URL comes from the environment and
  the suite truncates; two concurrent runs would interfere, so the suite is documented as
  single-run.
- [Migrations leave the process settings cache warm with the test URL] → the fixture clears the
  cache after restoring the environment, and every test clears it again in
  `isolated_environment`.
- [The truncation fixture runs for unit tests too] → one statement per test against a local
  container is cheap, the run already requires the database, and it keeps isolation independent
  of which test touches the database.

## Migration Plan

No data or configuration migration. Rollback is a revert of the commit; the suite returns to
the previous database-free tests and the gate disappears.

## Open Questions

None.
