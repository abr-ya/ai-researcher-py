# Design

## Context

See [proposal.md](proposal.md) for motivation. The current `demo/` SPA has tester sign-in, same-origin gateway delivery and development-only fixture previews. `app/api/demo/session.py` resolves an active or suspended tester from the signed cookie; `app/main.py` applies the upstream API-key dependency to the demo router. The provider-neutral synchronous LLM adapter and offline fake already exist. Production uses one Uvicorn process; the database is external Neon and schema changes use Alembic. `ops/deploy.sh` requires a dev-branch rollback-compatibility proof before applying a new schema on an existing deployment.

## Goals / Non-Goals

**Goals:**
- Prove one real, server-defined model question through the protected demo path, with bounded cost and response.
- Attribute each admitted attempt to the verified tester, survive process restarts, and show only that tester's recent records and usage totals.
- Keep the existing API/service/repository boundaries and preserve Research, Movie, sign-in and fixture behavior.

**Non-Goals:**
- Learner-entered prompts, step checking, Math Tutor product sessions, model tools, new user accounts or a general chat endpoint.
- Changing the provider contract, Nginx routing, GitHub release workflows or the host's SSH/firewall policy.

## Decisions

### 1. Route and authorization

Add `POST` and `GET /api/demo/v1/model-smoke` under the existing demo router. Both reuse the API-key dependency and `require_demo_session`; the application service receives the verified tester ID, never a browser-supplied owner. A suspended tester receives the existing `200` suspended notice without model work or records. A revoked/expired/missing session gets the existing `401`. The independent `DEMO_MODEL_SMOKE_ENABLED` flag defaults to false and makes both routes return `404` while disabled. If enabled but the LLM is not configured, POST returns a fixed `503` before reservation.

POST accepts an empty strict JSON object. A non-empty body is `422`. It checks an exact Origin against the configured `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN`; production requires the public HTTPS origin and local development may explicitly set a loopback origin. GET returns the server's fixed question ID/text, own records and own totals. No CORS wildcard or browser API key is added. Reusing the existing gateway and session dependency is simpler than a new authentication channel; Origin validation adds a second boundary for this paid cookie-authenticated mutation.

### 2. One bounded provider call

Use a server constant question ID and short Russian question: “Что означает знак равенства в уравнении? Ответь одним коротким предложением.” The client reads that text from GET; it cannot change the prompt. The service builds one text-only `LLMRequest` from the existing configured provider. The effective per-call timeout is capped at eight seconds, output at 128 tokens, and there is no retry or tool declaration. The answer is accepted only if non-empty and at most 1,000 characters; invalid/over-limit output becomes a safe failure and is never stored. This is a technical model smoke, not tutoring evidence. The old equation-solving sample remains a development fixture until the UI is updated to use the server question for live mode.

The model adapter is created per call and closed after use, following the Movie service's ownership pattern. Provider errors map to a fixed `503` response and a failed record; no provider payload or exception text reaches the client or logs.

### 3. Durable budget without a transaction across model I/O

Add one `demo_model_interactions` table through Alembic: UUID ID, foreign key to `demo_testers.id`, fixed question ID, `reserved|succeeded|failed` outcome, nullable bounded answer and nullable input/output token counts, UTC started/completed timestamps and bounded duration. A record is inserted as `reserved` before calling the provider, so crashes and failures consume budget. The repository serializes admission with a PostgreSQL transaction-level advisory lock: count all prior attempts globally and for the verified tester, reject once either cap is reached, then insert and commit. Defaults are three lifetime attempts per tester and 20 lifetime attempts globally. These small hard caps are intentionally conservative and survive restarts. A cap refusal uses `429` and the existing `http_error` fallback code; no global error-contract change is needed.

At most one model call is in flight globally. Admission checks non-stale reserved attempts under the same short lock; a reserved attempt older than 30 seconds is finalized as failed before the check. The provider call happens after the reservation transaction commits, and a separate short transaction stores its result. If the final commit fails, return a fixed `503` and never show an unrecorded answer; the reservation still counts and is reconciled as failed later. This avoids holding a database transaction during network I/O. A non-blocking refusal is preferable to a request queue on the shared single-process VPS.

### 4. Ownership, history and usage

The repository filters history by `tester_id`, newest first, capped at the per-tester attempt limit. GET returns `fixed_question`, `items`, `total` and `usage_totals`. Totals sum only reported counts and include an unknown-usage count; absent counts remain null rather than becoming zero. A reserved record still in flight appears as pending with no answer; stale reservations appear failed after reconciliation. No raw prompt, tester secret, cookie, provider error or response beyond the bounded answer is persisted. The API layer owns response schemas and the service owns admission/call rules; only the repository touches SQLAlchemy.

### 5. Client and verification

Keep fixture controls in development mode. In the authenticated production view, show the fixed question from GET, a single real-call button, pending/result/failure states, reported or unknown usage, own recent records and totals. Render model text as escaped React text; block duplicate submits; refresh history after both success and safe failure. Session changes reuse the existing signed-in/suspended/signed-out flow.

Offline tests use the fake provider and disposable PostgreSQL migration path. Cover ownership, caps, concurrent admission, stale reservation, provider failure, no secret/log leakage, unchanged Research/Movie/session contracts, client states and build. A bounded live call and hosted acceptance require explicit operator action and budget; they are never part of CI.

## Risks / Trade-offs

- **Short tester keys are still plaintext demo credentials** → Keep the existing invited-only, expiring access policy; do not broaden enrollment in this change.
- **A crash after reservation consumes one of only 20 calls** → This is deliberate fail-closed accounting; stale reservations become failed and the operator can review records before changing a cap.
- **The model may return inappropriate text** → Use a fixed benign prompt, short output and closed supervised demo; do not present this as Math Tutor product teaching.
- **The production provider may be unreachable or usage may be absent** → The UI shows a safe failure/unknown usage; offline fake tests remain deterministic, and the live gate records the actual result.
- **A schema change can block automatic deployment** → Prove compatibility on Neon dev, use the guarded manual digest release with `--rollback-compatible` when required, then verify the API before publishing the new demo artifact. Do not assume a green CI run migrated production.

## Migration Plan

1. Merge no code before the planning and implementation gates. Add the table through an additive Alembic revision; test new and previous API images against the migrated dev schema. The old image ignores the new table.
2. Before the approved production cutover, the operator confirms the development compatibility proof and budget, then uses the documented guarded digest deployment for the API migration. No agent runs VPS commands. Verify readiness and existing API/demo behavior with the flag still off.
3. The operator sets `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN` to the public HTTPS origin and enables `DEMO_MODEL_SMOKE_ENABLED` in the VPS environment, then recreates the API container through the documented locked procedure. Publish the compatible demo artifact by the existing React release channel.
4. With two invited testers, run one or two budgeted real actions, verify owner-isolated records/usage and the revoked-access/limit cases, then record API digest, demo SHA, UTC times and redacted results. Exercise the existing demo pointer rollback; verify API and database invariants. Complete or reference `ops-022` selective-release readiness before declaring hosted acceptance.
5. On a failure, disable the flag first. Restore the prior demo pointer and previous API digest only after confirming schema compatibility; do not downgrade the database. Leave reserved attempts counted and inspect them through safe operator diagnostics.
