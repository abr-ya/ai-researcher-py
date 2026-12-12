# Tasks

## 1. Disposable database

- [ ] 1.1 Add `docker/compose.test.yml` with one PostgreSQL service, a `pg_isready` health
      check, host port `5433` and a `tmpfs` data directory, and verify that the file parses as
      YAML and that the image tag exists
- [ ] 1.2 Document the container start and stop commands next to the suite

## 2. Gate and fixtures

- [ ] 2.1 Make `tests/conftest.py` stop the run in `pytest_configure` when `TEST_DATABASE_URL`
      is missing or empty, naming the variable and the compose command, and verify by running
      pytest with the variable unset that no test is collected
- [ ] 2.2 Add a session fixture that brings the test database to the Alembic head through the
      production migration path, and verify that it works on an empty database and on a
      database that is already migrated
- [ ] 2.3 Add a session test engine and truncate the research table before and after every
      test, and verify that a record created by one test is gone in the next one
- [ ] 2.4 Add a client fixture that overrides the settings and the session with the test
      database, and verify that `GET /health/ready` answers `200 connected` for it

## 3. Integration matrix

- [ ] 3.1 Add `tests/test_research_integration.py` covering create, list with ordering and
      pagination, get, delete, the validation rules, the invalid identifier and the missing
      record, against PostgreSQL
- [ ] 3.2 Cover the security matrix on the same client: no key, wrong key, correct key, and
      verify that a rejected request stores and deletes nothing
- [ ] 3.3 Add `tests/test_health_integration.py` covering liveness and readiness against the
      test database
- [ ] 3.4 Add a test that runs pytest in a subprocess without `TEST_DATABASE_URL` and verifies
      the refusal message

## 4. Documentation

- [ ] 4.1 Update the Tests section of `README.md` with the container, `TEST_DATABASE_URL` and
      the run commands, and verify that the commands work as written
- [ ] 4.2 Update `AGENTS.md` §8 to state the gate and the commands, and add `TEST_DATABASE_URL`
      to `.env.example` with an empty value and a comment

## 5. Final checks

- [ ] 5.1 Run the whole suite against a real PostgreSQL, `uv run ruff check .`,
      `openspec validate feature-007-cross-cutting-test-suite --strict` and
      `openspec validate --specs --strict`, and verify that all four are clean
- [ ] 5.2 Record every result in this file and add the container check to
      `docs/manual-testing-backlog.md`, because this machine has no Docker daemon

## Verification

To be filled after the checks run.
