# Local Demo Development

How to run the Math Tutor demo locally: FastAPI backend against the `dev` Neon
database, the Vite frontend on `localhost`, and a temporary tester account.
Use the `dev` database and local-only secrets; never point local work at the
production database or commit local credentials.

## Prerequisites

- `uv` environment synced from `uv.lock`.
- Node.js and npm available.
- A working local `.env` with `DATABASE_URL` for the Neon `dev` branch
  (`?sslmode=require`) and a non-empty `API_KEY`.
- The `demo_testers` migration applied to `dev` (head `20261222_0001`).

If the terminal reports `password authentication failed` even after `.env` was
updated, an inherited `DATABASE_URL` environment variable is overriding the
file (pydantic-settings gives process environment precedence over `.env`).
Clear it in the current PowerShell session before running app commands:

```powershell
Remove-Item Env:DATABASE_URL
```

In Bash: `unset DATABASE_URL`.

Verify the dev database and migration:

```powershell
Remove-Item Env:DATABASE_URL
uv run alembic current
```

Expected: `20261222_0001 (head)`.

## Create a local tester in `dev`

The VPS wrapper `ops/demo-testers.sh` is for production containers. Locally
use the Python CLI against the `dev` database:

```powershell
Remove-Item Env:DATABASE_URL
uv run python -m app.cli.demo_testers add user --days 7
```

The command prints the username and an 8-character key. Save the key for
login; `list` never shows it. To retrieve an existing key:

```powershell
Remove-Item Env:DATABASE_URL
uv run python -m app.cli.demo_testers show user
```

Other local management commands work the same way: `reissue user --days 7`,
`suspend user`, `activate user`, `revoke user`, and `list`.

The stored key is plaintext in the temporary demo design; keep this `dev`
credential out of commits, screenshots and logs. Production testers are
provisioned only on the VPS after the production migration is applied.

## Run the backend

The demo API routes answer `503` while `DEMO_SESSION_SECRET` is empty. Set a
local-only random value of at least 32 characters for the backend process (do
not commit it). Generate one, for example:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Then start the backend with it:

```powershell
Remove-Item Env:DATABASE_URL
$env:DEMO_SESSION_SECRET = "<paste the generated value here>"
uv run fastapi dev
```

The backend listens on `http://127.0.0.1:8000`. Check readiness in another
terminal:

```powershell
curl.exe -sS http://127.0.0.1:8000/health/ready
```

Expected: `{"status":"ready","database":"connected"}`. A cold Neon `dev`
compute can make the first request slow; retry once.

## Run the frontend

`demo/vite.config.ts` includes a development-only proxy for `/api/demo`:

- default target: `http://127.0.0.1:8000`;
- target override: `DEMO_DEV_BACKEND`;
- for a local target, the proxy reads `API_KEY` from the repository `.env` in
  Node and adds `X-API-Key` to proxied requests; the key never enters the
  browser bundle.

Install locked dependencies once, then start Vite:

```powershell
cd demo
npm ci
npm run dev -- --host localhost
```

Open:

```text
http://localhost:5173/demo/login/
```

Use `localhost`, not `127.0.0.1`, so the browser treats the local origin
consistently for the `Secure` session cookie. Sign in with the username and
key printed by the CLI. The protected page is `/demo/`; sign-out calls
`DELETE /api/demo/v1/session`.

To point the local frontend at a remote VPS gateway instead of the local
backend:

```powershell
$env:DEMO_DEV_BACKEND = "https://<VPS_HOST>"
npm run dev -- --host localhost
```

For remote targets the local `API_KEY` is not sent by default; the VPS Nginx
gateway injects its own key. Set `DEMO_DEV_API_KEY` only if an explicit
non-gateway backend requires it. The remote demo must already be activated
(migration, Nginx `/api/demo/` gateway, `DEMO_SESSION_SECRET`, testers). The
development proxy forwards `Origin` equal to the remote target origin so the
exact-Origin Math gateway accepts local mutations; set `DEMO_DEV_ORIGIN` only
when the configured demo origin differs from the target URL.

## Checks

```powershell
cd demo
npm test
npm run build
```

Both commands are offline and secret-free. The production build uses the
`/demo/` base path and must not contain an API key or tester secret.

## Troubleshooting

- **`the demo tester store is unavailable` / `password authentication
  failed`**: clear inherited `DATABASE_URL` or fix the `dev` connection string
  in `.env`; confirm `uv run alembic current` reaches `20261222_0001`.
- **Demo API returns `503`**: `DEMO_SESSION_SECRET` is empty or shorter than
  32 characters in the running backend process.
- **Login returns `401`**: wrong username/key, expired period or a revoked
  tester. The page shows `Demo access period has expired` for an expired
  period; `suspend`/`activate` are separate from `revoke`.
- **Frontend cannot reach `/api/demo`**: confirm the backend runs on port
  `8000`, or set `DEMO_DEV_BACKEND` to the correct origin.
- **Cookie is not restored on local HTTP**: use `http://localhost:5173`; if
  the browser still refuses the `Secure` cookie, use local HTTPS for the dev
  server (self-signed certificate) rather than weakening the production
  cookie policy.
