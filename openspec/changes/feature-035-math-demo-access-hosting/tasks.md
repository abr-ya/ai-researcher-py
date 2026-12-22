# Tasks

## 1. Tester storage and provisioning

- [ ] 1.1 Add the Alembic migration and the `demo_testers` model (`id` UUID PK, unique normalized `username` 1–64 `[a-z0-9._-]`, `secret_hash`, optional `expires_at` — unset means valid until revoked — `revoked_at`, optional `suspended_at`, UTC `created_at`/`updated_at`) with the repository; update `tests/conftest.py` truncation and the migration head test. Verify migration up/down and model behavior against the disposable test database.
- [ ] 1.2 Add the `app/cli/demo_testers.py` operator CLI (`add <username> [--days N]` printing a one-time `secrets.token_urlsafe(32)` secret, `suspend`, `activate`, `revoke`, `list`; `pbkdf2_sha256$600000$<salt>$<hash>` hashes; revoke is terminal; no plaintext secret stored or logged) and the `ops/demo-testers.sh` wrapper running it in a one-off container via the recorded digest and `compose.prod.yml run --rm --no-deps`. Verify provisioning, expiry (when set), suspension/activation, revocation, list, duplicate/unknown errors, one-time secret output and unchanged digest/state in offline tests.
- [ ] 1.3 Keep the operator CLI module unit-testable without Docker and make the wrapper path/shell checks covered by a focused test or documented shell check; verify the wrapper commands match the runbook (`docs/ci-cd/deployment.md`).

## 2. Demo session API and configuration

- [ ] 2.1 Add `DEMO_SESSION_SECRET` to settings (`SecretStr`, empty default; empty means fail-closed `503` on all `/api/demo/*`, a non-empty value must be at least 32 characters) and to `.env.example` with generation/install guidance; verify configuration tests cover blank, short and valid values and that the rest of the app still starts with a blank secret.
- [ ] 2.2 Implement `POST /api/demo/v1/session`, `GET /api/demo/v1/session` and `DELETE /api/demo/v1/session`: strict `{username, secret}` body, stdlib `pbkdf2_hmac` + `hmac.compare_digest`, signed HMAC-SHA256 `demo_session` cookie (`HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=43200`, payload `username` + `exp`, no secret), published `401` envelopes with fixed messages `Invalid demo credentials` / `Invalid or missing demo session`, `204` idempotent sign-out clearing the cookie, suspended status and fixed notice `Demo access is suspended`. Verify offline tests cover success, wrong credentials, revoked, expired, suspended sign-in, forged/expired cookie, sign-out, invalid bodies and `503` when the secret is empty.
- [ ] 2.3 Mount all `/api/demo/*` routes behind the existing `X-API-Key` dependency and add the session dependency that resolves tester identity server-side and rechecks the row on every request; verify `GET /api/demo/v1/session` is the protected probe, missing/wrong `X-API-Key` is refused `401` even with a cookie, a valid cookie without a session is refused, suspended gets the `200` suspended notice without executing, reactivation/revocation take effect immediately, and `X-API-Key` is never used as identity.

## 3. Demo client sign-in

- [ ] 3.1 Set the Vite `base` to `/demo/`, add the sign-in view at `/demo/login/`, the session-restore call to `GET /api/demo/v1/session` on load, the signed-in/suspended/signed-out page states, navigation between login and protected page, and sign-out via `DELETE`; post only `username` and `secret` to the relative session route. Verify offline client tests cover submit, success, refusal, restore, suspended notice and sign-out with a mocked transport, and the production build references `/demo/assets/...`.
- [ ] 3.2 Keep the credential boundary: no key, cookie-contents or `VITE_*` secret handling in source or built assets; verify the production build inspection stays clean and all client checks pass.

## 4. Hosting and gateway

- [ ] 4.1 Extend `ops/nginx/ai-researcher.conf`: public `/demo/login/` and `/demo/assets/`, `/demo/` cookie-presence gate redirecting `302` to `/demo/login/` without `demo_session`, allowlisted `/api/demo/` gateway with `proxy_read_timeout 30s`, tracked proxy headers and `include /etc/nginx/snippets/ai-researcher-demo-key.conf` overriding any client-sent `X-API-Key`. Verify `nginx -t` in a disposable container with a temporary certificate and stub snippet (fake key), test the redirect/gateway/header-override contract, and keep the tracked file byte-identical to the deployed one.
- [ ] 4.2 Add `ops/publish-demo.sh`: requires clean checkout and existing `demo/dist/`, uses full `git rev-parse HEAD` as version under `/opt/ai-researcher-demo/versions/<sha>/`, writes `manifest.json` with SHA/time, refuses to overwrite an existing version, copies via temporary directory then atomic `current` symlink switch, supports `--rollback <sha>` without touching API/DB, fixes ownership/permissions. Document both scripts, the snippet creation without printing values, `DEMO_SESSION_SECRET` generation/installation, the migration→tester order and the UI build/publish/rollback procedure in `docs/ci-cd/deployment.md`. Verify script shell syntax/path guards with tmp dirs and check the documented commands against the scripts.
- [ ] 4.3 Update `README.md`/relevant docs for local demo build/test and the documented routes without exposing operational secrets; verify the documentation does not contain real credentials.

## 5. Verification

- [ ] 5.1 Run the full Python suite and Ruff against the disposable PostgreSQL, the focused client checks and production build; verify the existing CI workflow contract test still passes and no CI job needs a change.
- [ ] 5.2 Record exact commands and results in this file's verification section, confirm the public `/api/v1` contracts, the API image build and `uv.lock` are unchanged, and run `openspec validate feature-035-math-demo-access-hosting --strict`.

## Workflow follow-up

- After implementation, review and archive this change under the repository OpenSpec workflow, then update TUI-002 and TUI-003 with verified evidence and refresh the sprint evidence log.

## Verification

- (none yet)
