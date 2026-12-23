# Proposal

## Why

The Math Tutor technical sprint needs invited testers to sign in over HTTPS and reach the
protected demo page through a same-origin path, without the upstream API key ever reaching
the browser. The React shell exists (`feature-034`), but it has no hosting, no tester access,
and no gateway: the page cannot be reached from the VPS, and there is no individual identity
for a later interaction record (TUI-002 + TUI-003).

## What Changes

- Add individual temporary tester credentials in PostgreSQL via Alembic: username, a short
  stored plaintext secret (never logged), a mandatory access period (default 14 days,
  overridable by a lifetime option, no unlimited access), suspension and revocation; an
  operator CLI and wrapper provision, suspend, activate, revoke, list, `show` and `reissue`
  testers — the 8-character generated key is printed once and can be re-displayed or replaced
  at any time, and `reissue [--days N]` renews an expired period in one step. An expired
  tester submitting a correct key receives a distinguishable refusal the page shows.
- Throttle repeated failed sign-in per username with an in-process counter answering the same
  `401` (no new status code), and log every sign-in attempt — username, outcome, source
  address, user agent, never the secret — so credential guessing and one key reused across
  devices are observable.
- Add the demo session API under `/api/demo/v1`: `POST /api/demo/v1/session` signs a tester in
  and sets a signed HttpOnly `Secure` `SameSite=Lax` cookie; `GET /api/demo/v1/session`
  restores the signed-in/suspended state and serves as the protected probe;
  `DELETE /api/demo/v1/session` signs out idempotently. Demo routes derive the tester identity
  server-side from the verified session and recheck the tester row on every request.
- Require the existing service `X-API-Key` on every `/api/demo/*` route in addition to the
  tester session; while `DEMO_SESSION_SECRET` is empty the demo API fails closed with `503`
  without affecting the rest of the service.
- Publish the built demo client to versioned host directories outside the git checkout and
  serve it on the existing HTTPS origin: public `/demo/login/` and `/demo/assets/`, and
  cookie-gated `/demo/` redirecting to `/demo/login/` without a session cookie.
- Add the same-origin gateway: an allowlisted `/api/demo/` Nginx location that injects the
  upstream `X-API-Key` from a host-only snippet, overriding any client-sent value.
- Add tester sign-in, session restore and sign-out to the demo page without handling the
  upstream API key or reading the HttpOnly cookie.
- Out of scope: the bounded model smoke call and its feature flag (TUI-004, `feature-036`),
  interaction records (TUI-005), product tutoring behavior, and changes to the public
  `/api/v1` REST contracts.

## Capabilities

### New Capabilities

- `demo-tester-access`: individual temporary tester credentials, the application session and
  the protected session probe that proves a verified tester identity server-side.
- `demo-hosting`: versioned HTTPS static hosting of the demo client and the same-origin
  gateway that supplies the upstream API key server-side.

### Modified Capabilities

- `demo-client`: the page gains tester sign-in/sign-out, session restore and a signed-in state
  while keeping the existing offline states and the credential boundary.

## Impact

- Affected layers: `db` (one Alembic table), `api` + `auth` (session routes, cookie
  verification and `X-API-Key` gating), `deploy` (Nginx site file, host-only key snippet,
  publish script, tester CLI wrapper), `docs` (runbook); no `research` change. `ci` gains no
  new job — the existing Python and demo-client jobs cover the new tests.
- New settings: `DEMO_SESSION_SECRET` (a `SecretStr`, empty in `.env.example`; empty means demo
  API answers `503`, a set value must be at least 32 characters and is never logged).
- The public `/api/v1` contracts, the API image build, and `uv.lock` are unchanged; the
  upstream API key never enters Git, the browser, or a built asset.
- The tracked Nginx file stays identical to the deployed one: the key lives in a host-only
  snippet file outside the repository, and published UI versions live outside the git checkout.
