# Design

## Context

See [proposal.md](proposal.md) for the motivation and [math-tutor-engine spec](specs/math-tutor-engine/spec.md) for behavior. The repository has no Math Tutor product engine and no SymPy dependency yet. Its provider contract and protected demo are separate existing components; the production image currently starts one Uvicorn process with no worker flag. This slice runs independently of those components and of PostgreSQL.

## Goals / Non-Goals

**Goals:** Keep parsing and verdicts deterministic, small, and independently testable. Establish an internal boundary that `feature-029` can call without exposing a root or binding the engine to HTTP/session concerns.

**Non-Goals:** Store a session, choose a hint, call a provider, derive a tester identity, or add a public route. The engine is not an unrestricted computer algebra system.

## Decisions

1. **Tokenize and parse a narrow grammar.** Normalize only the three approved characters, reject all other unrecognized characters, count tokens, and build a compact bounded AST with a recursive-descent parser, explicit precedence, and a nesting counter. Require one equality and end of input. Insert implicit multiplication only for `integer` followed by `x` or `(`. An unrestricted SymPy parser or Python AST would accept a wider language and make safety harder to audit.
2. **Evaluate directly into linear coefficient pairs.** An AST traversal produces exact `(a, b)` for `ax+b` plus a syntactic `depends_on_x` flag at each node. Construct `sympy.Integer`/`sympy.Rational` only from validated integers; no learner string reaches a symbolic parser. Check coefficient numerator/denominator after every operation, including the final side subtraction and root. Keep the syntactic flag through cancellation, so `x-x` still cannot become a permitted denominator. This avoids symbolic simplification changing the safety judgment.
3. **Use a narrow internal result.** The generator keeps the known root private in server-owned exercise state; the learner-facing view contains only the equation and level. The verdict carries one fixed category (`unsupported`, `incorrect`, `no_progress`, `accepted`, or `solved`), accepted equality when applicable, and completion flag, without a root or computed next step. `feature-029` will map these to its API DTOs and feedback. A rich explanation object now would preempt that change's policy.
4. **Compare exact roots, then final shape.** A proposed equation is valid only when both sides reduce to a unique solution. Compare its exact root with the original exercise, not with one prescribed algebraic transformation. Compare normalized token sequences with the current equality for `no_progress`; do not use algebraic equivalence for that check, since alternate valid paths must work. Completion additionally requires a parsed top-level `x` on one side and a signed integer literal on the other. Parsing or arithmetic failure cannot mutate the caller's current state.
5. **Generate from a known root, then verify.** Use small bounded coefficient ranges and choose level-specific templates with nonzero divisors and a nonzero final `x` coefficient. Render the equation, pass it through the same parser, and assert its unique root equals the selected integer. The production entry point owns its random source; a separate test-only seeded seam gives reproducible MT01 runs. Generating arbitrary expressions then solving them would add avoidable retries and edge cases.
6. **Keep the focused engine checks runnable without PostgreSQL.** The current `tests/conftest.py` requires `TEST_DATABASE_URL` and an autouse database fixture for every pytest case. Write the new cases in a `unittest.TestCase` module that can run directly with `uv run python -m unittest discover -s tests -p 'test_math_tutor_engine.py'`; the same module remains collectable by the normal CI pytest run. Changing the repository-wide database test gate is outside this slice.

## Risks / Trade-offs

- **An accepted equivalent step may not look like textbook progress** → Keep the exact-root rule required by the product scope; classify only a repeated normalized equality as `no_progress`. Pedagogical guidance belongs to `feature-029`.
- **Large rational intermediates or deep input could consume time** → Enforce length, token, nesting, literal, and intermediate limits during parsing/evaluation; add boundary and adversarial unit cases.
- **SymPy resolution may alter the locked environment** → Pin through `uv` and commit the updated lockfile with the implementation stage; use only its exact number types in this slice.
- **A future session API could accidentally expose the root** → Keep private exercise data and learner-facing verdict distinct, and add tests that serialize or inspect the public view for root leakage.

## Migration Plan

No database migration or live configuration change. The new dependency is included in the normal locked build; the internal engine is dormant until a later change connects it to routes. Reverting this change removes the dependency and internal modules without touching stored data.
