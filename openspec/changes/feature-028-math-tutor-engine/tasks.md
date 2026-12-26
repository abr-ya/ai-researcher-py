# Tasks

## 1. Preflight and dependency (MATH-001)

- [ ] 1.1 Record the base SHA, active OpenSpec slot, Math contracts, existing provider/tool and demo gateway boundaries, one-process deployment topology, reusable service/test patterns, and the pytest database gate in a short verification note; verify each statement against the named local file or command output.
- [ ] 1.2 Confirm the grammar, exact-result categories, numeric limits, and engine-only boundary against `mvp-0.1.md` and the delta spec; reconcile any material discrepancy in the planning artifacts before code, then verify `openspec validate feature-028-math-tutor-engine --strict` passes.
- [ ] 1.3 Add SymPy to the project dependency and lockfile using `uv`; verify `uv run python -c 'from sympy import Integer, Rational; assert Rational(1, 3) * 3 == Integer(1)'` succeeds with the locked environment.

## 2. Bounded exact parser (MATH-002)

- [ ] 2.1 Implement normalization, tokenization, one-equality bounded AST parsing, and exact linear coefficient evaluation with syntactic `x` dependence; verify offline unit cases for supported forms, precedence, signed literals, implicit multiplication, and exact fractions.
- [ ] 2.2 Enforce character, token, nesting, literal, intermediate, nonlinear, and denominator limits before unsafe work; verify offline boundary/adversarial unit cases reject each prohibited form and preserve a safe fixed error category.

## 3. Exercise generation (MATH-003)

- [ ] 3.1 Generate the three level-specific forms from small coefficients and a private integer root, then reparse and verify each generated equation; verify 100 test-only seeds per level have a unique specified root, valid bounded grammar, and reproducible seeded results.
- [ ] 3.2 Expose a learner-safe exercise view separate from private generation state; verify tests find no root, answer, or computed next equality in that view and no caller-controlled seed on the normal entry point.

## 4. Step and completion verdicts (MATH-003)

- [ ] 4.1 Implement exact-root equivalence, normalized-current `no_progress`, and unchanged-current handling for invalid or incorrect proposals; verify offline MT02–06 cases include alternate valid paths, wrong roots, identities, contradictions, and unsafe submissions.
- [ ] 4.2 Implement completion only for an equivalent isolated `x` and signed integer literal; verify offline MT07 cases cover both sides, bare numbers, unevaluated expressions, wrong isolated answers, and no root in learner-facing verdicts.
- [ ] 4.3 Run `uv run python -m unittest discover -s tests -p 'test_math_tutor_engine.py'` and `uv run ruff check app/services tests/test_math_tutor_engine.py`; record the exact commands and results in this change's verification note, with no PostgreSQL or provider call.

## Workflow follow-up

- After verified implementation and approved stage commits, sync the delta spec, archive this change, and mark the backlog row Done under the repository OpenSpec workflow.
