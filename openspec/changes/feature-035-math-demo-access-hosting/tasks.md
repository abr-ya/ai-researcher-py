# Tasks

## 1. Tester storage and provisioning

- [ ] 1.1 Add the Alembic migration and the `demo_testers` model (unique username, `secret_hash`, optional `expires_at` — unset means valid until revoked — `revoked_at`, optional `suspended_at`, timestamps) with the repository; verify migration up/down and model behavior against the disposable test database.
- [ ] 1.2 Add the operator CLI module (add with an optional lifetime, suspend, activate, revoke, list) and the `ops/demo-testers.sh` wrapper running it in a one-off container; verify provisioning, expiry (when set), suspension and revocation in offline tests with no plaintext secret stored or logged.

## 2. Demo session API

- [ ] 2.1 Add `DEMO_SESSION_SECRET` to settings (a `SecretStr`, blank rejected when demo routes are configured) and to `.env.example`; verify configuration validation tests.
- [ ] 2.2 Implement `POST /api/demo/v1/session` and `DELETE /api/demo/v1/session`: stdlib `pbkdf2` verification with `hmac.compare_digest`, a signed HttpOnly `SameSite=Lax` cookie, the published `401` error envelope on refusal; verify offline tests cover success, wrong credentials, revoked and expired testers, forged and expired cookies, and sign-out.
- [ ] 2.3 Add the session dependency that resolves the tester identity server-side from the verified cookie plus the current tester row; verify a demo-protected probe route refuses every request without a valid session, never trusts `X-API-Key`, and answers a suspended tester with the safe suspended notice instead of executing.

## 3. Demo client sign-in

- [ ] 3.1 Add the sign-in form, signed-in state and sign-out to the Math Tutor page, posting to the relative `/api/demo/v1/session`; verify offline client tests cover submit, success, refusal and sign-out with a mocked transport.
- [ ] 3.2 Keep the credential boundary: no key, cookie-contents or `VITE_*` secret handling in source or built assets; verify the production build inspection stays clean and all client checks pass.

## 4. Hosting and gateway

- [ ] 4.1 Extend `ops/nginx/ai-researcher.conf` with the session-cookie-gated `/demo/` alias and the `/api/demo/` gateway location injecting the upstream key via a host-only snippet; verify the config with `nginx -t` on the build host and the tracked file stays identical to what is installed.
- [ ] 4.2 Add `ops/publish-demo.sh` for versioned asset publication with an atomic `current` switch; verify the script's checks locally (shell syntax, path guards) and document both scripts plus the snippet in `docs/ci-cd/deployment.md`.

## 5. Verification

- [ ] 5.1 Run the full Python suite and Ruff against the disposable PostgreSQL, the focused client checks and the production build; verify the existing CI workflow contract test still passes and no CI job needs a change.
- [ ] 5.2 Record exact commands and results in this file's verification section and confirm the public `/api/v1` contracts, the API image build and `uv.lock` are unchanged.

## Workflow follow-up

- After implementation, review and archive this change under the repository OpenSpec workflow, then update TUI-002 and TUI-003 with verified evidence and refresh the sprint evidence log.

## Verification

- (none yet)
