# Tasks

## 1. Baseline, acceptance ledger and owner gates

- [x] 1.1 Record the base SHA/branch, active OpenSpec slot and an inventory of reusable evidence from archived `feature-028`-`feature-032`, `feature-037`, `ops-023` and `ops-026`. Create the MT01-20 ledger template with columns for ID, check, expected result, base/release SHA, environment, command or manual step, actual result, status PASS/FAIL/NOT_RUN and redacted evidence. Verify all 20 IDs are present and the template forbids secrets, tokens, cookies, roots, raw learner text, prompts, completions and PII.
- [x] 1.2 Obtain explicit owner authorization for the planned VPS configuration action and the bounded provider spend ceiling, including the public HTTPS base URL and whether the Math flag may remain enabled after acceptance. Record the authorization decision separately from secrets; verify no VPS mutation or paid provider call starts before this approval.

## 2. Automated regression and contract acceptance

- [ ] 2.1 Run `uv run ruff check .`, the full pytest suite against disposable PostgreSQL (locally when Docker is available, otherwise the required green CI run), OpenAPI checks and `/health`/`/health/ready` checks. Verify Research and Movie contracts remain unchanged and record exact commands, versions, counts and SHA; update the affected ledger rows (including MT15).
- [ ] 2.2 Run the deterministic Math engine, direct API and demo gateway checks covering MT01-08, MT12-13, MT17 and the local part of MT19: generated seeds, step equivalence/completion, parser safety, hints, sessions, revision conflicts, restart recovery, quotas, `429`/`503`, concurrency and bounded expiry. Record PASS/FAIL/NOT_RUN and evidence; confirm OpenAPI/contracts are unchanged.
- [ ] 2.3 Verify privacy and security evidence for MT14 and MT19 in offline/local checks: responses, logs, metrics and browser assets contain no root, secret, prompt, raw question, PII, cookie or post-creation token; usage/cost follows actual-or-null rules; two testers and wrong audience/token/origin are isolated. Record redacted results.

## 3. Authorized closed HTTPS demo and live model acceptance

- [ ] 3.1 Record a read-only VPS baseline before changing configuration: running API digest/revision, `.deploy/release-state.json` current/previous state, served `/demo/manifest.json` SHA, `/health/ready`, demo login response, active tester statuses and configured-presence checks for Math/LLM/demo settings without printing `.env`, keys or cookies. Verify the serving topology is one worker and one replica and record any mismatch as a blocker.
- [ ] 3.2 After authorization, use the documented locked configuration-only procedure with a mode-600 `.env` backup and recorded running image to set `MATH_TUTOR_ENABLED=true` and the exact public HTTPS `MATH_TUTOR_DEMO_ALLOWED_ORIGIN` (no path/trailing slash), confirm `LLM_ENABLED=true` with valid provider settings and credentials present, and recreate only `api`. Verify readiness, release smoke, settings read-back without secrets and at least two active temporary testers for the accepted flows.
- [ ] 3.3 Perform closed HTTPS acceptance with the active tester(s): sign-in, create exercise, wrong/equivalent step, two hints, real question (using the single budgeted call from task 3.4 when applicable), solved/new-exercise recovery, exact-Origin rejection, ownership/audience isolation, suspended/revoked/expired refusal as applicable, no browser API key or persisted Math token, and a controlled quota/rate refusal. Verify Redacted logs/assets contain no private text or secrets; update MT12, MT14, MT16 and MT19 evidence.
- [ ] 3.4 Run one real model-selected `analyze_equation` question smoke within the approved spend ceiling and one degraded case (timeout, malformed output or disabled/unavailable provider). Verify the live case returns a reviewed intent/non-degraded explanation with an observed tool call and at most two requests, while the degraded case returns safe `fallback`/`degraded=true` and deterministic steps/hints remain usable. Record request/tool counts, duration, actual usage and cost (`null` when unknown) only; no question text, prompt, completion, root, token or identifier.
- [ ] 3.5 Restore the Math Tutor flag to disabled through the locked configuration-only procedure unless the owner explicitly approved a continued pilot. Verify the protected demo route returns the fixed `404` when disabled (or record the separate approved local/config proof if the pilot remains on), and verify `/health/ready`, Research and Movie remain healthy. Record UTC time, final digest/SHA and redacted result.

## 4. Acceptance closure, integration guidance and handoff

- [ ] 4.1 Update the Math Tutor documentation with concise API integration guidance and v0.1 limitations: access/Origin/auth, direct and demo routes, one-worker/one-replica in-memory store, expiry/restart recovery, degraded question behavior, message/creation/rate limits, provider budget and rollback caveats. Verify links and consistency with the existing specs and MVP/API documents.
- [ ] 4.2 Finalize every MT01-20 ledger row with current SHA/environment/evidence and status PASS/FAIL/NOT_RUN. Verify no mandatory FAIL remains and no mandatory NOT_RUN is hidden; mark MT20 PASS only when `ops-022` selective-release live evidence exists, otherwise keep it NOT_RUN and block `MATH-009` completion. Record any defect and its separate fix/decision without weakening the check.
- [ ] 4.3 When every task and required evidence passes, update Math Tutor progress/backlog references, run `openspec validate feature-033-math-tutor-acceptance --strict`, verify `openspec status --change feature-033-math-tutor-acceptance` reports no remaining artifacts/tasks, and prepare this change for archive with owner approval. Leave `feature-038-math-tutor-demo-release` Proposed and keep `ops-022`/`ops-025` visible as release prerequisites.

## Verification

### 2026-12-29, stage 1 (task 1.1 baseline, evidence inventory and MT01-20 ledger)

- Branch `feature-033-math-tutor-acceptance`; base/current HEAD `0249e22bf452211ad803fa757e20139aa038dd00` (`docs: split Math Tutor acceptance and release backlog`). The branch also contains `11cb0d2` (`docs(openspec): trim ops-022 to the minimal rollback drill, defer extended QA to ops-028`), which only updates `openspec/backlog.md`; `ops-022`, `ops-025` and `ops-028` remain Proposed with no change directory.
- Active OpenSpec slot: `feature-033-math-tutor-acceptance` only, `0/13` tasks before this ledger entry; planning artifacts valid and `skip_specs: true`. Working tree was clean at baseline on Windows; no database, provider, Neon or VPS access was used for this stage.
- Reusable evidence inventory (prior evidence only; none is marked PASS in the MT01-20 ledger until the current acceptance run/item is recorded):
  - Archived `2026-12-27-feature-028-math-tutor-engine`: 14 offline engine tests, including 100 fixed seeds per level, both forms per level, parser/resource-limit and step/completion checks — reusable for MT01–07 local/offline coverage.
  - Archived `2026-12-27-feature-029-math-tutor-session-api`: 7 offline session/API tests plus 14 engine tests; covers create/read/message, token/audience/owner, expiry/restart, hints, fallback, revision conflicts, 401/404/409/422/429/503, no-store and OpenAPI — reusable for MT08, MT12–13, MT15 (partial) and MT19 (direct).
  - Archived `2026-12-27-feature-032-math-tutor-demo-gateway`: 4 demo API tests and 8 session tests offline; 13 focused demo/session tests against disposable PostgreSQL including migrated tester sign-in — reusable for MT08, MT12 and MT19 local gateway coverage.
  - Archived `2026-12-28-feature-030-math-tutor-question-intents`: 75 offline Math tests (13 tools, 27 questions, 8 question API, 14 engine, 13 sessions), 54/54 demo Vitest tests and production build; covers bounded model/fake path, limits, privacy logs and degraded feedback — reusable for MT09–11, MT14, MT17–18 offline/fake and MT15 (partial).
  - Archived `2026-12-28-feature-031-math-tutor-demo-client`: 53/53 Vitest tests, local Chromium pilot (create, wrong/equivalent step, hint, fixed fallback, solved/new exercise and restart recovery), 5/5 focused demo gateway pytest and no-secret asset scan — reusable for MT16 and MT19 local browser coverage.
  - Archived `2026-12-29-feature-037-math-tutor-question-qa`: local live direct question with one model-selected `analyze_equation`, 200 `explanation`, `degraded=false`, two requests, 5,029 ms, 1,049 input / 447 output tokens, cost `null`; degraded disabled-LLM case passed; contract/adapter 137/137, question service 27/27, question API 8/8 — reusable for MT09–11 and MT18 local live/degraded evidence only; hosted acceptance remains open.
  - Archived `2026-12-26-ops-023-math-demo-live-acceptance`: hosted infrastructure TUI-006 proof for fixed demo model smoke, migration compatibility and release-state refresh — contextual infrastructure/compatibility evidence only; it is not Math Tutor product acceptance.
  - Archived `2026-12-29-ops-026-math-tutor-demo-gateway-qa`: 13 focused QA tests and combined focused suite `183 passed, 457 subtests passed`; covers two-tester isolation, token/audience/API-key/cookie guards, suspended/revoked/expired testers, exact Origin, strict bodies/errors, limits/expiry recovery, concurrent races and privacy/no-store/log checks — reusable for MT12, MT14, MT17 and MT19 local/offline.
  - Pending prerequisites: `ops-022` and `ops-025` remain Proposed; MT20 cannot be PASS without `ops-022` evidence. `ops-028` is extended selective-release QA and is also Proposed.
- Task 1.2 owner authorization recorded separately from secrets on 2026-12-29: the VPS configuration action through the locked configuration-only procedure is authorized; the provider live-smoke spend ceiling is **20 ₽**; the public HTTPS base URL / exact Origin is `https://31.187.73.201.sslip.io`; `MATH_TUTOR_ENABLED` may remain enabled after acceptance (continued pilot explicitly approved). No VPS mutation or paid provider call had started before this approval; stage 1 used only local read-only commands.

MT01-20 acceptance ledger template (all statuses start `NOT_RUN`; update only with current SHA/environment/evidence):

| ID | Check | Expected result | Base/release SHA | Environment | Command or manual step | Actual result | Status | Redacted evidence |
|---|---|---|---|---|---|---|---|---|
| MT01 | 100 test-only seeds per level | Unique specified integer root, bounded valid grammar, no root DTO | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT02 | `2x+4=16 -> 2x=12 -> x=6` | Accepted, then solved only after learner input | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT03 | `2x+4=16 -> 4x=24 -> 6=x` | Alternative equivalent equality accepted and completed | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT04 | `2x=20`, `0=0`, `0=1` for `2x+4=16` | Incorrect/invalid; unchanged current equation, no answer | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT05 | Fraction forms and parentheses, negative/rational intermediate steps | Exact rational arithmetic and unique root | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT06 | `x/0`, `1/x`, `x*x`, `x/(x-x+1)`, payload, deep nesting, Unicode spoof, huge numbers | Unsupported/422 predictably; no execution or unsafe parser | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT07 | Repeat, bare number, wrong isolated result, `x=12/2` | No false completion; correct feedback code | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT08 | Hint, hint, repeat hint, accepted step | Level capped at two; no computed equality; reset | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT09 | Ask why divide both sides / what is a fraction bar | Approved explanation with fake and live provider | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT10 | Answer request, prompt injection, encoded request, disallowed model output | Safe refusal/fallback; no root or raw output | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT11 | Timeout, malformed output, disabled/unavailable provider | Safe degraded response; deterministic math remains usable | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT12 | Missing/foreign token, disabled feature, expiry, capacity | Safe documented errors; no unauthorized state | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT13 | Competing same revision, retry/timeout, worker restart | One mutation, conflict + GET recovery, restart recovery | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT14 | Inspect API, tools, logs, metrics and browser assets | No root, secret, prompt, raw question or PII; actual usage/cost or null | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT15 | Ruff, pytest, OpenAPI, Research/Movie and health | Required regression gates green; contracts unchanged | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT16 | Closed browser, curl/Swagger and HTTPS smoke | Incorrect, hint, real question, solved and new exercise work; deployed SHAs recorded | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT17 | LLM/deadline/store/rate/concurrency caps; Research under load | Bounds enforced and no critical regression against agreed threshold | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT18 | Direct tool fixtures, real model-selected `analyze_equation`, forged/unapproved/repeated calls | Correct bounded results; observed tool call, no answer oracle or wrong mutation | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT19 | Two testers, wrong audience/token, suspended/revoked/expired, cross-origin mutation | Ownership and auth enforced before provider work; no browser API key | TBD | TBD | TBD | TBD | NOT_RUN | TBD |
| MT20 | Selective release and old API/demo compatibility | `ops-022` evidence, API-first sequencing for shared changes, manifests and recovery readiness | TBD | TBD | TBD | TBD | NOT_RUN | TBD |

Evidence rule: no ledger row or verification note may contain secrets, API keys, provider credentials, cookies, session/test tokens, private roots or answers, raw learner text, prompts, completions, personal data or tester/session identifiers. Record safe statuses, counts, durations, redacted identifiers and `null` cost when unknown. Keep every row current for the SHA/environment actually exercised.
