# Math Tutor v0.1 — Draft REST API

**Status:** Proposed, not a published contract. Confirm exact bodies and error mappings in an OpenSpec delta before implementation. New routes are additive under `/api/v1`; the Research and Movie APIs do not change. JSON is UTF-8. Examples are illustrative, not fixtures.

| Method | Path | Purpose |
|---|---|---|
| `POST` 201 | `/api/v1/math-tutor/sessions` | Create an exercise. |
| `GET` 200 | `/api/v1/math-tutor/sessions/{id}` | Read a safe session snapshot. |
| `POST` 200 | `/api/v1/math-tutor/sessions/{id}/messages` | Check a step, request a hint, or ask a question. |

All routes require the existing `X-API-Key`. Create returns a separate cryptographically random session secret with at least 128 bits of entropy. Subsequent reads and writes require the provisional `X-Math-Session-Token` header. Store only its hash, compare in constant time, and return no session data for an invalid secret. The shared API key does not establish individual ownership; add a stable principal check only if one is introduced. Use `Cache-Control: no-store` on successes and errors. The gateway holds the upstream key; the browser never receives it.

## Create and snapshot

Request: `{"level":"standard"}`. Allowed levels: `basic`, `standard` (default), `challenge`. Reject unknown fields according to the final schema. No custom equation, answer, or seed is accepted.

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
    "expires_at": "2026-12-22T13:00:00Z",
    "last_feedback": null
  }
}
```

`GET` returns `{"session": {...}}` and never returns the secret. Status is `active` or `solved`; UTC expiry uses server time. After completion, `current_equation` may contain only the learner's verified final equality. There is no history endpoint; the client may keep a display-only conversation in browser memory.

## Messages and transitions

Every message carries nonnegative `expected_revision`. A step has one equality of at most 256 characters; a question has at most 512 characters; a hint has no text.

```json
{"type":"step","text":"2x=12","expected_revision":0}
```

```json
{"type":"hint","expected_revision":1}
```

```json
{"type":"question","text":"Why divide both sides?","expected_revision":2}
```

The response contains the same safe `session` snapshot as `GET`, with updated `revision`, `remaining_messages`, expiry, and `last_feedback`. A feedback item has `code`, Russian `message`, and `degraded`. Codes proposed: `accepted`, `incorrect`, `unsupported`, `no_progress`, `solved`, `hint`, `explanation`, `refuse_answer`, `off_topic`, `fallback`. `degraded=true` means provider failure, invalid output, or quota fallback; an ordinary out-of-scope question is not degraded. Raw model output and malformed learner input are never echoed. A supported but incorrect step returns HTTP 200 with feedback; invalid request shape or oversize text returns 422.

Each processed step, hint, or question increments the revision and consumes one message, including incorrect steps and fallbacks. Only an accepted or solved step updates `current_equation`; an accepted step resets `hint_level`. Hint level stops at two; a question classified `ask_hint` follows the same policy. Other questions leave it unchanged. Solved sessions are terminal for messages, but readable until expiry.

Serialize mutation per session; compare `expected_revision` before applying it and commit the snapshot atomically. Do not hold a global store lock during provider I/O. On stale revision, return 409 and let the client `GET` before an intentional retry. Do not automatically replay a mutation after an ambiguous timeout. A new session replaces the old browser secret; the old session expires naturally.

## Draft error mapping

Use the platform envelope `{"error":{"code":"...","message":"..."}}` exactly; do not add a top-level `request_id`. The existing status-to-code convention is in [the published API contract](../../api-contract.md) and [error spec](../../../openspec/specs/error-contract/spec.md). Any new 409, 410, or 429 behavior needs an explicit spec delta and matching handler/tests.

| Status | Condition |
|---|---|
| 401 | Existing API key authorization fails. |
| 404 | Feature disabled, unknown session, or missing/wrong session secret. |
| 409 | Stale revision or a message on a solved session. |
| 410 | Expired session only if its valid secret can be checked against a bounded tombstone; otherwise 404. |
| 422 | Invalid schema or oversized input. |
| 429 | An agreed create/message quota or per-session message cap is reached. |
| 503 | Store capacity or service unavailable. |

Exact codes, the per-session cap status, and whether 410 is useful remain decisions for the first API proposal. No unbounded tombstone store. An LLM failure yields a safe fallback when possible, not a 5xx. Unexpected failures use the generic error handler without stack traces, secrets, or provider text.

## Browser and smoke integration

Proposed browser route: `/math-tutor` inside the planned React demo module. Keep the session secret and conversation only in memory. Submit the latest revision; on 409 fetch the server snapshot and let the user retry deliberately. On expiry or restart, clear the secret and offer a new exercise. Render equations and feedback as escaped text; never use raw HTML. The client must not calculate or contain the expected solution.

For development smoke, create a session with `X-API-Key` and `{"level":"standard"}`, keep returned ID/secret private, then `GET` and post a hint with `X-Math-Session-Token` and `expected_revision:0`. Solve the generated equation rather than assuming the illustrative example. Check incorrect and alternate steps, question fallback, and final confirmation. Use an internal seeded generator for tests only. Operational observations may include request ID, duration, outcome, call count and provider-reported usage; unknown cost remains null, and no student text, root, secret, prompt or raw provider output is recorded.
