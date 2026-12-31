# Math Tutor — Product Vision

**Track:** Product · **Current version:** 0.1 (release pending) · **Next version:** 0.2 learner UX (local UX complete in archived `feature-039`; hosted release pending) · **Date:** 2026-12-31

## Problem and product

A learner in grades 5–6 who gets stuck on a step in an equation needs a patient guide, not an answer key. They should be able to try a transformation, get reliable feedback, ask why it works, and request a hint. Adults may also use the exercise. This is neither a replacement for a teacher nor proof of mastery of the school curriculum.

The core flow is: choose a level, receive an equation, submit a transformed equality, ask a question or request a hint when needed, submit `x = number` independently, receive confirmation only after verification, and start another exercise.

For example, with `2x + 4 = 16`, the learner may ask how to begin. The tutor asks which operation reverses addition and what must happen to both sides. It accepts `2x = 12`, asks how to remove the coefficient, explains why division of both sides by the same nonzero number preserves equality, and confirms `x = 6` only after the learner submits it.

## Teaching rules

- Do not reveal the answer, an evaluated next equality, or a full solution before the learner submits a verified final answer, even through a request in another language, code, or encoded text.
- Give one guiding question or hint at a time, progressing from a general rule to an operation on both sides without doing the arithmetic. Accept alternative correct paths. Do not praise a wrong step or judge the learner personally.
- Explain concepts in plain Russian, including that a fraction bar means division and that applying the same permitted operation to both sides preserves equality.
- Do not ask for a name, school, age, contact details, or grades. The first demo is closed and used by adults or under supervision. Opening it to children requires a separate privacy, content, and operations review.
- Keep questions outside the supported subject anchored to the current equation; do not present the product as a universal tutor.

## Place in AI Researcher

Reuse FastAPI, the existing tool-capable `LLMProvider`, configuration, authorization, tests, CI, and deployment. A safe, exact SymPy-backed Math Engine generates and checks equalities from a bounded validated AST. Tutor policy decides the allowed teaching action. Three Math-owned typed tools expose only safe, session-bound pedagogical/verdict categories; the live question path must demonstrate model-selected `analyze_equation`. The LLM selects only approved explanation intents, and public text comes from reviewed Russian templates. The deterministic engine remains the sole judge of correctness and completion.

Keep Math Tutor independent of Research persistence, Movie Research, TMDB, web search, the movie tool loop, and Redis. Add routes without changing existing Research or Movie contracts. Extend the existing protected `demo/` React SPA and gateway with a Math Tutor view; a later Next.js Blog can use the same REST contract through its own protected server gateway.

## Product versions

| Version | Learner value |
|---|---|
| 0.1 — release pending | Simple one-variable linear equations with integer answers, including `x/k`; hints, questions, and checked steps. |
| 0.2 - in progress (local UX; hosted release pending) | A clear learner journey in the protected demo: choose an exercise, work through it, get help, finish and continue. See the [v0.2 learner UX backlog](mvp-0.2-learner-ux-backlog.md). |
| Later, version unassigned | Full fraction work and rational answers; percentages, ratios, proportions and word problems. |
| Later, version unassigned | Durable history, error analysis, adaptive difficulty and visual explanations; dependent on separate learner identity and progress decisions. |

These version scopes are product design choices, not claims about exact school curriculum. The UX-first v0.2 sequence completed local learner UX in archived `feature-039-math-tutor-learner-ux` and does not change the v0.1 release gate. Identity and seamless access with the owner's Next.js Blog, plus durable Learning Progress, require separate design decisions. No CAP number is assigned yet. Promotion of individual changes still follows the one-active-change rule.

## Success measures

Use a fixed corpus to measure correct and incorrect step classification and answer leakage; record whether learners finish exercises in a manual demo; measure question duration, tokens, and cost when available. Do not claim learning gains without a separate study. Release requires the [MVP acceptance](mvp-0.1.md), reproducible protected demo, and Research/Movie regression checks.
