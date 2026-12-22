# Design

## Context

See [proposal.md](proposal.md). The React shell from `feature-034` builds to static assets but has nowhere to be served, no way for a tester to prove identity, and no server-side path that carries the upstream key. The VPS already runs: host Nginx (tracked site file), the API container on `127.0.0.1:8000`, secrets in `/opt/ai-researcher/.env`, and a digest release path in `ops/deploy.sh`. The bounded smoke call itself is `feature-036` (TUI-004); this change builds the access, hosting, and gateway it will sit on.

## Goals / Non-Goals

**Goals:** minimal application tester sessions with revocation and expiry; the page hosted versioned behind the existing Nginx; a same-origin `/api/demo/` gateway that injects the upstream key server-side; the demo page able to sign a tester in and out.

**Non-Goals:** the model smoke call and its feature flag (`feature-036`), interaction records (TUI-005), self-service or invite-flow tester management, refresh tokens, rate limits and budgets (TUI-004), multi-user platform accounts, and any UI beyond the existing single page.

## Decisions

### Minimal application session, not Nginx basic auth

The user chose an application session over host `htpasswd`. The minimum that still satisfies "individual, temporary, revocable": one Alembic table `demo_testers` (`username` unique, `secret_hash`, an **optional** `expires_at` — unset means valid until manually revoked — `revoked_at`, an **optional** `suspended_at` for per-tester suspension, `created_at`/`updated_at`), a `POST /api/demo/v1/session` route that verifies a submitted secret against a stdlib `hashlib.pbkdf2_hmac` hash with `hmac.compare_digest`, and a stateless HMAC-signed cookie (`username`, `exp`) signed with the new `DEMO_SESSION_SECRET` setting (a `SecretStr`, in `.env` on the host, in `.env.example` empty, never logged). No new dependency, no session table, no refresh flow. Revocation and any set expiry are enforced by rechecking the tester row on every demo request, so a signed cookie alone is never enough.

Suspension is a third lever, deliberately softer than revocation: a suspended tester can still sign in and open the page, but every demo route beyond the session answers with a safe `200` suspended notice in the response body instead of executing. This stays inside the published error-contract status set — the demo prefix is not public `/api/v1`, and adding a `403` there would need an error-contract delta for no benefit. Because the tester row is already rechecked per request, suspension and reactivation take effect on the next request with no extra machinery. In full: revoking the account is the "who may enter" lever; suspending is the "this tester's paid flow is paused" lever; the global "do paid calls run at all" lever remains the demo feature flag and budget of TUI-004 (`feature-036`), not account state. The URL pair decided here (deferred from `feature-034`): page at `/demo/`, API prefix `/api/demo/v1/`.

### Provisioning through a one-off container

Following the release-migration pattern, an operator script (`ops/demo-testers.sh`) runs a small CLI module in a one-off container from the current image: `add <username> [--days N]` prints a one-time generated secret for out-of-band delivery; `suspend`/`activate <username>` toggle the per-tester suspension flag; `revoke <username>` sets `revoked_at`; `list` shows status. Plaintext secrets are generated once, printed once, and never stored or logged.

### Nginx as the gateway, key in a host-only snippet

The tracked `ops/nginx/ai-researcher.conf` gains: a `location /demo/` alias to the host assets directory, gated on the session cookie's *presence* (a shallow gate — every data route revalidates fully in the application); and a `location /api/demo/` that proxies to the container and injects `proxy_set_header X-API-Key` from a host-only include (`/etc/nginx/snippets/ai-researcher-demo-key.conf`, mode `600`, never in Git). `proxy_set_header` overwrites any client-sent value, so browser-supplied keys are ignored by construction. The tracked file remains byte-identical to the deployed one, as the repository rule requires.

### Versioned assets, symlink switch, no API redeploy

`ops/publish-demo.sh` copies `demo/dist/` into `/opt/ai-researcher/demo/<version>/` and atomically repoints a `current` symlink; Nginx aliases the symlink, so publishing and rolling back the page never restart the API container. Versions accumulate for rollback; retention is manual. The publish is an operator action like the manual digest release, not a CI step — the check pipeline stays non-deploying.

### Cross-origin resistance without new machinery

The cookie is `HttpOnly`, `Secure`, `SameSite=Lax`: cross-site browser calls do not carry it, and no CORS headers are added to demo routes, so a foreign origin gets no usable credentialed access. Direct API calls with the upstream key but no session still fail application-side, because demo routes authorize on the session, never on `X-API-Key`.

## Risks / Trade-offs

- [The page's cookie-presence gate is shallow] → Document it as a convenience gate only; every demo API route revalidates the signed cookie and the tester row, so nothing protected is reachable without a valid session.
- [The upstream key moves into an Nginx snippet on the host] → Mode `600`, outside Git and the image, same disclosure surface as `.env`; the snippet is never printed by scripts or logs.
- [A stateless cookie survives tester revocation until rechecked] → The row is rechecked on every demo request, making revocation immediate; the cookie also carries its own short `exp`.
- [Hosted static release is a manual operator step] → Consistent with the manual digest fallback; automation can follow later without changing this contract.

## Migration Plan

One Alembic migration adds `demo_testers`; `down` drops it. Rollback of the whole change: remove the two Nginx locations, remove the snippet, run the migration down, delete the assets directories. The API image, public `/api/v1` contracts, and the database schema of existing entities are untouched.
