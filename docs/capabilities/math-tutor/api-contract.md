# Math Tutor v0.1 — Draft REST API

**Status:** Direct API implemented in archived `feature-029`; the demo adapter is archived in `feature-032`; the local browser exercise pilot is verified in archived `feature-031`; the bounded model question path is defined in archived `feature-030` with offline verification, and its budgeted live smoke and manual QA passed in archived `feature-037-math-tutor-question-qa`; closed HTTPS acceptance evidence is recorded in archived `feature-033-math-tutor-acceptance` (MT01–19 PASS; MT20 was NOT_RUN at handoff and later passed in archived `ops-022`). Controlled release and closure (`feature-038`) are complete and archived. This is additive under `/api/v1`; Research and Movie contracts do not change. JSON is UTF-8. Examples are illustrative, not fixtures. Product progress is tracked in the [development todo](mvp-0.1-todo.md); each OpenSpec change `tasks.md` holds implementation steps.

## Operations and authentication

| Public method | Path | Purpose |
|---|---|---|
| `POST` 201 | `/api/v1/math-tutor/sessions` | Generate one exercise and return its independent session token once. |
| `GET` 200 | `/api/v1/math-tutor/sessions/{id}` | Read a safe session snapshot. |
| `POST` 200 | `/api/v1/math-tutor/sessions/{id}/messages` | Process one step, hint or question. |

The browser uses the same three logical operations through `/api/demo/v1/math-tutor/sessions`, `/api/demo/v1/math-tutor/sessions/{id}` and `/api/demo/v1/math-tutor/sessions/{id}/messages`. `feature-032` adds thin adapters over the same application service and schemas, not a second math implementation. The existing `/api/demo/v1/session` login contract remains unchanged. A signed-in tester can retain three unexpired demo sessions; a fourth create returns 429. A suspended tester receives the fixed 200 notice without a Math action.

All public routes require `X-API-Key`. Creation returns a separate cryptographically random `session_token` with at least 128 bits entropy. Subsequent reads and writes require `X-Math-Session-Token`; only its hash is stored and comparisons are constant-time. The shared API key is not a learner principal. A session is bound to the direct-API audience or the demo audience; tokens cannot cross audiences. The demo adapter requires an active verified tester session cookie, rechecks its database row on each action and binds sessions to that tester's stable ID, never a browser-supplied username. The Nginx gateway supplies `X-API-Key` server-side; the browser never receives or sends it.

Use `Cache-Control: no-store` on all product/session responses, including errors. Reject unknown schema fields. Cookie-authenticated mutations reject missing or untrusted `Origin` except an explicitly configured local development origin; do not enable wildcard CORS. Keep tokens out of URLs, logs and browser persistence.

For demo POST requests, configure `MATH_TUTOR_DEMO_ALLOWED_ORIGIN` to the exact HTTPS
origin of the demo gateway. Local development may explicitly use an HTTP loopback origin.
An empty, missing or different `Origin` returns 400 without creating or changing a session;
GET does not require `Origin`. The demo adapter requires both the gateway-supplied API key
and the signed tester cookie on every request. To smoke-test a protected HTTPS gateway
with a cookie jar already populated by `/api/demo/v1/session`:

```bash
curl -i "$BASE/api/demo/v1/math-tutor/sessions" \
  -H 'Content-Type: application/json' -H "Origin: $BASE" \
  -b "$COOKIE_JAR" -d '{"level":"standard"}'
```

The gateway inserts `X-API-Key`; a direct local API call needs the local test key in that
header. Keep the returned Math token private and send it as `X-Math-Session-Token` for
read/message requests. A browser needs HTTPS for the Secure demo cookie.

## Create and snapshot

Request: `{"level":"standard"}`. Allowed levels: `basic`, `standard` (default), `challenge`. No custom equation, answer or random seed is accepted.

Illustrative `201` response:

```json
{
  "session_token": "<opaque-secret-returned-once>",
  "session": {
    "id": "a4190bdb-7de8-45e9-9880-300b8b2df930",
    "capability": "math-tutor",
    "capability_version": "0.1",
    "level": "standard",
    "initial_equation": "2x + 4 = 16",
    "current_equation": "2x + 4 = 16",
    "status": "active",
    "revision": 0,
    "hint_level": 0,
    "remaining_messages": 40,
    "expires_at": "2026-12-28T14:00:00Z",
    "last_feedback": null
  }
}
```

`GET` returns `{"session":{...}}` without the token. Status is `active` or `solved`; UTC expiry uses server time. After completion, `current_equation` may contain only the learner's verified final equality. No answer key, grading evidence, provider output or full history is returned. There is no history endpoint; the client may keep a display-only conversation in browser memory.

## Messages and transitions

Every message has a nonnegative `expected_revision`. A step has one equality of at most 256 characters; a question has at most 512 characters; a hint has no text.

```json
{"type":"step","text":"2x=12","expected_revision":0}
{"type":"hint","expected_revision":1}
{"type":"question","text":"Почему нужно делить обе части?","expected_revision":2}
```

The response contains the same safe `session` snapshot as `GET`, with updated revision, remaining count, expiry and `last_feedback`. A feedback item has `code`, short reviewed Russian `message` and `degraded`. Step and hint codes are `accepted`, `incorrect`, `unsupported`, `no_progress`, `solved` and `hint`. A free question now returns `explanation`, `refuse_answer`, `off_topic` or `hint` (for `ask_hint`) with `degraded=false`, or the safe Russian `fallback` with `degraded=true` when the provider path fails, is disabled, or returns invalid output. It consumes one turn and never echoes or stores the question text. Provider failure/invalid output or quota fallback uses `degraded=true`; ordinary out-of-scope redirection (`off_topic`) is not degraded. Raw model output and malformed learner input are never echoed.

Every processed step, hint or question increments revision once and consumes one message, including incorrect steps and fallbacks. Only accepted/solved updates `current_equation`; accepted resets hint level. Hint level stops at two; a question classified `ask_hint` follows the same cap. Other questions leave it unchanged. Solved sessions are terminal for messages but readable until expiry. Deterministic step checking and hints work while the LLM is disabled/unavailable.

Serialize mutations per session and compare `expected_revision` under the lock/reservation. Do not hold a global store lock during provider I/O. On stale revision or ambiguous timeout, `GET` first and let the client retry deliberately. Do not automatically replay mutations. A restart loses in-memory sessions; the UI offers a new exercise.

## Draft error mapping

Use the platform envelope `{"error":{"code":"...","message":"..."}}`, with optional `details` and no top-level `request_id`. Existing [published API errors](../../api-contract.md) and [error spec](../../../openspec/specs/error-contract/spec.md) remain authoritative. New Math Tutor statuses use this envelope; the direct API retains the existing `http_error` fallback code for 409 and 429. Demo suspension keeps the published safe `200 status=suspended` notice on a protected demo route and skips the product action.

| Status | Proposed condition |
|---|---|
| 400 | Demo mutation has no configured, missing or untrusted `Origin`. |
| 401 | Existing API key or demo tester authentication fails. |
| 404 | Feature disabled, unknown/evicted session, missing/wrong token, foreign tester or wrong audience; do not disclose state. |
| 409 | Stale revision, concurrent in-flight mutation or mutation of a solved session; client GETs to reconcile. |
| 422 | Invalid schema or oversized input. A well-formed step outside the supported math grammar returns 200 `unsupported`. |
| 429 | Exhausted per-session message budget, three retained demo sessions for one tester, or the per-tester/global per-minute question rate limit. |
| 503 | Session store unavailable/capacity; a model outage returns safe degraded 200 when the service can still respond. |

`feature-029` uses the existing `http_error` envelope code for 409 and 429, 404 for expired sessions, 503 for retained-session capacity and 429 for exhausted message budget. `feature-030` adds the per-minute question-rate 429 with the same `http_error` envelope code and a question-rate message, after authorization/revision validation and without consuming a turn or calling the provider. It does not introduce 403 or 410 or change the current demo smoke 429 contract. Demo-specific checks are settled in `feature-032`. No unbounded tombstone store. Unexpected failures use the generic safe handler without stack traces, SQL, provider text or secrets.

## Provider and browser integration

After the first browser pilot, `feature-030` adds the internal Math tools; they are not HTTP endpoints. `analyze_equation`, `validate_step` and `check_solution` have strict empty-object argument schemas; actual session and step are server context, not model arguments. See the [MVP scope](mvp-0.1.md) for tool policy and bounds. On question turns the provider normally sees only `analyze_equation`; the other two handlers are tested directly and do not replace the deterministic pre-commit verdict. A model-selected tool continuation may use at most two model requests and one tool call per question; only a validated intent maps to a reviewed template. `analyze_equation` reports the safe category plus four boolean structural flags (`fractions`, `parentheses`, `variable_both_sides`, `negative`), and the provider prompt includes that bounded profile alongside the level and question; equation text, coefficients, numbers, root, evaluated next equality, token, tester identity and history are never sent. Operation-choice questions can use the reviewed intents `multiply_both_sides`, `divide_both_sides` and `move_term`, which return general rule-based Russian guidance and deliberately do not echo equation-specific numbers from the question.

The protected client runs inside the existing `/demo/` SPA, using same-origin `/api/demo/v1/math-tutor/*` routes. It keeps the Math token and conversation only in memory. It submits the latest revision, reconciles conflicts with `GET`, clears state on expiry/sign-out and renders escaped text. The session cookie stays HttpOnly; the API key remains in the gateway. No clean `/demo/math-tutor` deep link is promised without a separate routing decision.

For development smoke, create a session with `X-API-Key`, keep the returned ID/token private, read it and post a hint with `expected_revision:0`. Solve the generated equation rather than assuming this illustrative example. Test wrong/alternate steps, question handling and final confirmation. Use seeded generation only in tests. A future Next.js client uses an authorized server-side gateway/BFF, keeps the upstream API key server-side and propagates the independent Math session token safely; implementing that client is outside v0.1.

## Integration guidance and v0.1 limitations

- **Enablement and configuration.** `MATH_TUTOR_ENABLED=false` is the default; enable it through the documented locked configuration-only procedure before any release or pilot. The demo gateway also requires the exact public HTTPS `MATH_TUTOR_DEMO_ALLOWED_ORIGIN` (no path or trailing slash), `DEMO_SESSION_SECRET` for signed tester cookies, and the gateway-injected `API_KEY`. Direct API callers need `X-API-Key`; browser demo callers rely on the signed `HttpOnly`/`Secure`/`SameSite=Lax` tester cookie plus the gateway-supplied key. Questions need `LLM_ENABLED=true` with valid provider settings; deterministic steps and hints remain available when the provider is disabled or unavailable.
- **Routes and isolation.** Direct operations live under `/api/v1/math-tutor/sessions` and demo operations under `/api/demo/v1/math-tutor/sessions`; they share one application service and schema, not state ownership. Demo sessions bind to the stable tester ID from the cookie/database row; direct and demo audiences cannot cross-read, and a missing, wrong, expired, foreign or cross-audience token returns the fixed `404` without revealing whether a session exists. Demo POSTs require the exact configured `Origin`; missing or foreign `Origin` returns `400`. Keep the session token out of URLs, browser storage, logs and rendered output.
- **One worker, one replica and process-local state.** Sessions, rate windows and the two model-call semaphore live in process memory. Run exactly one API replica with one uvicorn worker; do not scale out, load-balance across processes or use multiple workers while this store is in use. Expanding to a shared store requires a separate approved change.
- **Expiry, restart and conflict recovery.** A session expires after 60 minutes idle or two hours absolute, whichever comes first; `GET` then returns `404`. Each session allows 40 processed messages, the process holds at most 100 active sessions, and one tester retains at most three demo sessions (a fourth creation returns `429`). `409` means a stale revision, a concurrent mutation or a solved-session mutation: re-read with `GET` and let the learner retry deliberately; never replay a mutation automatically. A worker restart or redeploy discards active sessions, so the client should offer a new exercise and create a fresh session. Solved sessions stay readable until expiry but reject further messages.
- **Questions, limits and budget.** A question is at most 512 characters; provider-bound turns are limited to 10 per minute per tester and 30 per minute globally, with two concurrent model calls and at most two model requests plus one tool call per question. The provider receives the bounded question, level, safe category and four boolean structural flags (`fractions`, `parentheses`, `variable_both_sides`, `negative`), never equation text, coefficients, numbers, root, token, tester identity or history. Operation-choice replies use the reviewed `multiply_both_sides`, `divide_both_sides` or `move_term` templates and never echo equation-specific numbers. The provider path has an 8-second deadline inside a 12-second application deadline, a 512-token output cap per request and no automatic retries. Local answer refusals do not call the provider or consume rate budget. Disabled, unavailable, timed-out, malformed or disallowed provider output returns `200` with the fixed Russian `fallback` and `degraded=true`; it consumes one turn and revision and never echoes the question, prompt or raw model output. Deterministic step checking and hints still work.
- **Privacy and observations.** Logs record only the allowlisted `math_tutor_question` metadata (`event`, `outcome`, `degraded`, `model_requests`, `tool_calls`, `duration_ms`, `input_tokens`, `output_tokens`, `cost`); cost is `null` unless a verified model tariff and actual usage are known, never assumed zero. Never log or return the root, raw question, prompt, completion, token, cookie, secret, PII or private equation. The standard request access log may contain the requested path, including a session identifier; treat request logs accordingly and do not copy identifiers into evidence.
- **Rollback and release caveats.** Disabling `MATH_TUTOR_ENABLED` (or removing the exact demo Origin) and recreating only `api` returns the fixed `404` on protected Math routes, clears in-memory sessions and leaves Research, Movie and the database schema untouched; no Math migration is required. Keep the API, demo assets and Nginx gateway compatible during any rollout, because the old UI must tolerate an unavailable Math API. The selective-release rollback drill and transferred MT20 evidence passed in archived `ops-022` on 2027-01-01; post-release QA passed in archived `ops-025`. Archived `feature-038` records the final release decision, hosted smoke evidence and product closure. The redacted MT01–20 acceptance ledger lives in [the archived `feature-033` ledger](../../../openspec/changes/archive/2026-12-29-feature-033-math-tutor-acceptance/tasks.md); later MT20 evidence is recorded in archived `ops-022`.
