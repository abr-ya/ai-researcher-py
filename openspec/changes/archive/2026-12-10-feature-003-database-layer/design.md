# Design

## Context

`feature-002` left the service startable and able to answer whether the database accepts a
connection, but with no way to keep data: `app/core/database.py` holds only the readiness
probe with its own short-lived engine, `app/models/` is an empty package and Alembic is
declared in `pyproject.toml` but not configured. `docs/MVP_0.1.md` §6 fixes the `Research`
entity and §10 fixes the access rules — synchronous SQLAlchemy with psycopg 3, sessions
through FastAPI dependencies, schema changes only through migrations.

Two environment facts shape the design. The development database is Neon and the test
database does not exist yet — it arrives with `feature-007` — so the automated suite of this
change must prove what it can without a PostgreSQL server. Docker is not installed on the
development machine, so a container cannot stand in for it either. The real upgrade is
therefore a manual check against Neon, recorded next to the change.

## Goals / Non-Goals

**Goals**

- The `Research` table as `docs/MVP_0.1.md` §6 declares it, expressed once in a model.
- One way to reach the database from a request, with the session always closed.
- A migration path that can build the schema of a fresh database from nothing, with no
  secret in a tracked file.
- A suite that stays green without a database server.

**Non-Goals**

- The repository, service and API layers, and the `/api/v1` router — `feature-004`.
- Statuses other than `created` — they arrive with `feature-004`/MVP 0.4.
- The isolated test database and the migration fixture — `feature-007`.
- Asynchronous SQLAlchemy — excluded by `docs/MVP_0.1.md` §10 and by `AGENTS.md` §2.

## Decisions

**The model owns the table, and the base owns the naming convention.**

`app/models/base.py` defines `Base` over `DeclarativeBase` with a constraint naming
convention (`pk_`, `ck_`, `uq_`, `ix_`, `fk_`). `app/models/research.py` declares
`Research` with `__tablename__ = "research"`.
*Alternative:* let PostgreSQL generate constraint names. Rejected — a migration that has to
drop or alter a constraint would address a name the database invented, and the name differs
between a fresh database and one created by an older migration.

**The identifier is a UUID assigned by the application.**

`id` is `Uuid` with `primary_key=True` and `default=uuid.uuid4`, so the value exists before
the record reaches the database and needs no server-side function.
*Alternative:* a server default such as `gen_random_uuid()`. Rejected — `docs/MVP_0.1.md` §6
requires the identifier to be generated on the application side, and a server default would
also tie the schema to the PostgreSQL version.

**`status` is a `VARCHAR(30)` with a Python-side default of `created`, and no check
constraint.**

The column stores the status as text and the model supplies `created` for a new record.
`docs/MVP_0.1.md` §6 declares four more statuses for MVP 0.4.
*Alternative:* a PostgreSQL enum type or a `CHECK` list of allowed values. Rejected — every
new status would then need a migration that changes the type or the constraint, and the
value is validated by the request schema once the API exists. The set of statuses is not a
database concern at this stage.

**`updated_at` is refreshed by the model, not by a trigger.**

`created_at` and `updated_at` are `DateTime(timezone=True)` with a Python default of the
current UTC time, and `updated_at` adds `onupdate` with the same callable. Both values are
therefore visible in the model and deterministic in a test.
*Alternative:* a `BEFORE UPDATE` trigger in the database. Rejected — the trigger is invisible
from the model, has to be maintained by every migration that touches the table, and nothing
in this stage writes outside the service layer.

**Non-empty `title` and `task` are enforced by check constraints.**

`CHECK (length(btrim(title)) > 0)` and the same for `task`, next to `VARCHAR(255)` on the
title. A whitespace-only value counts as empty.
*Alternative:* enforce the rule only in the request schema. Rejected — `docs/MVP_0.1.md` §6
states the rule for the entity, not for one endpoint, and the database is the last place
where a second writer cannot bypass it. The request schema repeats the rule with a readable
`422` in `feature-004`.

**One engine per process, created lazily from the settings.**

`get_engine()` builds the engine on first use and caches it, with `pool_pre_ping=True` and a
`connect_timeout` of ten seconds to survive a cold Neon database, and the default pooled
connection class.
*Alternative:* reuse the probe's `NullPool` engine for requests. Rejected — every request
would open a new connection, and the probe's engine is built to be disposed, not to serve
traffic.
*Alternative:* build the engine at import time. Rejected — importing `app.main` would then
require a valid URL, and the settings must stay overridable in a test.

**The readiness probe keeps its own short-lived engine.**

`check_database` stays exactly as `feature-002` wrote it, with `NullPool` and a hard
deadline. It answers a question the pooled engine cannot answer: whether the database is
reachable right now, without borrowing a connection that a request may be waiting for.

**A session per request, with the boundary outside the transport layer.**

`get_session()` asks the session factory for a session, yields it, rolls it back when an
exception leaves the route and closes it in a `finally` block. It does not commit.
*Alternative:* commit in the dependency. Rejected — the transaction boundary belongs to the
service operation that owns the change; committing on the way out of a route would also
commit a half-finished operation whose second step failed after the first one succeeded.

**Alembic takes the URL from the settings, never from `alembic.ini`.**

`migrations/env.py` reads `get_settings().database_url`, escapes `%` and sets
`sqlalchemy.url` on the Alembic configuration; `target_metadata` is `Base.metadata` and both
the offline and the online mode use the same URL. `alembic.ini` ships with an empty
`sqlalchemy.url` and a comment saying why.
*Alternative:* a real URL in `alembic.ini`. Rejected — the file is tracked, and a connection
string in it would be a committed secret. `AGENTS.md` §7 forbids exactly that.

**The first migration is written by hand.**

`migrations/versions/<rev>_create_research_table.py` calls `op.create_table` with the
columns, the primary key and the two check constraints named explicitly, and `downgrade`
drops the table.
*Alternative:* `alembic revision --autogenerate`. Rejected — autogeneration needs a live
database to compare against, and dictating the constraints by hand keeps them readable in the
migration instead of inferred.

**The suite proves the schema without a database server.**

Model tests read `Base.metadata` and compile the table DDL with the PostgreSQL dialect; the
session tests run the dependency against an in-memory SQLite engine and observe closing and
rolling back; the migration tests build the revision chain and generate the offline SQL.
*Alternative:* start a container for the suite. Rejected — that is the test-database gate of
`feature-007`; this change must not invent a second way to reach a database in tests.

## Risks / Trade-offs

- **The migration and the model can drift and still pass the suite.** The offline SQL test
  compares the generated statements with the metadata, and the real check is the manual
  upgrade against Neon recorded as `manual-002`. Until `feature-007` lands a database-backed
  suite, drift remains possible in what the tests can see.
- **A cold Neon database can outlast a request's connect timeout.** The engine waits ten
  seconds and pre-pings a pooled connection, so the first request after an idle period may
  be slow but should not fail; the readiness probe keeps its stricter deadline.
- **The session test runs against SQLite.** It proves the lifecycle, not PostgreSQL
  semantics; the PostgreSQL-specific parts — the UUID type, `btrim` in a check constraint —
  are covered by compiling the DDL for the real dialect instead.
- **`downgrade` drops the table and all of its rows.** Acceptable for a development database
  with no data yet; the revision is not meant to be downgraded once the service stores
  research.
- **`btrim` and the `UUID` type are PostgreSQL-specific.** Deliberate: PostgreSQL is the only
  target database of the project, and a portable schema is not a goal.
