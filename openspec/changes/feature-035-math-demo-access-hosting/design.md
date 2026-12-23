# Design

## Context

See [proposal.md](proposal.md). The React shell from `feature-034` builds to static assets
(`base` is not yet `/demo/`) but has nowhere to be served, no way for a tester to prove
identity, and no server-side path that carries the upstream key. The VPS already runs: host
Nginx (tracked site file), the API container on `127.0.0.1:8000`, secrets in
`/opt/ai-researcher/.env`, and a digest release path in `ops/deploy.sh`. The bounded smoke
call itself is `feature-036` (TUI-004); this change builds the access, hosting, and gateway
it will sit on. The decisions below were confirmed during plan review on 2026-12-22.

## Goals / Non-Goals

**Goals:** minimal application tester sessions with revocation, expiry and suspension; the
page hosted versioned behind the existing Nginx with a reachable sign-in route; a same-origin
`/api/demo/` gateway that injects the upstream key server-side and a backend that verifies
both key and session; the demo page able to sign a tester in, restore the session and sign
out.

**Non-Goals:** the model smoke call and its feature flag (`feature-036`), interaction records
(TUI-005), self-service or invite-flow tester management, refresh tokens, per-tester usage
budgets and bounded call limits (TUI-004) — the sign-in throttle in this change covers only
credential guessing — multi-user platform accounts, and any UI beyond the single page.

## Decisions

### Routes, sign-in reachability and state restore

The SPA is built with Vite `base: "/demo/"`. Nginx serves `/demo/login/` and `/demo/assets/`
without a session cookie; `/demo/` (and `/demo/index.html`) checks for the presence of the
`demo_session` cookie and answers `302 /demo/login/` when it is absent (a shallow gate — every
API route revalidates fully). This keeps the protected page unserved to anonymous requests
while making the sign-in form reachable. The same SPA detects `/demo/login/` versus `/demo/`,
calls `GET /api/demo/v1/session` on load to restore the signed-in/suspended state (HttpOnly
cookies are not readable by JS), navigates to `/demo/` after sign-in and to `/demo/login/`
after sign-out. `GET /api/demo/v1/session` is also the demo-protected probe for the session
dependency tests.

### Session contract and cookie

- `POST /api/demo/v1/session` accepts a strict JSON body `{"username","secret"}` only
  (`extra="forbid"`, username trimmed 1–64, secret 1–512); invalid bodies are the published
  `422` envelope. Credentials are verified with `hmac.compare_digest` against the stored
  plaintext secret; the pbkdf2 helper stays in `app/services/demo_testers.py` unused, kept for
  the in-place rehash path.
  Success is `200 {"username": "...", "status": "active" | "suspended"}` plus
  `Set-Cookie: demo_session=<signed>; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=43200`.
  Unknown, wrong, revoked or expired credentials answer `401` with the published envelope
  `{"error":{"code":"unauthorized","message":"Invalid demo credentials"}}` and set no cookie.
- `GET /api/demo/v1/session` returns `200 {"username": "...", "status": "active"}` for a valid
  active session, `200 {"username": "...", "status": "suspended", "notice": "Demo access is
  suspended"}` for a suspended tester, and `401` with fixed message `Invalid or missing demo
  session` for any invalid, forged, expired or revoked session.
- `DELETE /api/demo/v1/session` always answers `204` with no body and clears `demo_session`
  (`Max-Age=0`, same attributes), even when no valid session cookie is present.
- The cookie is a stateless HMAC-SHA256-signed token containing `username` and `exp`, signed
  with `DEMO_SESSION_SECRET`; TTL is a fixed 12 hours (`Max-Age=43200`) with no refresh. No
  secret is stored in the cookie. The tester row is rechecked on every demo request, so
  revocation, expiry, suspension and reactivation take effect immediately.
- Suspended testers can sign in and open the page. Any future demo route beyond the session
  returns `200 {"status": "suspended", "notice": "Demo access is suspended"}` without
  executing; in this change `GET /api/demo/v1/session` carries that suspended state.

### Sign-in throttle and attempt logging

Failed sign-in attempts are counted per normalized username in the application process:
5 failures within 15 minutes make further attempts for that username answer the same `401`
envelope as any other refused sign-in — no `429` is introduced, so the published
`error-contract` stays untouched and an attacker gets no lockout oracle. A successful
sign-in and the end of the window reset the counter. The counter is keyed by username, not
by address: the demo group is small and its usernames are known in advance, so an
address-based key would only add trust in `X-Forwarded-For` without closing anything. The
counter lives in the single uvicorn worker and resets on container restart — accepted, since
the 48-bit keyspace stays out of reach of guessing even without the limit.

Every sign-in attempt writes one structured line
`event=demo_sign_in username=<u> outcome=<ok|failed> ip=<addr> ua="<truncated>"` through the
application logger; the submitted or stored secret never reaches a log, and the address comes
from the tracked proxy headers. These lines answer the two operational questions — is someone
guessing credentials (a chain of `failed` for one username), and is one key being used from
many devices (`ok` for one username across addresses) — without an audit table in the
database.

### Shared API key and fail-closed secret

All `/api/demo/*` routes (sign-in, sign-out, session probe and any future demo route) require
the existing shared `X-API-Key` via `require_api_key` in addition to the tester session where
applicable; identity never comes from that key. The gateway injects the key server-side, so
the browser never sees it; a direct backend call without the key is refused `401` even with a
cookie. The key itself remains the existing service-wide `API_KEY`; no second key is
introduced.

`DEMO_SESSION_SECRET` is a `SecretStr` with an empty default in `.env.example`. While it is
empty, the application still starts and every `/api/demo/*` route answers `503` with the
fixed `service_unavailable` envelope, so an automatic deploy cannot break the service before
the operator installs the secret. A non-empty secret must be at least 32 characters; the
runbook gives the generation and installation steps without printing the value.

### Database and operator provisioning

One Alembic migration adds `demo_testers`: application-generated `id UUID` primary key,
`username VARCHAR(64)` unique (normalized `strip().lower()`, `[a-z0-9._-]`, 1–64 characters),
`secret VARCHAR(64)` storing the plaintext key (`secrets.token_urlsafe(6)` — exactly 8
base64url characters, ~48 bits, never written to any log), `expires_at TIMESTAMPTZ NULL`,
`revoked_at NULL`, `suspended_at NULL`, `created_at` and `updated_at` UTC. The stored value
stays self-describing for the escalation path: a value starting with
`pbkdf2_sha256$600000$` is a hash, anything else is a plaintext key, so both forms can
coexist during an in-place rehash migration — plaintext can always become a hash, never the
reverse.

A CLI module `app/cli/demo_testers.py` (invoked as `python -m app.cli.demo_testers`) runs in
a one-off container through `ops/demo-testers.sh` from `/opt/ai-researcher`: the wrapper reads
the current digest from `.deploy/release-state.json`, exports `IMAGE_DIGEST`, and runs
`docker compose -p ai-researcher -f compose.prod.yml run --rm --no-deps api python -m
app.cli.demo_testers "$@"`. Commands: `add <username> [--days N]` (prints the generated
key once), `show <username>` (prints the stored key again), `reissue <username>` (replaces
the key with a newly generated one and prints it — the old key stops authenticating
immediately), `suspend <username>`, `activate <username>` (clears suspension only; revoked is
terminal), `revoke <username>`, `list` (username, status `active|suspended|expired|revoked`,
expiry; the key appears only in `add`/`show`/`reissue` output, never in `list` or any log).
Status precedence is revoked, expired, suspended, active;
migrations are applied by the release before testers are provisioned. The test fixture
truncation adds `demo_testers`, and the migration head test is updated.

### Nginx as the gateway, key in a host-only snippet

The tracked `ops/nginx/ai-researcher.conf` gains the `/demo/login/` and `/demo/assets/` static
locations, the cookie-gated `/demo/` redirect, and `location /api/demo/` proxying to
`http://127.0.0.1:8000` with `proxy_read_timeout 30s` and the tracked proxy headers. The
upstream key is supplied by `include /etc/nginx/snippets/ai-researcher-demo-key.conf` inside
that location; the snippet is `root:root`, mode `600`, contains only
`proxy_set_header X-API-Key "...";` and is created on the host from `.env` without printing
the value. `proxy_set_header` overrides any client-sent `X-API-Key`. The tracked site file
stays byte-identical to the deployed one. Build-host verification uses a disposable Nginx
container with a temporary certificate and a stub snippet carrying a fake key; real
`nginx -T` output is never printed because it would include the snippet.

### Versioned assets outside the checkout, symlink switch

The built `demo/dist/` is published to `/opt/ai-researcher-demo/versions/<full-git-sha>/`
with a `manifest.json` recording the source SHA and publish time, and the symlink
`/opt/ai-researcher-demo/current` switches atomically through a temporary symlink plus
`mv -Tf`. The directory lives outside `/opt/ai-researcher` so publishing never dirties the
release checkout. `ops/publish-demo.sh` requires a clean checkout and an existing `demo/dist/`
(it does not build), refuses to overwrite an existing version, copies into a temporary
directory then moves it into place, uses `deploy:deploy` ownership and `755/644` permissions,
and supports `--rollback <sha>` to switch `current` back without touching the API container
or database. Retention is manual. The client build stays outside the API image; publishing
is an operator action like the manual digest fallback, and the CI check pipeline stays
non-deploying.

### Cross-origin resistance and credential boundary

The cookie is `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`; cross-site browser calls do not
carry it and no CORS headers are added to demo routes. The client sends only relative
same-origin requests and never reads/stores the cookie or any API key. Runbook updates cover
`DEMO_SESSION_SECRET`, snippet creation, tester CLI order, UI build/publish/rollback and the
fail-closed state.

## Risks / Trade-offs

- [The page's cookie-presence gate is shallow] → Document it as a convenience gate only; every
  demo API route revalidates the signed cookie and the tester row, so nothing protected is
  reachable without a valid session.
- [The upstream key moves into an Nginx snippet on the host] → Mode `600` root-owned, outside
  Git and the image, same disclosure surface as `.env`; never printed and `nginx -T` is not
  run with the real snippet.
- [A stateless cookie survives tester revocation until rechecked] → The row is rechecked on
  every demo request, making revocation immediate; the cookie also carries a 12-hour `exp`.
- [The shared service API key is reused] → The browser never receives it; demo access still
  requires an individual session, and a stolen key alone cannot open a demo account.
- [Tester secrets are stored plaintext] → A database or backup leak exposes usable keys until
  their expiry; accepted for a temporary invited demo: every tester gets an expiry, the
  per-username throttle bounds guessing, every attempt is logged, and the retained pbkdf2
  helper plus the self-describing stored format allow an in-place rehash migration at any
  time (the reverse is impossible). On suspected compromise: `suspend` → rehash migration →
  `reissue`, which also invalidates every old copy of the key. The upstream API key never
  enters the database or the browser, so the blast radius is one demo session.
- [The sign-in throttle is in-memory and resets on restart] → Accepted: one worker, a handful
  of testers, and 8-character keys remain unguessable at realistic rates even without the
  limit; per-tester budgets arrive with TUI-004 (`feature-036`); the fixed `401` message gives
  no username enumeration.
- [The session cookie uses `Path=/`, wider than the demo prefix] → Required so the Nginx
  `/demo/` presence gate can see it; the application reads it only on `/api/demo/*`, and it
  carries no secret.
- [Hosted static release is a manual operator step] → Consistent with the manual digest
  fallback; automation can follow later without changing this contract.

## Migration Plan

One Alembic migration adds `demo_testers`; `down` drops it. The migration is edited in place
(the branch is unmerged and no release carries this schema) rather than stacked: the column
is `secret`, not `secret_hash`. Rollback of the whole change:
remove the new Nginx locations and snippet, run the migration down, delete the demo asset
directories and restore the previous symlink. The API image, public `/api/v1` contracts, and
the database schema of existing entities are untouched.
