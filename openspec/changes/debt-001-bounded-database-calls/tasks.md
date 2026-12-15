# Tasks

## 1. Statement bound on the request engine

- [ ] 1.1 Add `REQUEST_STATEMENT_TIMEOUT_MS = 5000` to `app/core/database.py` and include
  `-c statement_timeout=<value>` in the `connect_args` of `get_engine()`. Verify with a
  test in `tests/test_database.py` that connects through the production engine path and
  reads `SHOW statement_timeout`, asserting the engine reports the constant.
- [ ] 1.2 Extend the docstring of `get_engine()` so it states that every statement of the
  engine, including the pre-ping, is cancelled by the server after the bound. Verify with
  `uv run ruff check .` (no unused constants, docstring style) and by re-reading the
  docstring against design D1.

## 2. Pool bound and the 503 mapping

- [ ] 2.1 Add `REQUEST_POOL_TIMEOUT_SECONDS = 10` and pass it as `pool_timeout` to
  `create_engine()` in `get_engine()`. Verify with the existing suite: the engine still
  connects normally (`tests/test_database.py`, `tests/test_research_integration.py` keep
  passing, now under the acquisition bound).
- [ ] 2.2 In `app/api/errors.py`, route `sqlalchemy.exc.TimeoutError` to the same
  `503` / `service_unavailable` answer and warning log as `OperationalError`. Verify with
  a test in `tests/test_errors.py` that registers the handlers on a bare app, raises the
  exception through a route, and asserts the `503` envelope with `service_unavailable`
  and the fixed sentence.

## 3. End-to-end: a stalled statement answers 503 within the bound

- [ ] 3.1 Add a full-stack test (in `tests/test_research_integration.py` or a new
  `tests/test_database_bounds.py`) that holds `LOCK TABLE research IN ACCESS EXCLUSIVE
  MODE` from a second session while a request reads the table through the production
  `get_engine()` path with a temporarily small statement bound (monkeypatched constant,
  caches cleared around it). Assert the response is `503` with `error.code` equal to
  `service_unavailable`, arrives within a few seconds, and that the lock is released after
  the test (context manager always rolls back). Verify by running the test and by seeing
  the rest of the suite still pass afterwards.
- [ ] 3.2 Assert the healthy path is untouched: the existing CRUD tests pass without any
  monkeypatched bound, proving the constant `5000 ms` never fires on normal queries.
  Verify with `uv run pytest tests/test_research_integration.py tests/test_research_api.py`.

## 4. Documentation

- [ ] 4.1 Update `docs/api-contract.md`: the `503` row of the status table and the `503`
  example section now say the database "cannot be reached **or does not answer within the
  time bound**". Verify by re-reading the two passages and by `grep -n "503"
  docs/api-contract.md` showing the updated wording.
- [ ] 4.2 Add the release-gate smoke check from design D1 to the manual testing backlog
  (`docs/manual-testing-backlog.md`): through the deployed engine against production,
  confirm a deliberately slow statement is cancelled within the bound and the API answers
  `503` (checks the transaction pooler honours the startup option). Verify the row exists
  and is linked to this change.

## 5. Full verification

- [ ] 5.1 Run the complete suite and lint against the disposable database:
  `docker compose -f docker/compose.test.yml up -d`, export `TEST_DATABASE_URL`,
  `uv run pytest`, `uv run ruff check .`, `docker compose -f docker/compose.test.yml
  down`. Verify the run is green.
- [ ] 5.2 Re-run `openspec validate "debt-001-bounded-database-calls" --strict` and
  `openspec status --change "debt-001-bounded-database-calls"`; verify the change reports
  no unchecked tasks and the specs are consistent.

## Workflow follow-up

- Archive the change (`openspec archive "debt-001-bounded-database-calls"`), set the
  backlog row to `Done` in the same commit, and get approval for the archive commit.
- After the next release, perform the manual-testing-backlog smoke and update its status.
