# Tasks

## 1. Statement bound on the request engine

- [x] 1.1 Add `REQUEST_STATEMENT_TIMEOUT_MS = 5000` to `app/core/database.py` and install a
  transaction-local `SET LOCAL statement_timeout = '<value>ms'` at the start of every
  transaction of the request engine (a SQLAlchemy `after_begin` event on the engine) — not
  a startup `options` parameter, which the production pooler rejects. Verify with a test in
  `tests/test_database.py` that runs through the production engine path and asserts that
  inside a transaction `SHOW statement_timeout` reports the normalized bound (`5s` for
  5000 ms) and that after the transaction it is back to `0`.
- [x] 1.2 Extend the docstring of `get_engine()` so it states that every statement of a
  request transaction is cancelled by the server after the bound, and that connection
  establishment and the pre-ping round-trip are outside it. Verify with
  `uv run ruff check .` (no unused constants, docstring style) and by re-reading the
  docstring against design D1.

## 2. Pool bound and the 503 mapping

- [x] 2.1 Add `REQUEST_POOL_TIMEOUT_SECONDS = 10` and pass it as `pool_timeout` to
  `create_engine()` in `get_engine()`. Verify with a test asserting that the built engine's
  pool carries the configured timeout (the existing suite passing alone does not prove the
  bound is applied), and that `tests/test_database.py` and
  `tests/test_research_integration.py` keep passing.
- [x] 2.2 In `app/api/errors.py`, route `sqlalchemy.exc.TimeoutError` (imported under an
  alias so it does not shadow the builtin) to the same `503` / `service_unavailable` answer
  and warning log as `OperationalError`. Verify with a test in `tests/test_errors.py` that
  registers the handlers on a bare app, raises the exception through a route, and asserts
  the `503` envelope with `service_unavailable` and the fixed sentence.

## 3. End-to-end: a stalled statement answers 503 within the bound

- [x] 3.1 Add a full-stack test (in `tests/test_research_integration.py` or a new
  `tests/test_database_bounds.py`) that does **not** use the `database_client` fixture: it
  overrides only `get_settings` to point at `TEST_DATABASE_URL`, so the real `get_session`
  → `get_engine()` builds the production engine against the test database. The constant is
  monkeypatched to a small value before the engine is built (`get_engine.cache_clear()`),
  while a second session of the test engine holds `LOCK TABLE research IN ACCESS EXCLUSIVE
  MODE` inside a context manager that always rolls back. Assert the response is `503` with
  `error.code` equal to `service_unavailable`, arrives within a few seconds, and that the
  lock is released after the test. Verify by running the test and by seeing the rest of the
  suite still pass afterwards.
- [x] 3.2 Assert the healthy path is untouched: the existing CRUD tests pass without any
  monkeypatched bound, proving the constant `5000 ms` never fires on normal queries.
  Verify with `uv run pytest tests/test_research_integration.py tests/test_research_api.py`.

## 4. Documentation

- [x] 4.1 Update `docs/api-contract.md`: the `503` row of the status table, the `503`
  section heading and its text now say the database "cannot be reached **or does not answer
  within the time bound**". Verify by re-reading the passages and by
  `grep -n "503" docs/api-contract.md` showing the updated wording.
- [x] 4.2 Add the release-gate smoke check from design D1 to the manual testing backlog
  (`docs/manual-testing-backlog.md`): through the deployed engine against production,
  confirm a deliberately slow statement is cancelled within the bound and the API answers
  `503`. Verify the row exists and is linked to this change.

## 5. Full verification

- [x] 5.1 Verify the suite and lint through CI on the pull request: push the branch, open
  the PR, and require the `Checks` job of `.github/workflows/ci.yml` to be green — it runs
  the same suite against `postgres:17-alpine` with `TEST_DATABASE_URL` and
  `uv run ruff check .`. Local Docker is not available on the development machine of this
  change, so the per-task `uv run pytest` verifications above are satisfied by this suite
  run (or by the same two commands on a machine that does have Docker). Verify: the PR
  check is green and no step was skipped.
- [x] 5.2 Re-run `openspec validate "debt-001-bounded-database-calls" --strict` and
  `openspec status --change "debt-001-bounded-database-calls"`; verify the change reports
  no unchecked tasks and the specs are consistent.

## Workflow follow-up

- Archive the change (`openspec archive "debt-001-bounded-database-calls"`), set the
  backlog row to `Done` in the same commit, and get approval for the archive commit.
- After the next release, perform the manual-testing-backlog smoke and update its status.
