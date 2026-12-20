# Tasks

## 1. Generation contract

- [x] 1.1 Add immutable request, result and usage types in `app/core/llm.py`, including positive output-limit validation and `None` for missing metadata; verify with focused cases in `tests/test_llm_contract.py` against disposable PostgreSQL.
- [x] 1.2 Add the synchronous provider `Protocol` without an SDK dependency; verify a minimal provider implementation satisfies the call shape in `tests/test_llm_contract.py`.

## 2. Safe failures and offline fake

- [ ] 2.1 Add stable provider-error categories and safe exception text; verify timeout, authentication, rate limiting, invalid input/response and unexpected-failure cases in `tests/test_llm_contract.py`, including no raw secret or upstream body in the exception string.
- [ ] 2.2 Add `FakeLLMProvider` with configured success/failure and request recording; verify deterministic results, unknown metadata, recorded calls and no network dependency in `tests/test_llm_contract.py`.

## 3. Integration checks

- [ ] 3.1 Run `uv run ruff check .` and the full `uv run pytest` suite with `TEST_DATABASE_URL` pointed at the disposable PostgreSQL from `docker/compose.test.yml`; record the commands and actual results here, and confirm the public API and application settings remain unchanged.

## Workflow follow-up

- After implementation and review, archive this change and mark its backlog row Done under the repository workflow.
