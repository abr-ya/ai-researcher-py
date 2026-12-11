# Tasks

## 1. Reuse the probe engine

- [x] 1.1 In `app/core/database.py`, cache the probe engine per connection string (keeping
      `NullPool`) and stop disposing it after a single probe; keep the `check_database`
      signature, the deadline and the `True` / `False` answer, and verify with a short
      `.venv/bin/python` snippet that two probes of the same URL build one engine
- [x] 1.2 Add `clear_probe_engines()` and call it from the autouse fixture of
      `tests/conftest.py` next to the other cache clears, and verify that a test which builds
      a probe engine leaves no cached engine behind for the next test

## 2. Bound the probe attempt

- [x] 2.1 Give the probe session a `statement_timeout` below `PROBE_TIMEOUT_SECONDS`, set with
      a statement after the connection because the Neon pooler rejects a startup `options`
      parameter, so a database that answers the connection and then stalls releases the worker
      shortly after the deadline; verify the statement is sent and that the deadline test still
      passes

## 3. Tests

- [x] 3.1 Add a test that repeated probes of one URL build one engine, a different URL builds
      another, an empty URL builds none, and the disposed engine is never disposed by a probe;
      verify that `uv run pytest tests/test_database.py` passes
- [x] 3.2 Keep the existing deadline test green and verify that the suite still never opens a
      connection to a configured database (`uv run pytest` without `DATABASE_URL`)

## 4. Final checks

- [x] 4.1 Run `uv run ruff check .`, `uv run pytest`, `openspec validate
      debt-002-reuse-probe-engine --strict` and `openspec validate --specs --strict`, and
      verify that all four are clean
- [x] 4.2 Record the result of every check in this file and verify that no check was deferred
      to `docs/manual-testing-backlog.md`

## Verification

Run on 2026-12-12 on Linux 6.8.0 with uv 0.13.13 and CPython 3.13.18. The live checks ran
against the development server on `http://127.0.0.1:8000` and the Neon database named by the
local `.env`; nothing was created or deleted in the database.

The first implementation attempt passed `statement_timeout` as a startup parameter of the
connection (`options=-c statement_timeout=...`). The Neon pooler rejected it with
`unsupported startup parameter in options: statement_timeout` and refused every address, so the
timeout now travels as a statement after the connection is open.

| Command | Result |
|---|---|
| `uv run ruff check .` | `All checks passed!` |
| `uv run pytest` | `108 passed, 1 warning` — the warning is the Starlette `httpx2` deprecation, not a failure |
| `uv run pytest tests/test_database.py` | `8 passed` |
| `openspec validate debt-002-reuse-probe-engine --strict` | `Change 'debt-002-reuse-probe-engine' is valid` |
| `openspec validate --specs --strict` | `7 passed, 0 failed` |
| Two `check_database` calls against the real database | `True` in 2.76 s and `True` in 1.42 s, `_get_probe_engine.cache_info()` shows one miss and the same engine object |
| `GET /health/ready` three times | `200` `{"status":"ready","database":"connected"}` in 3.16 s, 1.74 s and 1.48 s |
| `GET /api/v1/research` with the configured key | `200` `{"items":[],"total":0,"limit":20,"offset":0}` in 2.54 s |
| `GET /health` | `200` |

Before the change every readiness check paid 2.3–2.9 s for the dialect initialisation; the
warmed checks now answer in 1.4–1.7 s, close to the 1.3 s of a raw connection.

No check of this change was deferred: everything above ran against the real service, so
`docs/manual-testing-backlog.md` gains no row.

## Workflow follow-up

- Archive the change after the review requirements of `docs/openspec-workflow.md` are
  satisfied.
- Verify the archived result and set the backlog row to `Done`.
