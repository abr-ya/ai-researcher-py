# Tasks

> Revised 2026-12-23 (plaintext tester keys, sign-in throttle, attempt logging): tasks 1.1,
> 1.2, 2.2, 3.1 and 4.2 are reopened — the landed code no longer matches the revised plan —
> with updated text, and 2.4 is new. The remaining checked tasks are unaffected.

## 1. Tester storage and provisioning

- [x] 1.1 Amend the Alembic migration and the `demo_testers` model in place (the branch is unmerged and no release carries this schema): rename the column to `secret VARCHAR(255)` — wide enough for both the plaintext key and the `pbkdf2_sha256$...` hash of the rehash path — and make `expires_at` mandatory (provisioning always sets it); keep unique normalized `username` 1–64 `[a-z0-9._-]`, `revoked_at`, optional `suspended_at`, UTC `created_at`/`updated_at`, and the repository; update `tests/conftest.py` truncation and the migration head test. Verify migration up/down and model behavior against the disposable test database.
- [x] 1.2 Update the `app/cli/demo_testers.py` operator CLI: `add <username> [--days N]` printing a one-time `secrets.token_urlsafe(6)` key (exactly 8 characters) with an access period of the chosen lifetime or the 14-day default (no unlimited option), `show <username>` printing the stored key, `reissue <username> [--days N]` replacing the key and starting a fresh access period — refuses a revoked tester, leaves suspension to `activate` — so the old key stops authenticating immediately, `suspend`, `activate`, `revoke`, `list`; revoke is terminal; the key appears only in `add`/`show`/`reissue` output, never in `list` or any log. Keep the `ops/demo-testers.sh` wrapper running it in a one-off container via the recorded digest and `compose.prod.yml run --rm --no-deps`. Verify provisioning with and without `--days`, expiry, suspension/activation, revocation, list, duplicate/unknown errors, show/reissue behavior including the refused revoked case, and unchanged digest/state in offline tests.
- [x] 1.3 Keep the operator CLI module unit-testable without Docker and make the wrapper path/shell checks covered by a focused test or documented shell check; verify the wrapper commands match the runbook (`docs/ci-cd/deployment.md`).

## 2. Demo session API and configuration

- [x] 2.1 Add `DEMO_SESSION_SECRET` to settings (`SecretStr`, empty default; empty means fail-closed `503` on all `/api/demo/*`, a non-empty value must be at least 32 characters) and to `.env.example` with generation/install guidance; verify configuration tests cover blank, short and valid values and that the rest of the app still starts with a blank secret.
- [x] 2.2 Update `POST /api/demo/v1/session`, `GET /api/demo/v1/session` and `DELETE /api/demo/v1/session`: strict `{username, secret}` body, self-describing verification — a stored `pbkdf2_sha256$...` value through the pbkdf2 path, anything else with `hmac.compare_digest` (both branches tested so the rehash escalation stays a data-only operation), signed HMAC-SHA256 `demo_session` cookie (`HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=43200`, payload `username` + `exp`, no secret), published `401` envelopes with fixed messages `Invalid demo credentials` / `Invalid or missing demo session`, the distinguishable `401` `Demo access period has expired` for a correct secret whose period has passed, `204` idempotent sign-out clearing the cookie, suspended status and fixed notice `Demo access is suspended`. Re-verify offline tests cover success, wrong credentials, revoked, expired with the distinguishable refusal, suspended sign-in, forged/expired cookie, sign-out, invalid bodies, the hash-format verification branch and `503` when the secret is empty.
- [x] 2.3 Mount all `/api/demo/*` routes behind the existing `X-API-Key` dependency and add the session dependency that resolves tester identity server-side and rechecks the row on every request; verify `GET /api/demo/v1/session` is the protected probe, missing/wrong `X-API-Key` is refused `401` even with a cookie, a valid cookie without a session is refused, suspended gets the `200` suspended notice without executing, reactivation/revocation take effect immediately, and `X-API-Key` is never used as identity.
- [x] 2.4 Add the per-username sign-in throttle and attempt logging: a bounded in-process store (expired entries dropped on every check, LRU eviction at a fixed size cap) counts consecutive failures per normalized username; the fifth blocks for 15 minutes from that failure, attempts inside the block answer the same `401` envelope without a credential check and without extending the block; success and the end of the block reset, a distinguishable expired refusal does not count. Every attempt that reaches credential verification writes one `event=demo_sign_in username=... outcome=... ip=... ua=...` log line with a sanitized single-line username and truncated user agent, taking the address from the gateway-set `X-Real-IP`; `422` and `503` produce no record. Verify offline tests cover the block on the fifth failure, the non-extending block, the reset after the block and on success, both log outcomes, log-injection attempts staying a single line, and that no captured log contains the submitted or stored secret.

## 3. Demo client sign-in

- [x] 3.1 Set the Vite `base` to `/demo/`, add the sign-in view at `/demo/login/`, the session-restore call to `GET /api/demo/v1/session` on load, the signed-in/suspended/signed-out page states, navigation between login and protected page, sign-out via `DELETE`, and the sign-in view showing the refusal message from the error envelope — including the fixed `Demo access period has expired` — as a clear notice; post only `username` and `secret` to the relative session route. Verify offline client tests cover submit, success, refusal (generic and expired), restore, suspended notice and sign-out with a mocked transport, and the production build references `/demo/assets/...`.
- [x] 3.2 Keep the credential boundary: no key, cookie-contents or `VITE_*` secret handling in source or built assets; verify the production build inspection stays clean and all client checks pass.

## 4. Hosting and gateway

- [x] 4.1 Extend `ops/nginx/ai-researcher.conf`: public `/demo/login/` and `/demo/assets/`, `/demo/` cookie-presence gate redirecting `302` to `/demo/login/` without `demo_session`, allowlisted `/api/demo/` gateway with `proxy_read_timeout 30s`, tracked proxy headers and `include /etc/nginx/snippets/ai-researcher-demo-key.conf` overriding any client-sent `X-API-Key`. Verify `nginx -t` in a disposable container with a temporary certificate and stub snippet (fake key), test the redirect/gateway/header-override contract, and keep the tracked file byte-identical to the deployed one.
- [x] 4.2 Add `ops/publish-demo.sh`: requires clean checkout and existing `demo/dist/`, uses full `git rev-parse HEAD` as version under `/opt/ai-researcher-demo/versions/<sha>/`, writes `manifest.json` with SHA/time, refuses to overwrite an existing version, copies via temporary directory then atomic `current` symlink switch, supports `--rollback <sha>` without touching API/DB, fixes ownership/permissions. Update the runbook in `docs/ci-cd/deployment.md` to match the revised tester design: plaintext storage and its risk, `add` with the 14-day default and no unlimited option, `show`/`reissue [--days N]` (reissue renews the period and refuses a revoked tester), the sign-in throttle, the attempt log and how to read it, the key never appearing in `list` or logs, and the distinguishable expired refusal shown on the page — replacing the earlier "stores only a pbkdf2 hash" and "one-time key" wording. Verify script shell syntax/path guards with tmp dirs and check the documented commands against the scripts.
- [x] 4.3 Update `README.md`/relevant docs for local demo build/test and the documented routes without exposing operational secrets; verify the documentation does not contain real credentials.

## 5. Verification

- [x] 5.1 Run the full Python suite and Ruff against the disposable PostgreSQL, the focused client checks and production build; verify the existing CI workflow contract test still passes and no CI job needs a change.
- [x] 5.2 Record exact commands and results in this file's verification section, confirm the public `/api/v1` contracts, the API image build and `uv.lock` are unchanged, and run `openspec validate feature-035-math-demo-access-hosting --strict`.

## Workflow follow-up

- After implementation, review and archive this change under the repository OpenSpec workflow, then update TUI-002 and TUI-003 with verified evidence and refresh the sprint evidence log.

## Verification

Reopened tasks (1.1, 1.2, 2.2, 2.4, 3.1, 4.2) and 5.1/5.2, verified 2026-12-23:

- `uv run ruff check .` — All checks passed.
- `TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'
  uv run pytest` (disposable `docker/compose.test.yml` PostgreSQL) — 843 passed, including
  the migration up/down test against a temporary database, the throttled sign-in and
  sanitized-log tests, the hash-branch verification tests and `tests/test_ci_workflow.py`.
- `cd demo && npm run test` — 13 passed; `npm run build` — built, `dist/index.html`
  references `/demo/assets/index-*.js`, no credential markers in the bundle.
- `openspec validate feature-035-math-demo-access-hosting --strict` — valid.
- `git status`: only the files of this change are modified; `uv.lock`, `.github/`,
  `docker/`, `app/api/v1/` and the research schemas are untouched, so the public `/api/v1`
  contracts, the CI check pipeline and the API image build inputs are unchanged.
