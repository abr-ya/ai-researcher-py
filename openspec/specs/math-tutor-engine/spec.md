# math-tutor-engine Specification

## Purpose

Provides a deterministic, bounded mathematical authority for generated one-variable linear exercises and learner steps, independent of sessions, transport, and model output.

## Requirements

### Requirement: Restricted equation input
The engine SHALL accept exactly one fully consumed equality over `x` using integer literals, unary `+`/`-`, binary `+`/`-`/`*`/`/`, and parentheses. It SHALL allow implicit multiplication only from a number to `x` or a parenthesized expression. It SHALL normalize only Unicode minus U+2212, multiplication sign U+00D7, and lowercase Cyrillic `х` U+0445 to their ASCII equivalents.

#### Scenario: Supported linear forms
- **WHEN** a caller supplies `2x + 4 = 16`, `x/3 + 2 = 7`, or `(x + 3)/2 = 5`
- **THEN** the engine parses the equality as exact linear expressions

#### Scenario: Unsupported syntax
- **WHEN** a caller supplies decimals, powers, functions, assignments, extra variables, extra equals signs, trailing text, or an unapproved Unicode lookalike
- **THEN** the engine rejects the whole input without evaluating it as code or forwarding it to a model

### Requirement: Exact and bounded linear arithmetic
The engine SHALL calculate exact rational linear coefficients from validated integers and SHALL track syntactic dependence on `x`. It SHALL reject multiplication of two `x`-dependent operands, any `x`-dependent or zero denominator, and expressions that exceed a bound during evaluation, even when later cancellation could simplify them.

#### Scenario: Fractional intermediate value
- **WHEN** a supported equality contains `x/3` or `(x + 2)/3`
- **THEN** its coefficients and root comparisons remain exact rather than floating-point approximations

#### Scenario: Nonlinear or unsafe denominator
- **WHEN** the input contains `x*x`, `1/x`, or `x/(x-x+1)`
- **THEN** the engine rejects it before algebraic simplification

#### Scenario: Resource limits
- **WHEN** input exceeds 256 characters, 100 tokens, 12 parenthesis nesting levels, a literal absolute value of `10^6`, or an intermediate coefficient numerator or denominator absolute value of `10^9`
- **THEN** the engine rejects it predictably within the bounded evaluation path

### Requirement: Generated exercises have a verified private root
The engine SHALL generate `basic`, `standard`, and `challenge` linear exercises from a known integer root and small integer coefficients. Each generated equality SHALL pass the same parser and have exactly that one solution. Normal callers SHALL NOT choose the starting equality or random seed; deterministic seeding is permitted only for tests.

#### Scenario: Generated levels
- **WHEN** an exercise is generated at each supported level
- **THEN** `basic` uses `x ± b = c` or `ax = c`, `standard` uses `ax ± b = c` or `x/d ± b = c`, and `challenge` uses `ax + b = cx + d` or `(x+b)/k = c`, with one verified integer root

#### Scenario: Reproducible tests
- **WHEN** a test uses a fixed seed to generate an exercise
- **THEN** it receives a reproducible exercise while the normal product entry point does not accept a caller seed

### Requirement: Steps preserve exact solution equivalence
The engine SHALL compare a learner's parsed equality with the original exercise's unique exact root. A different equality with the same root SHALL be accepted even if it takes an alternative or longer path; an equality with another root SHALL be incorrect. Identity, contradiction, unsupported input, and a repetition of the normalized current equality SHALL not replace the current accepted equality.

#### Scenario: Equivalent alternative path
- **GIVEN** the original exercise is `2x + 4 = 16` and the current equality is unchanged
- **WHEN** the learner submits `4x = 24`
- **THEN** the engine accepts it as an equivalent step without declaring completion

#### Scenario: Incorrect or degenerate equality
- **GIVEN** the original exercise is `2x + 4 = 16`
- **WHEN** the learner submits `2x = 20`, `0 = 0`, or `0 = 1`
- **THEN** the engine rejects the step and leaves the current equality unchanged

#### Scenario: Unchanged normalized equality
- **GIVEN** the current equality is `2x = 12`
- **WHEN** the learner submits the same equality with only whitespace or permitted Unicode spelling changed
- **THEN** the verdict is `no_progress` and the current equality is unchanged

### Requirement: Verdict categories are bounded
The engine SHALL classify each learner proposal with exactly one of `unsupported`, `incorrect`, `no_progress`, `accepted`, or `solved`. Unsupported syntax, invalid equations, and resource-limit exhaustion SHALL use `unsupported`; a valid equation with a different root SHALL use `incorrect`.

#### Scenario: Unsupported proposal
- **WHEN** a learner submits `x*x = 4`, `0 = 0`, or an oversized equality
- **THEN** the engine returns `unsupported` without changing the current equality

#### Scenario: Wrong unique root
- **WHEN** a learner submits a valid linear equality whose unique root differs from the original exercise
- **THEN** the engine returns `incorrect` without changing the current equality

### Requirement: Completion requires a verified isolated integer result
The engine SHALL declare completion only when the learner submits an equivalent equality with `x` isolated on either side and a signed integer literal on the other. It SHALL not expose the private root in a learner-facing verdict or complete on a bare number, an unevaluated expression, or an incorrect isolated equality.

#### Scenario: Valid final form
- **GIVEN** the original exercise is `2x + 4 = 16`
- **WHEN** the learner submits `x = 6` or `6 = x`
- **THEN** the engine declares the exercise solved

#### Scenario: Non-final or wrong result
- **GIVEN** the original exercise is `2x + 4 = 16`
- **WHEN** the learner submits `6`, `x = 12/2`, or `x = 7`
- **THEN** the engine does not declare completion or reveal the correct result
