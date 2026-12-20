# Tasks

## 1. Generation contract

- [x] 1.1 Add immutable request, result and usage types in `app/core/llm.py`, including positive output-limit validation and `None` for missing metadata; verify with focused cases in `tests/test_llm_contract.py` against disposable PostgreSQL.
- [x] 1.2 Add the synchronous provider `Protocol` without an SDK dependency; verify a minimal provider implementation satisfies the call shape in `tests/test_llm_contract.py`.

## 2. Safe failures and offline fake

- [x] 2.1 Add stable provider-error categories and safe exception text; verify timeout, authentication, rate limiting, invalid input/response and unexpected-failure cases in `tests/test_llm_contract.py`, including no raw secret or upstream body in the exception string.
- [x] 2.2 Add `FakeLLMProvider` with configured success/failure and request recording; verify deterministic results, unknown metadata, recorded calls and no network dependency in `tests/test_llm_contract.py`.

## 3. Integration checks

- [x] 3.1 Run `uv run ruff check .` and the full `uv run pytest` suite with `TEST_DATABASE_URL` pointed at the disposable PostgreSQL from `docker/compose.test.yml`; record the commands and actual results here, and confirm the public API and application settings remain unchanged.

## Verification

Commands run on 2026-12-20 against the disposable PostgreSQL of
`docker/compose.test.yml` (`docker compose -f docker/compose.test.yml up -d`,
`TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'`):

- `uv run ruff check .` — all checks passed.
- `uv run pytest` — 326 passed, 1 warning (a pre-existing Starlette deprecation
  warning from `fastapi.testclient`, unrelated to this change), 26s.

The public API and application settings are unchanged: `git diff master --stat`
over `app/` shows only the new `app/core/llm.py` (140 added lines, no existing
module touched), and `.env.example` is byte-identical to `master`. The new
module is imported only by its tests, so no endpoint, dependency or migration
behavior can differ from MVP 0.1.

## Workflow follow-up

- After implementation and review, archive this change and mark its backlog row Done under the repository workflow.
