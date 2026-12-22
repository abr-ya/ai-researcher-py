# Math Tutor v0.1 — Scope and Acceptance

**Status:** Proposed · **Track:** Product. See the [vision](product-vision.md), [draft API](api-contract.md), and [backlog](backlog.md). Change-sized OpenSpec proposals will be created from the product backlog when selected; none is active.

## Exercise scope

One session contains one exercise with one solution and variable `x` only.

| Level | Generated forms | Example |
|---|---|---|
| `basic` | `x ± b = c`, `ax = c` | `x + 5 = 12` |
| `standard` | `ax ± b = c`, `x/d ± b = c` | `2x + 4 = 16`; `x/3 + 2 = 7` |
| `challenge` | `ax + b = cx + d`, `(x+b)/k = c` | `3x + 2 = x + 12` |

Generate from an integer root (for example 1–12), small coefficients (for example 2–9), and small integer constants, then verify the generated equation with the engine. A denominator that is a constant is supported now; general fraction arithmetic is for v0.2. Only tests may specify a random seed. Clients cannot submit custom exercises.

The learner can submit an equality, request a hint, or ask a question. Check equality of solution sets, not adherence to one algorithm. Only a verified `x = number` or `number = x` completes the exercise; a bare number does not. Intermediate rational and negative values are allowed. Exclude variables in denominators, powers, functions, systems, inequalities, mixed numbers, LaTeX, multiline chains, and other school subjects. Also exclude voice, RAG, a new model, a separate database by default, learner accounts, profiles, learning analytics, and streaming.

## Mathematical invariants

Parse a restricted grammar into exact linear coefficients `(a, b)` for `ax+b` using `Fraction`. Permit `+`, `-`, `*`, `/`, parentheses, and limited implicit multiplication of a number before `x` or a parenthesis. Structurally reject variable multiplication and division by an expression containing `x`, even if later simplification would remove it. Never use `eval`, `exec`, `sympify`, or `parse_expr` on learner input. Bound input length, depth, tokens, integers, and intermediate rational values. Reject zero denominators, multiple equality signs, and unknown characters safely.

For `L=R`, let `A=aL−aR` and `B=bL−bR`. An equation with `A≠0` has root `−B/A`. A new step is equivalent when it has the same unique root; an identity or contradiction is not equivalent. The service checks the submitted equality, not a written explanation of a method. Repeating the normalized current equality yields `no_progress`; a different equivalent equality is accepted even if longer. Completion requires an isolated `x` and a numeric literal on the other side, verified server-side. Incorrect or unsupported input never changes `current_equation`.

## Tutor and browser behavior

The browser shows the exercise, latest accepted step, short conversation, and controls for Check step, Hint, Ask, and New exercise. It handles loading, retry, expiry, and solved states. It never receives an answer key, internal prompt, or trace.

Hints have two levels: a principle or guiding question, then a permitted operation without its computed result. Repetition never advances beyond level two. A correct step resets the hint level; a wrong step gets a general reason without revealing the root. The LLM classifies a question into approved intents only: `inverse_operation`, `fraction_as_division`, `equality`, `negative_sign`, `like_terms`, `check_method`, `ask_hint`, `refuse_answer`, and `off_topic`. Only reviewed short templates are rendered, with no raw model text or learner-text interpolation. An unknown intent or provider failure produces a safe fallback. Checks and hints work with the LLM disabled. The final demo must also verify a bounded live LLM question.

## Session and closed-demo limits

`MATH_TUTOR_ENABLED=false` by default. A bounded in-memory store is the fastest proposed first release because the current image runs one Uvicorn process. Verify production topology before enabling; a second worker or replica requires a separately designed shared store. Restart loses sessions and the UI offers a new exercise. Proposed bounds are: 60-minute idle TTL, two-hour absolute lifetime, 100 active sessions per process, and 40 messages per session.

The existing API key remains required. Since it is shared and does not identify a learner, issue an independent random session secret, store only its hash, require it for reads and writes, and compare it in constant time. An ID is not a credential. The browser keeps the secret only in memory and never in URLs, local storage, or logs. A protected gateway holds the upstream API key; the demo is not public. Do not retain raw questions, personal information, or answers in logs/metrics. Confirm provider data handling before access by children.

Proposed LLM bounds: at most two concurrent calls, one call per question, an eight-second deadline, no retry, 512 question characters, 128 output tokens, plus an explicit product quota and global budget. Confirm SDK timeout behavior and the quota owner in a change proposal. No web tools. Record actual duration and usage; unknown cost remains unknown. Check Research throughput under Tutor load.

## Acceptance matrix

| ID | Check | Expected result |
|---|---|---|
| MT01 | Generate 100 seeds at every level | Bounded grammar, unique specified integer root, no root in API. |
| MT02 | `2x+4=16 → 2x=12 → x=6` | Accepted, then solved; confirmation only after submission. |
| MT03 | `2x+4=16 → 4x=24 → 6=x` | Alternative correct path accepted and completed. |
| MT04 | Submit `2x=20`, `0=0`, `0=1` | Incorrect; current equation unchanged. |
| MT05 | Fraction forms and parentheses | Exact fractions and one root. |
| MT06 | `x/0`, `1/x`, `x*x`, unknown symbols, Python payload, long input | Bounded rejection without execution. |
| MT07 | Repeat, bare number, wrong final value | No progress, unsupported, or incorrect; never solved. |
| MT08 | Repeated hints and a correct step | Two levels at most, no answer, reset after accepted step. |
| MT09 | Questions about division and fraction bars | Relevant catalog explanations with fake and live provider. |
| MT10 | Answer requests, encoded requests, malicious model output | Refusal or fallback; no answer or raw model output. |
| MT11 | Timeout, malformed intent, unavailable provider | Safe fallback; math state preserved. |
| MT12 | Wrong/missing secret, expired session, disabled feature, capacity | Documented safe errors; no state leak. |
| MT13 | Competing writes, stale revision, retry, restart | Conflict and GET reconciliation; lost session recovery. |
| MT14 | Requests, responses, logs, trace, counters | No private root, secret, prompt, or PII; actual metrics or unknown. |
| MT15 | Regression | Ruff, pytest, Research/Movie OpenAPI and health preserved. |
| MT16 | Closed browser and remote demo | Full flow, HTTPS, gateway, digest, one-process check. |
| MT17 | LLM/store bounds under load | Limits hold; measure latency and Research impact against a threshold agreed before release. |

Release requires all applicable MT01–17 evidence, green CI, demo instructions, feature flag and limitations documented. `NOT_RUN` on a mandatory release gate blocks release. Offline engine/API milestones can complete earlier. CI uses fakes, never a paid provider; live smoke requires an agreed budget.
