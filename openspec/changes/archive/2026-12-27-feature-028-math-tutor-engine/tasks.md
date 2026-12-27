# Tasks

## 1. Preflight and dependency (MATH-001)

- [x] 1.1 Record the base SHA, active OpenSpec slot, Math contracts, existing provider/tool and demo gateway boundaries, one-process deployment topology, reusable service/test patterns, and the pytest database gate in a short verification note; verify each statement against the named local file or command output.
- [x] 1.2 Confirm the grammar, exact-result categories, numeric limits, and engine-only boundary against `mvp-0.1.md` and the delta spec; reconcile any material discrepancy in the planning artifacts before code, then verify `openspec validate feature-028-math-tutor-engine --strict` passes.
- [x] 1.3 Add SymPy to the project dependency and lockfile using `uv`; verify `uv run python -c 'from sympy import Integer, Rational; assert Rational(1, 3) * 3 == Integer(1)'` succeeds with the locked environment.

## 2. Bounded exact parser (MATH-002)

- [x] 2.1 Implement normalization, tokenization, one-equality bounded AST parsing, and exact linear coefficient evaluation with syntactic `x` dependence; verify offline unit cases for supported forms, precedence, signed literals, implicit multiplication, and exact fractions.
- [x] 2.2 Enforce character, token, nesting, literal, intermediate, nonlinear, and denominator limits before unsafe work; verify offline boundary/adversarial unit cases reject each prohibited form and preserve a safe fixed error category.

## 3. Exercise generation (MATH-003)

- [x] 3.1 Generate the three level-specific forms from small coefficients and a private integer root, then reparse and verify each generated equation; verify 100 test-only seeds per level have a unique specified root, valid bounded grammar, and reproducible seeded results.
- [x] 3.2 Expose a learner-safe exercise view separate from private generation state; verify tests find no root, answer, or computed next equality in that view and no caller-controlled seed on the normal entry point.

## 4. Step and completion verdicts (MATH-003)

- [x] 4.1 Implement exact-root equivalence, normalized-current `no_progress`, and unchanged-current handling for invalid or incorrect proposals; verify offline MT02–06 cases include alternate valid paths, wrong roots, identities, contradictions, and unsafe submissions.
- [x] 4.2 Implement completion only for an equivalent isolated `x` and signed integer literal; verify offline MT07 cases cover both sides, bare numbers, unevaluated expressions, wrong isolated answers, and no root in learner-facing verdicts.
- [x] 4.3 Run `uv run python -m unittest discover -s tests -p 'test_math_tutor_engine.py'` and `uv run ruff check app/services tests/test_math_tutor_engine.py`; record the exact commands and results in this change's verification note, with no PostgreSQL or provider call.

## Verification notes

### Stage 1 preflight (2026-12-26)

- Base SHA: `96018a9` (`git rev-parse --short HEAD`); `openspec list --json` reports only `feature-028-math-tutor-engine` active, 0/10 tasks before this note.
- Product contract: `docs/capabilities/math-tutor/mvp-0.1.md` §Mathematical invariants, `docs/capabilities/math-tutor/api-contract.md` §Message response, and this change's delta spec. The core is offline; API/session/model/browser work is in `feature-029`–`033` (`openspec/backlog.md`).
- Existing provider boundary: `app/core/llm.py` defines provider-neutral request/result, typed tools and raw untrusted tool calls; `app/core/llm_polza.py` is the adapter. Neither is used by this engine.
- Existing demo boundary: `ops/nginx/ai-researcher.conf` has `/api/demo/` same-origin gateway with host-only upstream key; `app/api/demo/session.py` checks the signed cookie and current tester row. No Math product route exists yet (`app/api/v1/`, `app/api/demo/`).
- Topology: `docker/Dockerfile` runs one Uvicorn process without `--workers`; `compose.prod.yml` defines one API service and no replicas. Session storage decisions remain for `feature-029`.
- Reusable patterns: service modules live in `app/services/`; focused tests live in `tests/`. `tests/conftest.py` requires `TEST_DATABASE_URL` and applies an autouse database fixture, so the new `unittest.TestCase` module will also run directly without PostgreSQL as specified in `design.md`.
- Contract reconciliation: `mvp-0.1.md` and the delta agree on one equality, exact rational coefficients, syntactic `x` dependence, 256 characters, 100 tokens, 12 nesting levels, literal `10^6`, and intermediate `10^9` bounds. The draft API feedback vocabulary uses `unsupported` for unsafe/invalid steps, so proposal/design/spec now name the five engine verdict categories `unsupported`, `incorrect`, `no_progress`, `accepted`, and `solved`. Engine remains internal with no route, session, model, or migration. `openspec validate feature-028-math-tutor-engine --strict`: valid.
- Dependency and baseline: `uv add sympy` resolved SymPy 1.14.0 and mpmath 1.3.0 in `uv.lock`; the specified `uv run python -c` exact-rational assertion passed. `uv run ruff check .` passed. No Math engine tests existed before this stage; repository pytest needs disposable PostgreSQL, so no database tests were run.

### Stage 2 bounded parser (2026-12-26)

- Added `app/services/math_tutor_engine.py`: restricted tokenization, bounded AST, exact SymPy rational coefficients, syntactic `x` dependence, unique-root check, and one fixed `unsupported` exception with no input echo.
- `uv run python -m unittest discover -s tests -p 'test_math_tutor_engine.py' -v`: 7 tests passed, including supported/negative/fractional forms, precedence, Unicode normalization, prohibited syntax, nonlinear and dependent-denominator cases, each resource limit and inclusive bounds. The initial run caught `(2)x` acceptance and an empty-input test assertion; both were fixed before this passing run.
- `uv run ruff check app/services/math_tutor_engine.py tests/test_math_tutor_engine.py`: passed. No PostgreSQL, model, route, or VPS call.

### Stage 3 exercise generator (2026-12-26)

- Added `basic`, `standard`, and `challenge` templates driven by a private integer root. Each output is parsed again and checked for the selected unique root before return; the public `generate_exercise(level)` has no seed parameter.
- `ExerciseView` contains only `level` and the starting `equation`; private parsed state is excluded from `GeneratedExercise`'s `repr`. The test-only RNG seam is private.
- `uv run python -m unittest discover -s tests -p 'test_math_tutor_engine.py' -v`: 9 tests passed, including 100 fixed seeds per level, both forms per level, exact integer root, bounded valid grammar, reproducibility, and safe view shape. Targeted Ruff passed. No database or provider call.

### Stage 4 step and completion verdicts (2026-12-27)

- Added a pure `check_step` function that compares unique exact roots with the original exercise, treats normalized-current repetitions as `no_progress`, and returns no accepted equality for unsupported or incorrect input. Accepted alternate and longer paths return only the submitted equality.
- `solved` requires an equivalent top-level isolated `x` and a signed integer literal on either side. Bare numbers, unevaluated expressions, grouped literals, wrong roots, identities, contradictions, nonlinear expressions, and oversized literals cannot complete the exercise. The learner-facing verdict contains only `code`, `accepted_equation`, and `completed`; it has no private root or computed next equality.
- `uv run python -m unittest discover -s tests -p 'test_math_tutor_engine.py'`: 14 tests passed. `uv run ruff check app/services tests/test_math_tutor_engine.py`: passed. No PostgreSQL, provider, API, or VPS call.

## Workflow follow-up

- After verified implementation and approved stage commits, sync the delta spec, archive this change, and mark the backlog row Done under the repository OpenSpec workflow.
