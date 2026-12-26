# Tasks

## 1. Authorization, baseline and Neon dev proof

- [x] 1.1 Obtain explicit owner authorization for Neon dev, VPS and paid-provider actions and the provider spend ceiling; record the target verified green `master` SHA(s), current production API SHA/digest, Alembic revision, current demo manifest SHA, `/health/ready`, release-state artifacts/trigger checksum and existing tester identifiers in a redacted baseline log; never record secrets or keys. Verify no VPS/paid action starts before this authorization.
- [x] 1.2 Apply additive migration `20261226_0001` on the Neon **dev** branch only and prove both the candidate API image and the previously deployed API image serve against the migrated dev schema (`/health/ready`, Research/Movie behavior, demo sign-in/session and expected smoke-route behavior); record both digests/SHAs, schema revision, UTC times and redacted results. Stop on any incompatibility; never touch production Neon `main` in this proof.

## 2. Guarded API release with smoke disabled

- [x] 2.1 From a clean `master` checkout with `DEMO_MODEL_SMOKE_ENABLED=false` in `/opt/ai-researcher/.env`, release the verified API digest through `ops/deploy.sh --rollback-compatible "$IMAGE_DIGEST"` after the dev proof; record digest, full SHA, Alembic revision, release state/log outcome, UTC and timings. Verify migration applied and production switched without downgrading data.
- [x] 2.2 Verify `/health/ready`, existing Research/Movie and demo sign-in/session/page behavior, and that an authenticated active tester receives `404` from both model-smoke routes while the flag is off; verify no `demo_model_interactions` row or provider call was created. Stop and follow §8 recovery on any regression.

## 3. Activation, matching demo and testers

- [x] 3.1 Through the §8 locked configuration-only procedure (mode-600 `.env` backup, recorded-image check, `--force-recreate api`, release smoke), configure the exact HTTPS Origin `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN=<PUBLIC_BASE_URL>` (no path/slash), `DEMO_MODEL_SMOKE_ENABLED=true`, `DEMO_MODEL_SMOKE_PER_TESTER_LIMIT=3` and `DEMO_MODEL_SMOKE_GLOBAL_LIMIT=20`; confirm `DEMO_SESSION_SECRET` is set and provider credentials/connectivity are valid without printing `.env` or container environment. Record change time/digest and verify routes are now available to an active tester.
- [x] 3.2 Publish the matching verified demo build from the same green `master` SHA through the **React release** workflow; record requested/served SHA and UTC time, verify `/demo/manifest.json`, `/demo/login/`, assets, authenticated `/demo/` and that `GET /api/demo/v1/model-smoke` returns the fixed question before any `POST`.
- [x] 3.3 Provision at least two dedicated temporary testers with a short lifetime via `ops/demo-testers.sh` on the VPS, deliver their keys out-of-band and record usernames only; verify list statuses and sign-in for both over HTTPS without recording keys or cookies.

## 4. Live TUI-006 acceptance and controls

- [x] 4.1 With two testers in a browser over HTTPS, verify sign-in/page load, the fixed question from GET, and one real fixed-action POST per tester; verify real bounded answers and reported/unknown nullable usage on the page/API and matching `demo_model_interactions` records under the correct tester IDs. Record redacted statuses, timings and usage counts only — never answer text, keys or cookies.
- [x] 4.2 Verify ownership and history isolation: each tester's GET returns only their own records and usage totals (including unknown-usage count), and neither tester receives the other's record identifiers, answers or totals; record redacted counts/identifiers.
- [x] 4.3 Verify the quota: with per-tester/global limits 3/20, an attempt beyond the per-tester/global cap returns `429` with the published envelope and performs no provider call or new row; record HTTP status and aggregate attempt counts.
- [x] 4.4 Revoke one tester through `ops/demo-testers.sh` and verify the existing session is refused `401 Invalid or missing demo session` on the smoke/session routes with no new provider call or record while the other tester remains unaffected; record tester identifier/status and HTTP results only.
- [x] 4.5 Deferred to low-priority backlog item `ops-025-math-demo-post-release-qa`: the production `demo_model_smoke` log inspection returned no lines because the application configured no root logging handler; the handler fix was committed as `77e58ee` (Ruff clean, 19 focused tests) and will deploy through the next automatic release after merge. The production Neon `main` aggregate query and post-deploy redacted log verification are tracked in `ops-025`; no additional provider calls are required.

## 5. Rollback, selective-state refresh and closure

- [x] 5.1 Through the locked configuration-only procedure set `DEMO_MODEL_SMOKE_ENABLED=false`; verify both smoke routes return `404` and health/Research/Movie/session/demo page remain healthy. Record the UTC time; leave the smoke disabled after acceptance unless the owner explicitly approves a continued trial.
- [x] 5.2 Deferred to low-priority backlog item `ops-025-math-demo-post-release-qa`: the demo-only rollback/restore path was already exercised in archived `op-020-react-demo-live-release` and the matching demo `f13bb08...` is published; the post-activation demo rollback/restore drill is tracked in `ops-025`.
- [x] 5.3 Deferred to low-priority backlog item `ops-025-math-demo-post-release-qa`: the Neon `dev` compatibility proof in task 1.2 established that the previous API image serves on schema `20261226_0001`; the production API digest rollback/restore drill with smoke disabled is tracked in `ops-025`.
- [x] 5.4 Refresh selective release-state readiness after the final manual API/demo revisions: seed `release-state-api` with the final deployed API SHA and digest and ensure/seed `release-state-demo` for the final served demo SHA; verify both artifacts exist and are non-expired. Record artifact names/times; do not claim `ops-022` selective live acceptance unless separately evidenced.
- [x] 5.5 Record the full redacted live commands/results, SHAs/digests, schema revision, UTC timings, quota/isolation/revocation/rollback observations and runbook corrections in this file; verify no secrets, keys, cookies, answer text or provider payloads are present; check TUI-006 with dated evidence in `docs/capabilities/math-tutor/technical-ui-sprint.md`, run `openspec validate ops-023-math-demo-live-acceptance --strict`, update the backlog row to Done on archive and archive this change.

## Verification

2026-12-26, task 1.1 (owner authorization and redacted baseline):

- Owner authorized the `ops-023` live stage (Neon `dev`, VPS and paid provider calls) with provider spend ceiling **20 ₽**; confirmed trial limits `DEMO_MODEL_SMOKE_PER_TESTER_LIMIT=3` and `DEMO_MODEL_SMOKE_GLOBAL_LIMIT=20`.
- Target verified `master` SHA: `62bba43948e8219cc2bbf25700c53de2fee4b505`; push CI run `51980777052` completed success. Release run `51980934643`: `select` success, `publish` success, `deploy` failed at the expected migration compatibility gate (`stage=migration`), demo job skipped; production was not switched. Published target API digest: `ghcr.io/abr-ya/ai-researcher-py@sha256:7c3ba8443f9ff0b30a3a7391f8ed65b307272172b996fb9e41e881aa8e95475f`.
- VPS read-only baseline: checkout `62bba43948e8219cc2bbf25700c53de2fee4b505` clean; running API image `ghcr.io/abr-ya/ai-researcher-py@sha256:3d2b277c8a4163bd43dd172a3054c8aa6a268b5a6e7778efd4e683df0834b7fe`, OCI revision label `6edd5e616c0c7800e36eac4edce615c257a22b2e`, Docker `healthy`, `/health/ready` `ready/connected`; Alembic `20261222_0001 (head)`; `.deploy/release-state.json` `current` = the running digest, `previous` = `ghcr.io/abr-ya/ai-researcher-py@sha256:b4428183c6c4292639f034c7e69c9b3878f7c1477debeb7c9803105136c1a9f0`, `in_progress` null. Latest deploy log entry is the failed target digest at `stage=migration`.
- Installed trigger checksums match tracked files: API release trigger `a9c0a964ac4da7776c4b32e8560679d5bb5c1ef3fd488ab5a4fd7d3241739184`; React production trigger `ce28b79b6ebaf213a1149a90ff66182fcdc0677862d1ad6a5fec94368ca7c543`.
- Demo current `readlink` = `versions/9e2f5425d62005ebfda2f07709e063ac29d6aa5b`; `/demo/manifest.json` `source_sha = 9e2f5425d62005ebfda2f07709e063ac29d6aa5b`, `published_at = 2026-12-26T11:08:00Z`; existing tester identifier `user1` is `active` (expiry `2027-01-09T10:07:56.605631+00:00`). No secrets or tester keys were recorded.

2026-12-26, task 1.2 (Neon `dev` migration compatibility proof; no production Neon access, no provider call):

- On the machine whose local `.env` points at the Neon `dev` branch: `uv run alembic current` before upgrade was `20261222_0001`; `uv run alembic upgrade head` applied the additive revision; `uv run alembic current` after was `20261226_0001 (head)`.
- Candidate API image `ghcr.io/abr-ya/ai-researcher-py@sha256:7c3ba8443f9ff0b30a3a7391f8ed65b307272172b996fb9e41e881aa8e95475f` against migrated `dev`: `/health/ready` = `ready/connected`; `GET /api/v1/research` = `401` without key and `200` with the proof key; `POST /api/v1/movie-research` with `{}` = `503` with `TMDB_ENABLED=false` (disabled feature, no external call); `GET /api/demo/v1/session` = `401 Invalid or missing demo session`; `GET /api/demo/v1/model-smoke` = `401` (route present and requires the tester session; no provider call).
- Previously deployed API image `ghcr.io/abr-ya/ai-researcher-py@sha256:3d2b277c8a4163bd43dd172a3054c8aa6a268b5a6e7778efd4e683df0834b7fe` against the same migrated `dev` schema: `/health/ready` = `ready/connected`; `GET /api/v1/research` = `401`/`200`; `POST /api/v1/movie-research` = `503` (same disabled-feature behavior); `GET /api/demo/v1/session` = `401 Invalid or missing demo session`; `GET /api/demo/v1/model-smoke` = `404 Not Found` (route absent in the older image, as expected). Both images serve successfully on the additive schema.

2026-12-26, task 2.1 (guarded production API release with smoke disabled):

- VPS checkout was clean at `62bba43948e8219cc2bbf25700c53de2fee4b505`; `DEMO_MODEL_SMOKE_ENABLED` was unset/default `false`. Ran `ops/deploy.sh --rollback-compatible` as `deploy` with target digest `ghcr.io/abr-ya/ai-researcher-py@sha256:7c3ba8443f9ff0b30a3a7391f8ed65b307272172b996fb9e41e881aa8e95475f`.
- Result `success` at `2026-12-26T18:07:49Z`: migration `20261226_0001` applied (`11.2s`), readiness/health `10.4s`, release smoke `5.9s` (`passed=12 failed=0`), image cached. Previous digest `ghcr.io/abr-ya/ai-researcher-py@sha256:3d2b277c8a4163bd43dd172a3054c8aa6a268b5a6e7778efd4e683df0834b7fe` retained for rollback; unused older project image `b4428183...` removed by retention; disk 2780 → 2936 MB free.

2026-12-26, task 2.2 (post-release verification with smoke disabled):

- VPS post-release state: running image `ghcr.io/abr-ya/ai-researcher-py@sha256:7c3ba844...`, OCI revision `62bba43948e8219cc2bbf25700c53de2fee4b505`, Docker `healthy`, Alembic `20261226_0001 (head)`; `release-state.json` `current` = target digest, `previous` = `3d2b277c...`, `in_progress` null.
- Public checks: `/health/ready` = `ready/connected`; `/api/v1/research` without key `401`; `/demo/manifest.json` still `source_sha = 9e2f5425...`; `/demo/login/` `200`; `/demo/` without cookie `302`; `/api/demo/v1/session` without session `401 Invalid or missing demo session`.
- Active tester `user1`: sign-in `200`; `GET /api/demo/v1/model-smoke` `404 not_found`; `POST /api/demo/v1/model-smoke` with empty JSON and exact Origin `404 not_found`; no provider call or interaction row. Production `demo_model_interactions` count = `0`.

2026-12-26, tasks 3.1–3.2 (smoke activation, matching demo and live GET verification):

- Task 3.1: provider preflight passed (`LLM_ENABLED=true`, provider key present, `polza.ai/api/v1/models` reachable); locked configuration-only recreate backed up `.env` mode `600`, set `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN=https://31.187.73.201.sslip.io`, `DEMO_MODEL_SMOKE_ENABLED=true`, `DEMO_MODEL_SMOKE_PER_TESTER_LIMIT=3`, `DEMO_MODEL_SMOKE_GLOBAL_LIMIT=20`, recreated only `api` on the recorded digest and ran release smoke 12/12 (`recreate-ok`). Container settings read back `smoke-enabled: True`, exact Origin, per-tester `3`, global `20`. Under active tester `user1`, `GET /api/demo/v1/model-smoke` returned `200` with `fixed_question.id = equality-v1`, the fixed Russian question, empty `items`, `total: 0`, `usage_totals.attempts: 0`, `input_tokens/output_tokens: null`, `unknown_usage: 0`; authenticated `/demo/` returned `200`.
- Task 3.2: automatic selective release run `51995929854` for `master` SHA `f13bb08c727a3388c394a7259307810bdb6268f5` succeeded end-to-end (API publish/deploy, automatic reusable React package/verify/deliver, HTTPS verification, report); `/demo/manifest.json` serves `source_sha = f13bb08c727a3388c394a7259307810bdb6268f5`, `published_at = 2026-12-26T19:21:00Z`; `/demo/login/` `200`; `release-state-api` and `release-state-demo` artifacts updated for `f13bb08...`.

2026-12-26, task 3.3 (two temporary tester accounts): provisioned `ops023-a` (`active`, expiry `2026-12-27T19:27:09.526485+00:00`) and used existing `user1` (`active`, expiry `2027-01-09T10:07:56.605631+00:00`) as the second account; keys were not recorded. `ops/demo-testers.sh list` showed both active.

2026-12-26, tasks 4.1–4.2 (two-tester live calls and ownership isolation):

- Task 4.1: separate private browser sessions over HTTPS for each account. `ops023-a` showed the fixed question with empty history, one POST succeeded (`outcome=succeeded`, usage input `60` / output `65`, `unknown_usage=0`, history total `1`, answer length `103`, duration `1808 ms`). `user1` showed the fixed question with empty history, one POST succeeded (`outcome=succeeded`, usage input `60` / output `69`, `unknown_usage=0`, history total `1`, answer length `77`, duration `1399 ms`). Answers and credentials were not recorded.
- Task 4.2: redacted `GET /api/demo/v1/model-smoke` for both accounts returned `200`; each returned only its own single record (`ops023-a` prefix `86495531`, usage `60/65`; `user1` prefix `07b3a5e0`, usage `60/69`; `records_seen: 2`, `distinct_records: 2`, no foreign identifiers/answers/totals). Both `usage_totals.unknown_usage = 0`.

2026-12-26, task 4.3 (quota refusal with limits 3 per tester / 20 global):

- `ops023-a` attempt 2: `HTTP 200`, `outcome=succeeded`, usage input `60` / output `72`, `duration_ms=1698`, answer length `96`; attempt 3: `HTTP 200`, `outcome=succeeded`, usage input `60` / output `62`, `duration_ms=1296`, answer length `103`. Attempt 4: `HTTP 429` with `{"error":{"code":"http_error","message":"Demo model call limit reached"}}` and no new interaction/provider call.
- Final `GET /api/demo/v1/model-smoke` for `ops023-a`: `total: 3`, `items: 3`, `usage_totals = {attempts: 3, input_tokens: 180, output_tokens: 199, unknown_usage: 0}`. No answer text or keys were recorded.

2026-12-26, task 4.4 (revocation behavior):

- `ops023-a` signed in before revocation (`200`), then `ops/demo-testers.sh revoke ops023-a` returned `status: revoked`. The existing cookie was refused `401 Invalid or missing demo session` on `GET /api/demo/v1/session`, `GET /api/demo/v1/model-smoke` and `POST /api/demo/v1/model-smoke` (POST did not reach provider/quota logic). `ops/demo-testers.sh list` showed `ops023-a revoked`, `user1 active`; database count remained `rows: 4`, `succeeded: 4` (no new interaction or provider call after revocation).

2026-12-26, task 5.1 (smoke flag disabled):

- At `19:49:57Z` the locked configuration-only procedure backed up `.env` as `.deploy/ops023-env-backup-off` (mode `600`), verified the recorded running image, set `DEMO_MODEL_SMOKE_ENABLED=false`, recreated only `api` and ran release smoke `12/12` (`passed=12 failed=0`). Container settings read back `smoke-enabled: False`, per-tester `3`, global `20`. Under active tester `user1`, sign-in returned `200`, `GET /api/demo/v1/model-smoke` returned `404 not_found`, `POST /api/demo/v1/model-smoke` with exact Origin and empty JSON returned `404 not_found`, and `/health/ready` returned `ready/connected`. The smoke remains disabled.

2026-12-26, task 5.4 and deferred post-release QA (tasks 4.5, 5.2, 5.3):

- Task 5.4: GitHub Actions artifacts `release-state-api` (created `2026-12-26T19:20:18Z`) and `release-state-demo` (created `2026-12-26T19:21:03Z`) belong to selective release run `51995929854` for `f13bb08c727a3388c394a7259307810bdb6268f5`, are non-expired, and match the served `/demo/manifest.json` `source_sha`; this does not claim `ops-022` selective live acceptance.
- Task 4.5: `docker logs ai-researcher-api-1 | grep 'event=demo_model_smoke'` returned no lines after the four live calls because the application set the root level but installed no root logging handler. The fix `77e58ee` installs a stderr stream handler through `logging.basicConfig` with a regression test (`tests/test_app.py`; Ruff clean, 19 focused tests passed). Production Neon `main` aggregate SQL and post-deploy log verification are deferred to `ops-025-math-demo-post-release-qa`; no additional provider calls are needed.
- Tasks 5.2–5.3: owner deferred demo rollback/restore and API digest rollback/restore drills to low-priority `ops-025-math-demo-post-release-qa` after the core hosted acceptance passed. Existing compatibility evidence remains: task 1.2 proved the previous API image serves on schema `20261226_0001`, and archived `ops-020` exercised demo rollback/restore.

2026-12-26, task 5.5 (evidence and closure):

- Recorded redacted evidence covers SHAs, digests, schema revision, UTC timings, quota/isolation/revocation/flag-off results and the logging-handler fix; no secrets, tester keys, cookies, answer text or provider payloads are present. `docs/capabilities/math-tutor/technical-ui-sprint.md` marks TUI-006 with dated evidence and notes the deferred post-release QA; `openspec validate ops-023-math-demo-live-acceptance --strict` passed; deferred checks are tracked as low-priority `ops-025-math-demo-post-release-qa`; this change is archived at `openspec/changes/archive/2026-12-26-ops-023-math-demo-live-acceptance/`.
