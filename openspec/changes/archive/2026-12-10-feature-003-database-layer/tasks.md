# Tasks

## 1. Research model

- [x] 1.1 Add `app/models/base.py` with the declarative base and the constraint naming
      convention, and verify with `uv run python -c "from app.models.base import Base;
      print(sorted(Base.metadata.naming_convention)); print(sorted(Base.metadata.tables))"`
      that the five convention keys are set and that the import registers no table
- [x] 1.2 Add `app/models/research.py` with the six columns of `docs/MVP_0.1.md` §6, the
      primary key, the two check constraints and the timestamps, and verify with
      `uv run python -c "from app.models.research import Research; print([(c.name,
      str(c.type), c.nullable) for c in Research.__table__.columns])"` that the declared
      columns and types are listed and that no column is nullable
- [x] 1.3 Add `tests/test_models.py` covering the column set and types, the application-side
      identifier, the `created` status default, the UTC timestamps, the refresh of
      `updated_at`, the length of `title` and both non-empty check constraints, and verify
      that `uv run pytest tests/test_models.py` passes
- [x] 1.4 Compile the table for the PostgreSQL dialect and verify that the statement contains
      the UUID primary key, `VARCHAR(255)`, the two `TIMESTAMP WITH TIME ZONE` columns and
      both `CHECK (length(btrim(...)) > 0)` constraints, and that importing the model opens
      no connection

## 2. Engine and sessions

- [x] 2.1 Extend `app/core/database.py` with a lazily created, cached engine built from the
      configured connection string, and verify with
      `uv run python -c "from app.core.database import get_engine; a = get_engine();
      b = get_engine(); print(a is b, a.pool.__class__.__name__)"` that the same engine comes
      back twice and that it is pooled, without printing the connection string
- [x] 2.2 Add the session factory and the `get_session` dependency, which yields one session
      per request, rolls it back when an exception leaves the route and closes it in a
      `finally` block, and verify that the dependency is importable and used by no endpoint
      yet
- [x] 2.3 Add `tests/test_sessions.py` that points the dependency at an in-memory SQLite
      engine and covers the closed session, the rollback on error and the absence of a commit
      inside the dependency, and verify that `uv run pytest tests/test_sessions.py` passes
      and that no test opens a PostgreSQL connection
- [x] 2.4 Verify that the readiness probe still answers on its own: with a configured database
      `uv run python -c "from app.core.database import check_database; print(check_database('<url>'))"`
      reports `True` without going through the pooled engine, and with an empty URL it
      reports `False`

## 3. Migrations

- [x] 3.1 Add `alembic.ini` with the migration script location, the project root on the path
      and an empty `sqlalchemy.url`, and verify that `uv run alembic history` runs without a
      database and reports no revision yet
- [x] 3.2 Add `migrations/env.py` that takes the connection string from the settings, escapes
      it for the configuration, sets `target_metadata` to the model metadata and supports the
      offline and the online mode, and verify that `uv run alembic upgrade head --sql` prints
      SQL without connecting anywhere and without printing the connection string
- [x] 3.3 Add `migrations/script.py.mako` and the revision that creates the `research` table
      with the explicit constraint names and its `downgrade`, and verify that
      `uv run alembic history` lists one revision and `uv run alembic heads` reports a single
      head
- [x] 3.4 Add `tests/test_migrations.py` covering the single head, the linear revision chain,
      the offline SQL that creates the table with the six columns and both check
      constraints, and the `downgrade` that drops the table, and verify that
      `uv run pytest tests/test_migrations.py` passes
- [x] 3.5 Verify that the migration and the model agree: the offline SQL and the compiled
      metadata must name the same columns, types and check constraints, and the revision must
      be the same one the tests read

## 4. Documentation

- [x] 4.1 Update `README.md` with the migration command and the note that no endpoint uses the
      database yet, and verify that every command in the section runs as written
- [x] 4.2 Correct the statement in `AGENTS.md` §8 that the migration command arrives with the
      database layer, and verify that the documented command matches `README.md` and runs

## 5. Development database

- [x] 5.1 Run `uv run alembic upgrade head` against the database named by the local
      environment file and verify that `uv run alembic current` reports the head revision
- [x] 5.2 Verify the table from the database side — the six columns, the primary key and the
      two check constraints — with a query against the catalog tables, without printing the
      connection string
- [x] 5.3 Record the check in `docs/manual-testing-backlog.md` as `manual-002` and verify that
      its status matches what actually ran

## 6. Final checks

- [x] 6.1 Run `uv run ruff check .` and `uv run pytest` over the whole suite and verify that
      both are clean
- [x] 6.2 Run `openspec validate feature-003-database-layer --strict` and
      `openspec validate --specs --strict`, and verify that both report no problem
- [x] 6.3 Record the result of every check above in this file, together with the checks that
      were deferred to the manual testing backlog, and verify that no deferred check is
      missing from `docs/manual-testing-backlog.md`

## Verification

Run on 2026-12-10 on Windows 11 with uv 0.13.12 and CPython 3.13.18, against the Neon
database named by the local `.env`. The connection string was never printed.

| Command | Result |
|---|---|
| `uv run ruff check .` | `All checks passed!` |
| `uv run pytest` | `46 passed, 1 warning` — the warning is the Starlette `httpx2` deprecation, not a failure |
| `uv run python -c "..."` calling `get_engine()` twice | `True QueuePool postgresql+psycopg` — one cached pooled engine from the settings |
| `check_database(<configured>)` and `check_database("")` | `True` and `False` — the readiness probe still answers on its own engine |
| `uv run alembic upgrade head --sql` | offline SQL creates `research` with `id UUID`, `title VARCHAR(255)`, `task TEXT`, `status VARCHAR(30)`, two `TIMESTAMP WITH TIME ZONE` columns, `pk_research` and the two `ck_research_*_not_blank` checks |
| `uv run alembic history` | one revision, `<base> -> 20261210_0001 (head), Create the research table` |
| `uv run alembic heads` | `20261210_0001 (head)` — a single head |
| `uv run alembic upgrade head` | applied against the Neon database, exit code 0 |
| `uv run alembic current` | `20261210_0001 (head)` |
| catalog query over `information_schema.columns` and `pg_constraint` | six columns with the declared types and `NO` nullability; `pk_research`, `ck_research_title_not_blank`, `ck_research_task_not_blank` |
| `openspec validate feature-003-database-layer --strict` | `Change 'feature-003-database-layer' is valid` |
| `openspec validate --specs --strict` | `3 passed, 0 failed` |

`manual-002` in `docs/manual-testing-backlog.md` records the upgrade against the real
database and is marked `Passed`; no check of this change stays deferred.

## Workflow follow-up

- Archive the change after the review requirements of `docs/openspec-workflow.md` are
  satisfied.
- Verify the archived result and set the backlog row to `Done`.
