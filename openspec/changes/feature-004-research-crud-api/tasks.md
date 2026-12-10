# Tasks

## 1. Schemas

- [ ] 1.1 Add `app/schemas/research.py` with the create body, the full record and the list
      envelope, and verify with `uv run python -c "from app.schemas.research import
      ResearchCreate, ResearchList, ResearchRead; print('ok')"` that the module imports
- [ ] 1.2 Make the create body strip the values and reject a blank title, a blank task and a
      title longer than 255 characters, and verify with a short `uv run python -c` snippet
      that a blank title and a 256-character title are rejected while a padded value is
      stored trimmed
- [ ] 1.3 Add `tests/test_research_schemas.py` covering the trimmed value, the blank title,
      the blank task, the missing task and the over-long title, and verify that
      `uv run pytest tests/test_research_schemas.py` passes

## 2. Repository

- [ ] 2.1 Add `app/repositories/research.py` with create, get, list, count and delete over the
      `Research` model, committing in `create` and `delete`, and verify that the module imports
      and that the repository is constructed from a session and nothing else
- [ ] 2.2 Order the list by creation time newest first with the identifier as the tiebreaker,
      and verify by compiling the statement for the PostgreSQL dialect that the SQL carries
      `ORDER BY research.created_at DESC, research.id DESC` together with the limit and offset
- [ ] 2.3 Add `tests/test_research_repository.py` running the repository against an in-memory
      SQLite table built from the model columns, covering the stored record, the read by
      identifier, the newest-first page, the count of all records and the `True`/`False` of a
      delete, and verify that `uv run pytest tests/test_research_repository.py` passes

## 3. Service

- [ ] 3.1 Add `app/services/research.py` with create, get, list and delete that take the
      repository, create a record in the `created` status and report a missing record as
      `None` or `False`, and verify that the module imports and exposes no HTTP object
- [ ] 3.2 Add `tests/test_research_service.py` with a fake repository covering the created
      record, the read by identifier, the page bounds passed through and the missing record,
      and verify that `uv run pytest tests/test_research_service.py` passes

## 4. API

- [ ] 4.1 Add `app/api/v1/research.py` with the four endpoints, the `404` mapping of a missing
      record and a body-less `204` on delete, and verify that the router declares four routes
      with the expected methods
- [ ] 4.2 Add `app/api/v1/router.py` and mount it in `app/main.py` under the configured
      `API_V1_PREFIX`, and verify with `curl -s http://127.0.0.1:8000/openapi.json` that
      `/api/v1/research` and `/api/v1/research/{id}` are listed while `/health` stays at the
      root
- [ ] 4.3 Walk the whole contract against the running service and verify that a create answers
      `201` with the stored record, the list answers `200` with `items`/`total`/`limit`/`offset`,
      the read answers `200`, the delete answers `204` without a body and the second delete
      answers `404`
- [ ] 4.4 Verify the failure paths against the running service: an unknown identifier answers
      `404`, a malformed identifier and a `limit` of 0 and of 101 and a negative `offset`
      answer `422`, and a blank title answers `422` without storing anything

## 5. Tests

- [ ] 5.1 Add `tests/test_research_api.py` covering the created record, the list envelope with
      its bounds, the newest-first page, the read `200`/`404` and the delete `204`/`404`,
      overriding only the service dependency, and verify that
      `uv run pytest tests/test_research_api.py` passes
- [ ] 5.2 Add the validation cases to `tests/test_research_api.py` — blank title, missing task,
      over-long title, malformed identifier, `limit` below 1, `limit` above 100 and a negative
      `offset` — and verify that every one of them answers `422` and stores nothing
- [ ] 5.3 Verify that the whole suite still needs no database: `uv run pytest` passes with no
      `DATABASE_URL` in the environment of the test run, and no test calls the engine

## 6. Documentation

- [ ] 6.1 Turn the "Planned API" section of `README.md` into the endpoints that answer now, with
      a create and a list example, and verify that every command in the section runs as written
- [ ] 6.2 Correct the statement in `AGENTS.md` §8 that the research endpoints arrive with
      `feature-004`, and verify that the documented commands still match `README.md`

## 7. Final checks

- [ ] 7.1 Run `uv run ruff check .` and `uv run pytest` over the whole suite and verify that
      both are clean
- [ ] 7.2 Run `openspec validate feature-004-research-crud-api --strict` and
      `openspec validate --specs --strict`, and verify that both report no problem
- [ ] 7.3 Record the result of every check above in this file, together with the checks that
      were deferred to the manual testing backlog, and verify that no deferred check is
      missing from `docs/manual-testing-backlog.md`

## Workflow follow-up

- Archive the change after the review requirements of `docs/openspec-workflow.md` are
  satisfied.
- Verify the archived result and set the backlog row to `Done`.
