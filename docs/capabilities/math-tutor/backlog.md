# Math Tutor v0.1 — Product Backlog

**Status:** Proposed · **Track:** Product · **Prefix:** `MATH`. These are product tasks, not OpenSpec change IDs. The [scope and MT acceptance matrix](mvp-0.1.md) define the product gate. Estimates are rough active hours for a familiar repository, not a release commitment.

For checkbox progress across changes, use the [MVP development todo](mvp-0.1-todo.md).
The [technical UI sprint](technical-ui-sprint.md) is proposed ahead of this product backlog to validate invited-tester access, hosting, a fixed model call, and attributed persistence. Its acceptance does not satisfy the MT product criteria.

| ID | Outcome | Depends on | Acceptance | Hours |
|---|---|---|---|---:|
| MATH-001 | Confirm current code, contracts, topology, priority, and change slot | — | Record SHA, auth/LLM/UI/worker facts, reuse and gaps, baseline | 1–2 |
| MATH-002 | Restricted exact parser | 001 | Grammar, `Fraction`, size/security bounds; MT04–07 | 2–3 |
| MATH-003 | Generator and equivalence engine | 002 | Seeded tests, alternate valid steps and completion; MT01–07 | 1–2 |
| MATH-004 | Session store and tutor policy | 003 | TTL/cap/secret/revision, safe hints and fallback; MT08,12–13 | 2–3 |
| MATH-005 | FastAPI schemas and routes | 004 | Three new routes, existing auth and error envelope; offline curl demo | 1–2 |
| MATH-006 | LLM question intent adapter | 005 | Text provider/fake, bounded catalog, safe fallback; MT09–11 | 1–2 |
| MATH-007 | Quotas and safe observations | 005–006 | MT14,17; no private data; unknown usage/cost remains unknown | 1–2 |
| MATH-008 | React demo page and protected gateway | 005–006, demo infrastructure | Full browser flow, no backend key or answer leakage | 2–3* |
| MATH-009 | Integration and acceptance | 007–008 | MT01–17, regression, OpenAPI, browser, approved live smoke | 2–3 |
| MATH-010 | Review, release, closure | 009 | CI, approved merge, HTTPS/digest smoke, release evidence, archive | 1–2 |

*The original 2–3 hour UI estimate assumes an existing protected gateway. The current repository has a proposed local Movie React client only; gateway, hosting, quota, and release work need their own estimates and change proposals. The original 14–24 hour total and 2–4 day calendar therefore cannot be used as a credible end-to-end date. Keep the offline engine and API as the first demonstrable milestone while the UI path is prepared.

## Fastest dependency path

1. Complete the [technical UI sprint](technical-ui-sprint.md) first. Reuse `feature-027-movie-demo-local-client` only if its shell is already available; Movie-specific functionality is not required for the Tutor technical milestone.
2. Build the pure math engine and offline API in change-sized slices. Keep the existing Research and Movie contracts untouched. The current production container uses one Uvicorn process; verify that the deployed service still has one replica before enabling in-memory sessions.
3. Implement a production same-origin gateway, authentication, rate limits, budget, static UI release and rollback through reviewed changes. Movie's proposed DMO-005–007 cover similar infrastructure, but their scope is not yet implemented and must explicitly admit Tutor paths before reuse. A local Vite proxy is not a production gateway.
4. Run closed browser acceptance, bounded paid LLM smoke, and Research/Movie regression. Enable the flag only after these gates pass. Merge to `master` is an explicit owner action and triggers the existing automatic API release.

The OpenSpec backlog holds separate proposed changes for the engine/API, Tutor browser page, and hosted gateway/release path. Promote only one change at a time. The original temporary draft has been removed; the product documents and proposed backlog rows are the retained planning input.

## Deferred product work

MATH-101 full fraction arithmetic and rational answers; MATH-102 percentages and proportions; MATH-103 adaptive generator; MATH-104 durable history and PostgreSQL ownership; MATH-105 teacher view; MATH-106 controlled open-ended explanations after leakage evaluation; MATH-107 public access/privacy/safety and multiworker scaling. Prioritize after closed-demo evidence.
