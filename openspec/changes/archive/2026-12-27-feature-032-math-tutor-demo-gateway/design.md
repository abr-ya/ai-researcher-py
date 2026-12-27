# Design

## Context

The direct Math routes in `app/api/v1/math_tutor.py` already use strict DTOs and an application-owned `MathTutorSessions` store. The store already checks token, audience, owner, expiry, and revision, but its creation admission has only a global cap. `app/api/demo/session.py` supplies a dependency that verifies the signed cookie and fetches the current tester row. The existing Nginx `/api/demo/` location injects the API key; `app/main.py` still requires that key on every demo router. See `proposal.md` for motivation and the new spec for required behavior.

## Goals / Non-Goals

**Goals:** Keep one Math session implementation and one set of wire schemas. Enforce tester ownership at the application service boundary and a small atomic per-tester creation cap. Make demo mutation requests fail closed on `Origin` without changing the existing login contract.

**Non-Goals:** A new database table, distributed quota, browser UI, model answer, Nginx location, provider call, or hosted enablement. The direct API remains available under its existing flag.

## Decisions

1. **Thin demo router.** Add a demo Math router under `/api/demo/v1` and mount it with the existing `require_api_key` dependency. Reuse `SessionCreate`, `SessionMessage`, and response models, then call the same `MathTutorSessions` instance with `audience="demo"` and `owner=tester.id`. Share or move only the small snapshot/error mapping needed by both routers; avoid a second service. The alternative, forwarding requests internally to the direct router, would make audience and owner enforcement fragile.
2. **Tester status before the product action.** Resolve `DemoTesterDependency` on each request, check `MATH_TUTOR_ENABLED`, and return the existing suspended notice before reading or mutating the store. A suspended create operation needs HTTP 200 rather than the normal 201. This follows the existing demo smoke pattern and preserves the published suspension contract.
3. **Atomic admission in the session store.** Within its existing creation guard, purge expired records, count retained `demo` records for that owner, reject a fourth with a dedicated limit error, then check global capacity and insert. Apply the limit only to demo sessions, with a fixed cap of three; direct sessions keep the current admission path. A route-local count or separate quota map would race or drift from the actual retained sessions. Process restart clears these counters with the store, consistent with the accepted one-worker topology.
4. **Separate exact Origin setting.** Add `MATH_TUTOR_DEMO_ALLOWED_ORIGIN`, default empty, validated as one exact origin (HTTPS hosted; explicitly configured HTTP localhost for local development). Require string equality on demo POST requests and fail closed with 400 if unset or mismatched. This avoids coupling Math access to `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN`, whose flag and deployment lifecycle are independent. GET remains protected by key, cookie, owner, and token but does not require `Origin`. The host must configure the new setting before demo Math mutations can work; direct Math calls do not depend on it.
5. **Privacy and error shape.** Extend the existing response middleware to `/api/demo/v1/math-tutor/`, including errors. Map the new per-tester limit to 429 and reuse the published error handler; keep 404 identical for missing/wrong token, foreign owner, and wrong audience. The demo router never logs body, token, or private exercise state.

## Risks / Trade-offs

- [Missing hosted Origin configuration] → The demo POST endpoints fail closed; document the exact environment value and have the operator set it before a later hosted pilot.
- [In-process quota resets on restart] → The admitted sessions reset too; keep the one-worker/one-replica constraint and treat shared persistence as a separate change if topology expands.
- [Cookie bypass or cross-tester leakage] → Reuse the current-row authentication dependency and pass stable tester ID into every store call. Keep one foreign-owner and one missing-Origin rejection in the local gate; defer the wider bypass/revocation matrix to `ops-026` before hosted release.
- [Response status mismatch for suspension] → Assert 200 plus the exact safe notice for suspended creation locally; `ops-026` covers the remaining operations and reactivation.

## Migration Plan

No schema or Nginx migration is required. Add the environment example and deployment note for `MATH_TUTOR_DEMO_ALLOWED_ORIGIN`; existing installations continue to serve direct Math and other demo routes. Before a hosted Math pilot, the operator sets the exact HTTPS origin in the VPS environment and runs the normal approved release; a rollback restores the previous API image and leaves existing schema intact. No VPS command is part of this change's local implementation gate.
