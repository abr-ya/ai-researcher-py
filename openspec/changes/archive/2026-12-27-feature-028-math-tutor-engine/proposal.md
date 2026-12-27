# Proposal

## Why

Math Tutor v0.1 needs a deterministic, safe mathematical authority before sessions, model explanations, and the protected demo can use learner equations. The technical demo foundation is complete, and an isolated engine lets the first product slice prove correctness without a live provider or deployment.

## What Changes

- Add a bounded parser for one-variable linear equalities, with exact rational arithmetic built only from validated input.
- Generate server-owned `basic`, `standard`, and `challenge` exercises from a known integer root; a test-only seed supports reproducible cases.
- Classify learner equalities as unsupported, incorrect, unchanged, equivalent progress, or solved, without exposing the root or accepting an unverified final form.
- Add independent offline checks for the mathematical invariants and unsafe input, covering MATH-001–003 and MT01–07.

Out of scope: REST routes, session state, persistence or migrations, LLM calls and tools, hints, browser changes, hosted enablement, and release acceptance. Those belong to `feature-029`–`033`.

## Capabilities

### New Capabilities

- `math-tutor-engine`: Safe equation parsing, generated exercises, exact equivalence checks, and completion verdicts for Math Tutor.

### Modified Capabilities

None. This change adds an internal product capability and does not change existing Research, Movie, or demo contracts.

## Impact

Affected layer: `research` (product service core and tests). Add SymPy to `pyproject.toml` and `uv.lock`; add internal Math Tutor service modules and offline tests. No API, database, authorization, CI, or deployment behavior changes.
