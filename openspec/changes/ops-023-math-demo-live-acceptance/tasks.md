# Tasks

## 1. Authorization, baseline and Neon dev proof

- [ ] 1.1 Obtain explicit owner authorization for Neon dev, VPS and paid-provider actions and the provider spend ceiling; record the target verified green `master` SHA(s), current production API SHA/digest, Alembic revision, current demo manifest SHA, `/health/ready`, release-state artifacts/trigger checksum and existing tester identifiers in a redacted baseline log; never record secrets or keys. Verify no VPS/paid action starts before this authorization.
- [ ] 1.2 Apply additive migration `20261226_0001` on the Neon **dev** branch only and prove both the candidate API image and the previously deployed API image serve against the migrated dev schema (`/health/ready`, Research/Movie behavior, demo sign-in/session and expected smoke-route behavior); record both digests/SHAs, schema revision, UTC times and redacted results. Stop on any incompatibility; never touch production Neon `main` in this proof.

## 2. Guarded API release with smoke disabled

- [ ] 2.1 From a clean `master` checkout with `DEMO_MODEL_SMOKE_ENABLED=false` in `/opt/ai-researcher/.env`, release the verified API digest through `ops/deploy.sh --rollback-compatible "$IMAGE_DIGEST"` after the dev proof; record digest, full SHA, Alembic revision, release state/log outcome, UTC and timings. Verify migration applied and production switched without downgrading data.
- [ ] 2.2 Verify `/health/ready`, existing Research/Movie and demo sign-in/session/page behavior, and that an authenticated active tester receives `404` from both model-smoke routes while the flag is off; verify no `demo_model_interactions` row or provider call was created. Stop and follow §8 recovery on any regression.

## 3. Activation, matching demo and testers

- [ ] 3.1 Through the §8 locked configuration-only procedure (mode-600 `.env` backup, recorded-image check, `--force-recreate api`, release smoke), configure the exact HTTPS Origin `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN=<PUBLIC_BASE_URL>` (no path/slash), `DEMO_MODEL_SMOKE_ENABLED=true`, `DEMO_MODEL_SMOKE_PER_TESTER_LIMIT=1` and `DEMO_MODEL_SMOKE_GLOBAL_LIMIT=2`; confirm `DEMO_SESSION_SECRET` is set and provider credentials/connectivity are valid without printing `.env` or container environment. Record change time/digest and verify routes are now available to an active tester.
- [ ] 3.2 Publish the matching verified demo build from the same green `master` SHA through the **React release** workflow; record requested/served SHA and UTC time, verify `/demo/manifest.json`, `/demo/login/`, assets, authenticated `/demo/` and that `GET /api/demo/v1/model-smoke` returns the fixed question before any `POST`.
- [ ] 3.3 Provision at least two dedicated temporary testers with a short lifetime via `ops/demo-testers.sh` on the VPS, deliver their keys out-of-band and record usernames only; verify list statuses and sign-in for both over HTTPS without recording keys or cookies.

## 4. Live TUI-006 acceptance and controls

- [ ] 4.1 With two testers in a browser over HTTPS, verify sign-in/page load, the fixed question from GET, and one real fixed-action POST per tester; verify real bounded answers and reported/unknown nullable usage on the page/API and matching `demo_model_interactions` records under the correct tester IDs. Record redacted statuses, timings and usage counts only — never answer text, keys or cookies.
- [ ] 4.2 Verify ownership and history isolation: each tester's GET returns only their own records and usage totals (including unknown-usage count), and neither tester receives the other's record identifiers, answers or totals; record redacted counts/identifiers.
- [ ] 4.3 Verify the quota: with per-tester/global limits 1/2, a third attempt (or a second attempt by an exhausted tester) returns `429` with the published envelope and performs no provider call or new row; record HTTP status and aggregate attempt counts.
- [ ] 4.4 Revoke one tester through `ops/demo-testers.sh` and verify the existing session is refused `401 Invalid or missing demo session` on the smoke/session routes with no new provider call or record while the other tester remains unaffected; record tester identifier/status and HTTP results only.
- [ ] 4.5 Run the read-only aggregate monitoring query from `docs/ci-cd/deployment.md` with production Neon `main` explicitly selected; record outcome counts, unknown-usage counts and reported token totals only. Verify redacted `demo_model_smoke` log observations without prompt/answer/secret/provider payload leakage.

## 5. Rollback, selective-state refresh and closure

- [ ] 5.1 Through the locked configuration-only procedure set `DEMO_MODEL_SMOKE_ENABLED=false`; verify both smoke routes return `404` and health/Research/Movie/session/demo page remain healthy. Record the UTC time; leave the smoke disabled after acceptance unless the owner explicitly approves a continued trial.
- [ ] 5.2 Record the matching demo version and a previously published version, roll back `current` with `ops/publish-demo.sh --rollback <previous-full-sha>`, verify the served manifest/login, then restore the matching target with `--rollback`/the documented release path and verify its served SHA; prove API/database untouched by the demo rollback.
- [ ] 5.3 With the flag off, use the dev-proof compatibility evidence to exercise the documented guarded API digest rollback to the previous image, verify health/existing endpoints and preserved interaction rows, then restore the target API digest and verify `/health/ready`; record digests/SHAs/UTC/timings. Never downgrade the schema; if the guarded path cannot prove the rollback, record the limitation and restore the target via the reviewed manual path.
- [ ] 5.4 Refresh selective release-state readiness after the final manual API/demo revisions: seed `release-state-api` with the final deployed API SHA and digest and ensure/seed `release-state-demo` for the final served demo SHA; verify both artifacts exist and are non-expired. Record artifact names/times; do not claim `ops-022` selective live acceptance unless separately evidenced.
- [ ] 5.5 Record the full redacted live commands/results, SHAs/digests, schema revision, UTC timings, quota/isolation/revocation/rollback observations and runbook corrections in this file; verify no secrets, keys, cookies, answer text or provider payloads are present; check TUI-006 with dated evidence in `docs/capabilities/math-tutor/technical-ui-sprint.md`, run `openspec validate ops-023-math-demo-live-acceptance --strict`, update the backlog row to Done on archive and archive this change.

## Verification

Pending live execution. Record exact commands, UTC times, redacted results and budget evidence here during apply.
