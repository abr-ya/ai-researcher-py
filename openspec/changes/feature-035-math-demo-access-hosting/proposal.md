# Proposal

## Why

The Math Tutor technical sprint needs invited testers to open the demo page over HTTPS and reach the future smoke route through a protected same-origin path, without the upstream API key ever reaching the browser. The React shell exists (`feature-034`), but it has no hosting, no tester access, and no gateway: the page cannot be reached from the VPS, and there is no identity a later interaction record could be attributed to (TUI-002 + TUI-003).

## What Changes

- Add individual temporary tester credentials in PostgreSQL via Alembic: username, a stdlib-hash of the secret, expiry, and revocation; an operator command provisions and revokes testers, never storing a plaintext secret.
- Add an application session for the demo: `POST`/`DELETE /api/demo/v1/session` verifies credentials and sets a signed HttpOnly `SameSite` cookie; demo routes derive the tester identity server-side from the verified session, never from a browser-supplied user ID or `X-API-Key`.
- Publish the built demo client to a versioned host directory behind the existing host Nginx and gate the page on session-cookie presence; the page is served at `https://31.187.73.201.sslip.io/demo/`.
- Add the same-origin gateway: an allowlisted `/api/demo/` Nginx location that injects the upstream `X-API-Key` server-side from a host-only file, overriding any client-sent value.
- Add the tester sign-in form to the demo page so a tester can reach the protected page and future smoke flow without handling any credential beyond their own.
- Out of scope: the bounded model smoke call and its feature flag (TUI-004, `feature-036`), the interaction record (TUI-005), product tutoring behavior, and any change to the public `/api/v1` REST contracts.

## Capabilities

### New Capabilities

- `demo-tester-access`: individual temporary tester credentials and the application session that proves a verified tester identity server-side.
- `demo-hosting`: versioned HTTPS static hosting of the demo client and the same-origin gateway that supplies the upstream API key server-side.

### Modified Capabilities

- `demo-client`: the page gains tester sign-in/sign-out and a signed-in state while keeping the existing offline states and the credential boundary.

## Impact

- Affected layers: `db` (one Alembic table), `api` + `auth` (session routes and verification), `deploy` (Nginx site file, host-only key snippet, publish script), `docs` (runbook); no `research` change. `ci` gains no new job — the existing Python and demo-client jobs cover the new tests.
- New settings: `DEMO_SESSION_SECRET` (a `SecretStr`, never logged); `.env.example` gains the empty row.
- The public `/api/v1` contracts, the API image build, and `uv.lock` are unchanged; the upstream API key never enters Git, the browser, or a built asset.
- The tracked Nginx file stays identical to the deployed one: the key lives in a host-only snippet file outside the repository.
