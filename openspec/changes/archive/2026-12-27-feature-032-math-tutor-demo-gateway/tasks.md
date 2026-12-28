# Tasks

## 1. Bounded demo admission

- [x] 1.1 Add the three-session per-tester cap inside the existing store admission guard while preserving direct and global limits; verify one focused unit test for three successes, fourth refusal, and a distinct global-cap outcome.

**Stage 1 verification (2026-12-27):** `uv run python -m unittest discover -s tests -p test_math_tutor_sessions.py -k demo_tester_cap_and_global_capacity_are_distinct` — 1 passed; `uv run ruff check app/services/math_tutor_sessions.py tests/test_math_tutor_sessions.py` — passed. No database or VPS access.

## 2. Protected demo operations

- [x] 2.1 Add thin create, read, and message routes using the shared Math schemas and tester ID/audience binding; verify one signed-cookie TestClient flow through create → read → step → hint → question fallback, with the creation-only token and revision changes.
- [x] 2.2 Add the exact allowed-Origin setting and enforce it on demo mutations; verify the configured-origin happy path and one missing-Origin refusal that leaves state unchanged.
- [x] 2.3 Preserve the published key/cookie checks, 200 suspension notice, 404 owner isolation, 429 tester quota, and no-store responses; verify one focused case each for suspended create, foreign-owner read, quota refusal, and no-store on success/error. Defer the expanded negative matrix to `ops-026`.
- [x] 2.4 Document the demo routes, quota, Origin configuration, and local smoke request in the Math API guide, `.env.example`, and deployment guidance; verify agreement with the spec and absence of real secrets.

**Stage 2 verification (2026-12-27):** `uv run python -m unittest discover -s tests -p test_math_tutor_demo_api.py -q` — 4 passed; `uv run python -m unittest discover -s tests -p test_math_tutor_sessions.py -q` — 8 passed; targeted `uv run ruff check` — passed; `openspec validate feature-032-math-tutor-demo-gateway --strict` and `git diff --check` — passed. The `.env.example`, both Compose files, Math API guide, and deployment runbook all name the new Origin setting. No database, provider, browser, Neon, or VPS access.

## 3. Local completion gate

- [x] 3.1 Run only the focused store/demo API tests against the disposable test database, Ruff, and strict OpenSpec validation; record commands/results here. No provider, browser, Neon, or VPS check belongs to this gate.

**Stage 3 local gate (2026-12-27):** The existing healthy `docker/compose.test.yml` PostgreSQL container was reused without restart. `TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test' uv run pytest tests/test_math_tutor_demo_api.py tests/test_math_tutor_sessions.py -q` — 13 passed, including a real migrated tester row, sign-in cookie, create and read through the demo route. `uv run ruff check app/api/demo/math_tutor.py app/api/math_tutor_common.py app/api/v1/math_tutor.py app/core/config.py app/main.py app/schemas/demo.py app/services/math_tutor_sessions.py tests/test_math_tutor_demo_api.py tests/test_math_tutor_sessions.py tests/test_config.py tests/conftest.py` — passed. `openspec validate feature-032-math-tutor-demo-gateway --strict` — passed. No provider, browser, Neon, or VPS access. The existing test container was left running.

- [x] 3.2 Record dated gateway evidence in `mvp-0.1-todo.md`; leave MATH-008 open until `feature-031` supplies the React screen, and verify `ops-026` remains queued for expanded QA before hosted release.

## Workflow follow-up

- Seek the project's separate approval before each commit stage.
- Sync and archive after implementation and the local completion gate, then mark the OpenSpec backlog row Done.
