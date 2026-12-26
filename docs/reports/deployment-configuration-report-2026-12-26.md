# Current Deployment Configuration and Operations Report — 2026-12-26

Status: Current-state reference | Repository: `ai-researcher-py` | Date: 2026-12-26

This report describes how the deployed AI Researcher API, the React demo client, the
GitHub release channels, the host Nginx gateway and the Neon database are configured and
how they work as of 2026-12-26. It complements the deployment runbooks for rebuilding
the deployment on another server.

**No secret values are included.** Host addresses, credentials, private keys, host
fingerprints and provider secrets below use placeholders. The current-state snapshot retains
non-secret commit SHAs, workflow run IDs and timestamps:

| Placeholder | Meaning |
|---|---|
| `<VPS_HOST>` | Public VPS hostname or IP name used in `server_name` and TLS paths |
| `<VPS_IP>` | Public VPS IPv4/IPv6 address |
| `<PUBLIC_BASE_URL>` | HTTPS origin, for example `https://<VPS_HOST>` |
| `<GHCR_IMAGE_REPOSITORY>` | GHCR repository, for example `ghcr.io/<owner>/<repo>`; production scripts currently expect `ghcr.io/abr-ya/ai-researcher-py` |
| `<API_IMAGE_DIGEST>` | Exact `ghcr.io/<owner>/<repo>@sha256:<64 hex>` running in production |
| `<API_KEY>` | Shared API key in the VPS `.env`; never in Git, GitHub or the browser |
| `<DATABASE_URL>` | Neon PostgreSQL URL including `?sslmode=require` |
| `<DEMO_SESSION_SECRET>` | At least 32-character cookie-signing secret in the VPS `.env` |
| `<LLM_API_KEY>` | polza.ai provider credential in the VPS `.env` |
| `<TMDB_READ_ACCESS_TOKEN>` | TMDB v4 read token in the VPS `.env` |
| `<DEPLOY_API_PRIVATE_KEY>` | Private key matching the `github-deploy` forced-command account |
| `<DEPLOY_DEMO_PRIVATE_KEY>` | Private key matching the `github-react-production` forced-command account |
| `<DEPLOY_KNOWN_HOSTS>` | Verified single-line `known_hosts` entry for `<VPS_HOST>` |
| `<HOST_KEY_FINGERPRINT>` | Verified ED25519 host-key fingerprint of `<VPS_HOST>` |
| `<CURRENT_MASTER_SHA>` | Full 40-character `master` commit SHA |
| `<CURRENT_API_SHA>` | Full 40-character Git SHA of the running API image revision label |
| `<CURRENT_DEMO_SHA>` | Full 40-character Git SHA served by `/demo/manifest.json` |

## 1. Architecture at a glance

```text
Tester browser
   | HTTPS
   v
Host Nginx (ports 80 -> 301 HTTPS, 443 TLS via Let's Encrypt)
   |-- /demo/login/, /demo/assets/, /demo/manifest.json --> /opt/ai-researcher-demo/current/
   |-- /demo/, /demo/index.html (cookie demo_session present) --> same SPA index
   |-- /api/demo/  --> http://127.0.0.1:8000  (injects X-API-Key from root-only snippet)
   |-- /api/v1/movie-research/query (90 s read timeout) --> http://127.0.0.1:8000
   |-- / (30 s read timeout) --> http://127.0.0.1:8000

GitHub Actions
   |-- CI (secret-free) --> push-event success on master
   |-- Publish image (workflow_run) --> select -> GHCR publish -> production deploy -> demo -> report
   |-- React release (workflow_dispatch + workflow_call) --> build/sealed artifact --> restricted SSH --> publish/verify
   |-- Seed release state (workflow_dispatch) --> release-state-api / release-state-demo artifacts

VPS host
   |-- Docker container ai-researcher-api-1 --> Neon PostgreSQL (external, TLS)
   |-- /opt/ai-researcher/.deploy/             --> lock, release state, deploy log
   |-- /opt/ai-researcher-demo/versions/<sha>/ --> immutable demo versions
   |-- /opt/ai-researcher-demo/current         --> atomic symlink to served demo version
   |-- /usr/local/sbin/ai-researcher-*         --> root-owned release triggers/publisher
   |-- /etc/nginx/snippets/ai-researcher-demo-key.conf --> root:root 600 gateway key
```

## 2. API service (FastAPI + PostgreSQL)

### 2.1 Runtime container

- Compose project: `ai-researcher`; service: `api`.
- Production file: `compose.prod.yml`, which runs an immutable GHCR image by digest and
  never builds on the host:
  `image: ${IMAGE_DIGEST:?…}`.
- Emergency source-built fallback: `docker-compose.yml` (`docker compose -p ai-researcher
  -f docker-compose.yml up -d --build`), used only from a clean `master` checkout.
- Image: built by `docker/Dockerfile` from `uv.lock` with `uv sync --locked --no-dev`;
  includes only runtime inputs; runs as non-root `app` user (uid 10001).
- Port: only `127.0.0.1:8000:8000`; the API is never published on a public interface.
- Process/restart: `init: true`, `restart: unless-stopped`,
  `stop_grace_period: 60s`.
- Healthcheck: `python -c` urllib request to `http://127.0.0.1:8000/health/ready`
  every 30 s, timeout 10 s, 3 retries, 20 s start period.
- Entrypoint `docker/entrypoint.sh` only execs the server. It **never runs migrations**.
- Database: external Neon PostgreSQL via `DATABASE_URL` ending in `?sslmode=require`;
  production is the `main` branch, development is the `dev` branch of the same Neon project
  with a separate password; tests use a disposable PostgreSQL container and never Neon.

### 2.2 Application environment settings

`.env` lives only at `/opt/ai-researcher/.env`, owned `deploy:deploy`, mode `600`.
The same names are documented empty/example-only in `.env.example`; **never print `.env`,
`docker compose config` or `docker inspect` environment**.

| Variable | Production shape | Purpose |
|---|---|---|
| `APP_ENV` | `production` (Compose sets it) | Runtime mode |
| `APP_NAME` | `AI Researcher` default | Service name |
| `API_V1_PREFIX` | `/api/v1` default | Public REST prefix |
| `LOG_LEVEL` | `${LOG_LEVEL:-INFO}` | Log level |
| `DATABASE_URL` | `<DATABASE_URL>` | Neon connection string; required by Compose |
| `API_KEY` | `<API_KEY>` | Shared `X-API-Key`; required by Compose; also injected by Nginx for `/api/demo/` |
| `DEMO_SESSION_SECRET` | `<DEMO_SESSION_SECRET>` | Signs `demo_session`; empty makes all `/api/demo/*` fail closed `503`; set value must be ≥32 chars |
| `LLM_ENABLED` | operator value, default `false` | Enables polza.ai calls; production activation requires `true` |
| `LLM_PROVIDER` | `polza` default | Supported gateway |
| `LLM_BASE_URL` | `https://polza.ai/api/v1` default | HTTPS OpenAI-compatible endpoint |
| `LLM_API_KEY` | `<LLM_API_KEY>` | Provider secret, masked by settings; required when `LLM_ENABLED=true` |
| `LLM_MODEL` | `deepseek/deepseek-v4.1-flash-1214` default | Default model |
| `LLM_TIMEOUT_SECONDS` | `30` default | Per-call provider deadline |
| `LLM_MAX_OUTPUT_TOKENS` | `2000` default | Per-call output cap |
| `LLM_TEMPERATURE` | empty default | Optional sampling temperature 0–2 |
| `TMDB_ENABLED` | operator value, default `false` | Enables movie-data calls; production activation requires `true` |
| `TMDB_BASE_URL` | `https://api.themoviedb.org/3` default | Official HTTPS TMDB API origin |
| `TMDB_READ_ACCESS_TOKEN` | `<TMDB_READ_ACCESS_TOKEN>` | TMDB v4 bearer token, required when enabled |
| `TMDB_TIMEOUT_SECONDS` | `5` default | Per-request TMDB deadline |

Provider access was activated live in `ops-016`; actual flags/credentials remain
operator-managed in `.env`. Never place these values in Git, GitHub secrets, the demo image,
browser assets, or command arguments.

### 2.3 Public API surface

- Health: `GET /health` → `{"status":"ok"}`; `GET /health/ready` → `200`
  `{"status":"ready","database":"connected"}` or `503` when unavailable/unconfigured.
- `/api/v1/*` requires `X-API-Key`; errors use the published envelope
  `{"error":{"code","message","details"?}}` and never leak secrets or stack traces.
- Research: `POST /api/v1/research`, `GET /api/v1/research`,
  `GET /api/v1/research/{id}`, `DELETE /api/v1/research/{id}`.
- Movie Research: `POST /api/v1/movie-research` and
  `POST /api/v1/movie-research/query` (bounded Q&A; Nginx read timeout 90 s for that exact
  location).
- Demo session: `POST /api/demo/v1/session`, `GET /api/demo/v1/session`,
  `DELETE /api/demo/v1/session`; every `/api/demo/*` route also requires `X-API-Key` at the
  application layer, supplied by the Nginx gateway.
- OpenAPI/Swagger UI is served at `/docs` by the FastAPI application.

### 2.4 Schema and migrations

- Alembic migrations are the only schema mechanism; `create_all()` is forbidden in
  startup paths.
- Current head: `20261222_0001` (`research` table + `demo_testers` table).
- `ops/deploy.sh` runs `alembic current`/`alembic heads` in a one-off container from the
  candidate image before switching. If already at head, migration is skipped. If a schema
  change is needed on an existing deployment, `--rollback-compatible` requires a prior
  dev-branch compatibility proof; migrations are never downgraded automatically.
- Release evidence/state files: `/opt/ai-researcher/.deploy/release-state.json`,
  `deploy-log.jsonl`, `lock`; directory/state are restricted (`700`/`600`) and git-ignored.

## 3. Demo client, tester access and gateway

### 3.1 Demo static client

- Source: `demo/` — standalone React 19 + TypeScript + Vite client; not part of the API
  image or `uv.lock`. Build with Node 24:
  `cd demo && npm ci && npm test && npm run build`.
- Vite `base: "/demo/"`; production assets are `/demo/assets/index-<hash>.js`.
- Views: `/demo/login/` (sign-in form) and `/demo/` (protected page); the SPA uses relative
  same-origin routes and never reads `document.cookie`, `API_KEY`, or `VITE_*` secrets.
- API calls: `POST/GET/DELETE /api/demo/v1/session` only; login/restore/suspended/sign-out
  states; no developer fixture selector in the production build.
- Local development with production gateway:
  `DEMO_DEV_BACKEND=<PUBLIC_BASE_URL> npm run dev -- --host localhost`; proxy runs in Node,
  the VPS gateway injects the key, and the browser uses `http://localhost:5173/demo/login/`.

### 3.2 Host storage and publication

- Demo store root `/opt/ai-researcher-demo` (`deploy:deploy`):
  - `versions/<full-40-hex-sha>/` — immutable published version with `index.html`,
    `assets/`, `manifest.json` (`schema`, `source_sha`, `published_at` UTC);
  - `current` — relative symlink `versions/<sha>`, switched atomically via temporary
    symlink + `mv -Tf`;
  - `.staging/<sha>/` — restricted (`700`) staging directory from the delivery channel.
- Ownership/modes: published files `deploy:deploy`, directories `755`, files `644`.
- `ops/publish-demo.sh` (root-owned installed copy `/usr/local/sbin/ai-researcher-publish-demo`):
  - default mode publishes `demo/dist` from a clean checkout at `HEAD`;
  - `--staged <dir>` verifies a verified staging directory with manifest, takes
    `/opt/ai-researcher/.deploy/lock`, refuses conflicting overwrites, reuses identical
    content idempotently, copies via temporary directory, fixes ownership/modes and switches
    `current`;
  - `--rollback <full-sha>` atomically repoints `current` to an already published version
    without touching the API container or database.
- Retention: keep the version selected by `current` and at least the previous version;
  prune older versions and published/abandoned `.staging/<sha>/` directories manually.
- `/demo/manifest.json` is public (no cookie) and served with `Cache-Control: no-store`; it
  contains only source SHA and UTC publish time.

### 3.3 Nginx public routes and same-origin gateway

Site file: tracked `ops/nginx/ai-researcher.conf`, installed byte-identically at
`/etc/nginx/sites-available/ai-researcher.conf`, enabled in `sites-enabled/`, reloaded after
`nginx -t`:

| Location | Behavior |
|---|---|
| `/` | `proxy_pass http://127.0.0.1:8000`; 30 s read / 5 s connect timeouts; standard `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto` headers |
| `= /api/v1/movie-research/query` | Same proxy with 90 s read timeout for the 45 s application budget |
| `= /demo/manifest.json` | Serves current version manifest, public, `no-store` |
| `= /demo/login/` | Public SPA index from `current`, `no-store` |
| `^~ /demo/assets/` | Public static assets from `current/assets/` |
| `= /demo/`, `= /demo/index.html` | Requires `demo_session` cookie presence; without it `302 /demo/login/`; with it serves SPA index, `no-store` (shallow gate; API revalidates fully) |
| `/demo/` other | `404` |
| `/api/demo/` | Proxies to `127.0.0.1:8000`, 30 s read timeout, includes root-only snippet overriding any client-supplied `X-API-Key` |
| port 80 | `301 https://$host$request_uri` |

- Host-only snippet: `/etc/nginx/snippets/ai-researcher-demo-key.conf`,
  `root:root`, mode `600`, one line `proxy_set_header X-API-Key "<API_KEY>";`, created from
  the VPS `.env` without printing; recreate when `API_KEY` rotates.
- Never run `nginx -T` on the host with the real snippet; it would print the key.
- TLS: Let's Encrypt certificate for `<VPS_HOST>` under
  `/etc/letsencrypt/live/<VPS_HOST>/fullchain.pem` and `privkey.pem`; Certbot standalone
  issuance/renewal with Nginx stop/start hooks; TLS 1.2/1.3; monthly
  `certbot renew --dry-run` is the current guard.
- Host has no project-specific firewall and is shared; host-wide SSH/firewall hardening is
  tracked as `debt-003-shared-host-ssh-hardening`.

### 3.4 Demo tester access and session behavior

- Table `demo_testers` (migration `20261222_0001`): app-generated UUID `id`, unique
  normalized lowercase `username` (1–64, `[a-z0-9._-]`), short generated 8-character plaintext
  key, optional/structural expiry (default 14 days, no unlimited period), nullable
  `revoked_at`/`suspended_at`, UTC `created_at`/`updated_at`. Plaintext storage is a
  deliberate temporary-demo trade-off documented in the runbook.
- Operator CLI: `python -m app.cli.demo_testers` run in a one-off container from the
  recorded digest through `ops/demo-testers.sh` on the VPS:
  `add <username> [--days N]`, `show`, `reissue [--days N]`, `suspend`, `activate`,
  `revoke`, `list`.
- Sign-in throttle: per-username in-memory counter (5 consecutive failures locks for 15
  minutes; blocked attempts receive the same `401 Invalid demo credentials`; resets on
  success or window end/container restart).
- Attempt log: one structured line per credential attempt with username, outcome
  (`ok|failed`), source IP from trusted gateway headers and truncated user agent; the
  submitted/stored secret is never logged.
- `POST /api/demo/v1/session`: strict `{username, secret}` body; success returns
  `{"username","status":"active"|"suspended"}` and sets `Set-Cookie:
  demo_session=<signed>; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=43200`; invalid,
  unknown, expired or revoked credentials return `401` with `Invalid demo credentials` and
  no cookie; invalid body returns `422`.
- Cookie: stateless HMAC-SHA256 signed payload containing username and `exp` (12 hours),
  keyed by `DEMO_SESSION_SECRET`; no secret in the cookie. Every demo request rechecks the
  tester row, so suspension/revocation/expiry/reactivation take effect immediately.
- `GET /api/demo/v1/session`: active → `200 {"username","status":"active"}`; suspended →
  `200 {"username","status":"suspended","notice":"Demo access is suspended"}`; otherwise
  `401 Invalid or missing demo session`.
- `DELETE /api/demo/v1/session`: always `204` with no body, clears `demo_session`
  (`Max-Age=0`, same attributes).
- Suspended testers may sign in/open the page but protected demo behavior returns the
  suspended notice without executing; all `/api/demo/*` routes also fail closed `503` while
  `DEMO_SESSION_SECRET` is empty.

## 4. Release automation and GitHub configuration

### 4.1 Workflows in `.github/workflows/`

| Workflow | Trigger | Role |
|---|---|---|
| `ci.yml` | `push`/`pull_request` to `master` | Secret-free checks: `checks` job (uv sync locked, Ruff, pytest against PostgreSQL 17 service on 5433) and `demo-client` job (Node 24, npm ci/test/build in `demo/`) |
| `release.yml` | `workflow_run` on CI completed for `master` | Selective automatic release: `select` → `publish` (API) → `deploy` (API) → `demo` (reusable React release) → `report` |
| `react-release.yml` | `workflow_dispatch` (manual) and `workflow_call` (automatic demo job) | Exact-SHA React artifact package/verify, restricted delivery/publish, HTTPS verification, automatic rollback on failed automatic verification, demo release-state upload, per-release report |
| `release-state.yml` | `workflow_dispatch` (Seed release state) | Validates deployed SHA is on `master`, writes and uploads `release-state-api` or `release-state-demo` artifact |

### 4.2 Selective release selection (ops-019)

- `ops/release-selection.py` implements `write-state`, `fetch-state` and `select`.
- Last-deployed state is stored in GitHub Actions artifacts:
  `release-state-api` (schema 1, component api, full SHA, published GHCR digest, UTC
  `recorded_at`) and `release-state-demo` (schema 1, component demo, full SHA, UTC
  `recorded_at`); retention 90 days.
- Successful API `deploy` uploads `release-state-api` only after deploy success; successful
  demo release uploads `release-state-demo` only after HTTPS verification success. Failed or
  skipped jobs upload nothing.
- `select` fetches the latest non-expired artifact for each component through the GitHub
  Actions API (`actions:read`), rejects missing/expired/malformed/non-ancestor state, rejects
  a head that differs from `origin/master` (stale release), computes per-component
  `git diff --name-only <state-sha>..<head>` and applies the audited path matrix:

| Changed path class | Paths | API target | Demo target |
|---|---|---|---|
| Demo | `demo/**` | No | Yes |
| API | `app/**` (except shared demo paths), `migrations/**`, `tests/**`, `docker/**`, `pyproject.toml`, `uv.lock` | Yes | No |
| Shared contract | `app/api/demo/**`, `app/schemas/demo.py`, `ops/nginx/ai-researcher.conf` | Yes | Yes |
| Release/shared infrastructure | `ops/**`, `.github/**`, unknown paths | Yes | Yes |
| Documentation only | `docs/**`, `README.md`, `AGENTS.md`, `openspec/**` | No | No |

- Combined releases run API `publish`/`deploy` first; `demo` is called through
  `workflow_call` only if API publish/deploy did not fail. A failed API stage skips demo; a
  failed demo verification restores the previous demo pointer via `rollback <full-sha>` and
  leaves the failed release visible.
- `report` job writes a separate summary with API target/previous SHA/publish/deploy/digest
  and demo target/previous SHA/release result.
- Manual redeploy paths remain: API `ops/deploy.sh '<digest>'` on the VPS; demo **React
  release** with a green 40-hex `master` SHA (must contain `ops/react-artifact.py`).
- **Current activation state (2026-12-26):** selective code is merged on `master`
  (`b723493...`), state artifacts `release-state-api` (seeded with API revision
  `6edd5e616c0c7800e36eac4edce615c257a22b2e` + its published digest) and
  `release-state-demo` (seeded with demo revision
  `9e2f5425d62005ebfda2f07709e063ac29d6aa5b`) exist, and the updated rollback-capable React
  trigger is installed. The first reconciliation selective release after seeding is pending
  (`ops-022` live acceptance). Until a state artifact exists for a component, its selection
  fails closed.

### 4.3 API automatic release details (`release.yml` → `publish`/`deploy`)

- `select` condition requires successful same-repository `push` CI on `master`.
- `publish` runs only when `needs.select.outputs.api == 'true'`; it:
  - checks out the exact CI head SHA;
  - builds `ghcr.io/<repository>` image for `linux/amd64` from `docker/Dockerfile` with
    labels (`org.opencontainers.image.source`, `org.opencontainers.image.revision`),
    refuses to replace an existing SHA tag, checks non-root user `app`, and runs
    `docker push`.
  - Produces the immutable `ghcr.io/<owner>/<repo>@sha256:<64 hex>` digest.
- `deploy` runs only when API was selected and publish succeeded; it has
  `environment: production`, `permissions: actions: read`, `concurrency: group production,
  cancel-in-progress: false`.
  - Uses Environment secrets `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS` and vars `DEPLOY_HOST`,
    `DEPLOY_USER`.
  - SSHes with strict host-key checking and a 600-mode temporary key file to
    `$DEPLOY_USER@$DEPLOY_HOST` with request `<sha> <digest>`.
  - Reads `HOST_RELEASE_RESULT=` JSON from the host; requires digest match and result
    `success` or `already-current`, and a `smoke_finished_utc` for success.
  - Writes report to GitHub step summary with SHA, digest, publish timings, VPS pull,
    migration, health, smoke and failure/rollback information.
- Production GitHub Environment `production`:
  - branch restriction: `master` only;
  - secrets: `DEPLOY_SSH_KEY` (`<DEPLOY_API_PRIVATE_KEY>`), `DEPLOY_KNOWN_HOSTS`;
  - variables: `DEPLOY_HOST=<VPS_HOST>`, `DEPLOY_USER=github-deploy`;
  - no application secrets (`DATABASE_URL`, `API_KEY`, provider keys stay on VPS).

### 4.4 Host-side API release path

- Forced-command account: `github-deploy`; its single
  `/home/github-deploy/.ssh/authorized_keys` line uses `restrict` and
  `command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-release-trigger"`; key-only SSH,
  no shell/forwarding.
- Sudoers drop-in `/etc/sudoers.d/ai-researcher-release-trigger` (mode `0440`):
  `Defaults:github-deploy env_keep += "SSH_ORIGINAL_COMMAND"` and
  `github-deploy ALL=(root) NOPASSWD: /usr/local/sbin/ai-researcher-release-trigger`.
- Root-owned installed trigger `/usr/local/sbin/ai-researcher-release-trigger` from
  `ops/release-trigger.sh`, mode `0755`, not writable by `deploy`:
  - accepts exactly `<40-hex master sha> <ghcr.io/abr-ya/ai-researcher-py@sha256:<64 hex>>`;
  - re-execs itself as `deploy` with a clean environment;
  - requires clean checkout on `master`, fetches `origin/master`, rejects stale SHA,
    fast-forwards to the requested SHA;
  - holds `/opt/ai-researcher/.deploy/lock` and executes `ops/deploy.sh` with
    `DEPLOY_LOCK_HELD=1 DEPLOY_EXPECTED_SHA=<sha> DEPLOY_STATE_DIR=/opt/ai-researcher/.deploy`.
- `ops/deploy.sh`:
  - validates project digest, takes/inherits host lock, checks free disk (default 800 MB),
    reconciles/records `.deploy/release-state.json` atomically;
  - pulls exact digest, checks image OCI revision label against expected SHA when given;
  - reads Alembic current/heads via one-off container; skips if at head; otherwise requires
    compatibility proof (`--rollback-compatible`) before `alembic upgrade head`;
  - runs `docker compose -p ai-researcher -f compose.prod.yml up -d --no-build` (or
    emergency `docker-compose.yml`),
  - bounded readiness (`/health/ready`), Docker health check, and
    `ops/smoke-test.sh --release` over HTTPS;
  - records timings and outcome in `.deploy/deploy-log.jsonl`; conditional rollback restores
    previous digest only when schema compatibility was established; retention removes only
    unused images from this project repository;
  - does not downgrade the database or migrate at startup.
- Manual fallback:
  `cd /opt/ai-researcher && ops/deploy.sh '<ghcr.io/...@sha256:...>'` with operator-reviewed
  digest; emergency source build only from clean `master` using `docker-compose.yml`.

### 4.5 React demo release and delivery channel

- Manual GitHub workflow **React release** (`react-release.yml`) accepts exact green
  `master` SHA (must be ancestor of `origin/master`, contain `ops/react-artifact.py`, and
  have a successful push-event CI run on `master`).
- Jobs:
  - `package`: checkout exact SHA, verify master ancestry and successful CI via GitHub API,
    `npm ci`/`npm test`/`npm run build`, `python3 ops/react-artifact.py pack` creating
    sealed `react-artifact.tar.gz` + manifest/checksum metadata; upload artifact
    `react-artifact-<sha>`.
  - `verify`: checkout exact SHA, download artifact, `ops/react-artifact.py verify`
    checksum/bytes/source SHA/archive shape without rebuilding.
  - `deliver`: Environment `react-production`; downloads/verifies artifact; strict SSH as
    `<DEPLOY_USER>@<DEPLOY_HOST>`; performs exactly two fixed forced commands through the
    React trigger:
    1. `<sha> <archive_sha256> <bytes>` with archive on stdin → staging under
       `/opt/ai-researcher-demo/.staging/<sha>/`;
    2. `publish <sha>` → root-owned staged publisher under host release lock;
    then runs `ops/react-release-verify.py` over HTTPS checking login page, served manifest
    SHA, referenced assets and unauthorized `/api/demo/v1/session` rejection;
    on failure of automatic verification with a previous SHA it invokes
    `rollback <previous_sha>` through the same channel; uploads demo release-state artifact
    only after verification success; writes run summary/report.
- GitHub Environment `react-production`:
  - branch restriction: `master` only;
  - secrets: `DEPLOY_SSH_KEY` (`<DEPLOY_DEMO_PRIVATE_KEY>`), `DEPLOY_KNOWN_HOSTS`;
  - variables: `DEPLOY_HOST=<VPS_HOST>`, `DEPLOY_USER=github-react-production`,
    `DEPLOY_BASE_URL=<PUBLIC_BASE_URL>`;
  - no application secrets.
- Host-side React delivery files (root-owned, installed from released `master`):
  - `/usr/local/sbin/ai-researcher-react-production-trigger` from
    `ops/react-production-trigger.sh` (`0755`); forced command for dedicated account
    `github-react-production`; accepts exactly upload tuple, `publish <sha>` or
    `rollback <sha>`; validates syntax, rejects control characters/extra args/paths; changes
    cwd to `/` before `runuser -u deploy` so `find`/publisher never inherit the gateway
    account's inaccessible home;
  - `/usr/local/lib/ai-researcher-react-artifact.py` from `ops/react-artifact.py` (`0644`);
    `stage` validates size/checksum/manifest/SHA/archive limits, extracts unprivileged into
    staging;
  - `/usr/local/sbin/ai-researcher-publish-demo` from `ops/publish-demo.sh` (`0755`);
    `--staged` and `--rollback` under `/opt/ai-researcher/.deploy/lock`;
  - `github-react-production` single `authorized_keys` entry with `restrict` and
    `command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-react-production-trigger"`;
    matching dedicated sudoers drop-in in `/etc/sudoers.d/ai-researcher-react-production-trigger`;
  - `deploy` account home accessible to the child process; `/opt/ai-researcher-demo` owned
    `deploy:deploy`, `.staging` mode `700`.
- Current installed trigger checksum (from released `master` `b723493`):
  `ce28b79b6ebaf213a1149a90ff66182fcdc0677862d1ad6a5fec94368ca7c543` (verify with
  `sha256sum` against the tracked `ops/react-production-trigger.sh`; never print snippet/key).
- Demo state artifact `release-state-demo` is uploaded by the successful workflow (`write-
  state --component demo --sha <sha>`); seeding via **Seed release state** with component
  `demo`, SHA, empty digest.

## 5. Current state snapshot (2026-12-26, redacted)

- `master` merge commit at report time: `b7234936d2872d9196b098861d33e3e8e6d36a90`
  (`ops-019` merged PR #41; CI run `51948629489` success; selective release run
  `51948739974` failed closed because state artifacts were not yet seeded).
- API currently served revision: `6edd5e616c0c7800e36eac4edce615c257a22b2e`, published
  digest `<API_IMAGE_DIGEST>` (seeded into `release-state-api` on 2026-12-26).
- Demo currently served: `source_sha = 9e2f5425d62005ebfda2f07709e063ac29d6aa5b`
  (`published_at = 2026-12-26T11:08:00Z` in the live manifest at report time).
- GitHub Actions state artifacts created by **Seed release state**:
  `release-state-api` (run `51949242908`, success 2026-12-26T12:42Z) and
  `release-state-demo` (run `51949074031`, success 2026-12-26T12:40Z), both non-expired;
  retention 90 days.
- Rollback-capable React trigger installed on VPS; checksum matches tracked file
  (`ce28b79b...`); `ops-022` live selective acceptance remains pending (Proposed).
- If `.env` backup files exist (for example `.deploy/provider-env-backup` or
  `.deploy/demo-env-backup`), verify mode `600` and remove them after checks.

## 6. Health and verification commands

All commands use placeholders and do not print secrets:

```bash
BASE=<PUBLIC_BASE_URL>
curl -fsS "$BASE/health/ready"
curl -fsS "$BASE/demo/manifest.json"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/demo/login/"       # 200
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/demo/"             # 302 without cookie
curl -sS -w '\nHTTP %{http_code}\n' "$BASE/api/demo/v1/session"     # 401 demo session error
```

On the VPS:

```bash
cd /opt/ai-researcher
docker compose -p ai-researcher -f compose.prod.yml ps
docker inspect --format '{{.Image}} {{.Config.Image}} {{.State.Health.Status}}' ai-researcher-api-1
docker exec ai-researcher-api-1 alembic current
readlink /opt/ai-researcher-demo/current
ls -1 /opt/ai-researcher-demo/versions
```

Never print `.env`, `docker compose config`, `docker inspect` environment/full config,
the gateway snippet, private keys or known_hosts contents.

## 7. Rebuilding the deployment on another server — operator procedure

This section is the operational sequence; the repository files are the source of truth.
Use placeholders for the new host, domain, keys and secrets. The tracked Nginx file and
some scripts contain the current `sslip.io` domain and GHCR repository name; on a different
domain/owner, update those checked-in references and re-validate before deploying.

### 7.1 Provision the host

1. Prepare an Ubuntu host with public HTTPS reachability, SSH key access, and the `deploy`
   user owning `/opt/ai-researcher` (membership in `sudo` and `docker` as documented).
   Keep the host-wide SSH/firewall policy unchanged if it is shared; record it.
2. Add swap and install Docker Engine + Compose plugin; cap Docker logs
   (`/etc/docker/daemon.json`: `json-file`, `max-size: 10m`, `max-file: 3`) and restart
   Docker. Verify as `deploy`: `docker compose version && docker ps`.
3. Install Nginx and Certbot. Create the Let's Encrypt certificate for `<VPS_HOST>` using
   the documented `certonly --standalone` procedure with stop/start hooks (or reuse an
   existing valid certificate), and set DNS/`sslip.io` name to `<VPS_IP>`.
4. On the VPS create a read-only GitHub deploy key and clone the repository into
   `/opt/ai-researcher` owned by `deploy:deploy`; verify clean checkout on `master` at
   `<CURRENT_MASTER_SHA>`.

### 7.2 Secrets, snippet and Nginx

5. Create `/opt/ai-researcher/.env` as `deploy:deploy`, mode `600`, with every placeholder
   from §2.2 set: required `<DATABASE_URL>` (Neon production branch, `?sslmode=require`) and
   `<API_KEY>`, generated `<DEMO_SESSION_SECRET>` (≥32 chars), provider credentials/flags
   if Movie Q&A is required, `APP_ENV=production`, `LOG_LEVEL=INFO` and provider defaults.
   Use Neon `dev` branch and separate password for development; never point local tests at
   production.
6. Create `/etc/nginx/snippets/ai-researcher-demo-key.conf` as `root:root`, mode `600`,
   containing only `proxy_set_header X-API-Key "<API_KEY>";`; generate it from `.env`
   without printing, for example with a root Python command using `os.umask(0o077)` and
   rejecting quote/backslash/newline in the key. Never run `nginx -T` with the real snippet.
7. Install the tracked site file byte-identically:
   `sudo cp ops/nginx/ai-researcher.conf /etc/nginx/sites-available/ai-researcher.conf`,
   symlink into `sites-enabled/`, replace `<VPS_HOST>`/certificate paths if the host differs
   from tracked values, then `sudo nginx -t && sudo systemctl reload nginx`.
   Verify port 80 redirects to HTTPS, port 443 serves TLS, and `/api/demo/` gateway works
   (without session it must return the demo-session `401`, not an API-key `401`).
8. Create `/opt/ai-researcher-demo` (`deploy:deploy`, `755`) and `.staging` (`700`).

### 7.3 Root-owned release helpers and forced commands

9. Install the four root-owned repository helpers from the released `master` checkout:
   - `/usr/local/sbin/ai-researcher-release-trigger` ← `ops/release-trigger.sh` (`0755`);
   - `/usr/local/sbin/ai-researcher-react-production-trigger` ←
     `ops/react-production-trigger.sh` (`0755`);
   - `/usr/local/lib/ai-researcher-react-artifact.py` ← `ops/react-artifact.py` (`0644`);
   - `/usr/local/sbin/ai-researcher-publish-demo` ← `ops/publish-demo.sh` (`0755`).
   Record owner/mode and verify `sha256sum` against the tracked files. Remove obsolete
   helper names such as `/usr/local/lib/ai-researcher-demo-artifact.py`.
10. Create the two restricted SSH accounts and forced-command entries exactly as in the
    repository runbook:
    - API: `github-deploy`, one `authorized_keys` line with `restrict` and
      `command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-release-trigger"`; sudoers
      drop-in `/etc/sudoers.d/ai-researcher-release-trigger` with
      `Defaults:github-deploy env_keep += "SSH_ORIGINAL_COMMAND"` and the single NOPASSWD
      rule; validate with `visudo -cf`.
    - Demo: `github-react-production`, one `authorized_keys` line with `restrict` and
      `command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-react-production-trigger"`;
      matching sudoers drop-in in `/etc/sudoers.d/ai-researcher-react-production-trigger`;
      validate with `visudo -cf`.
    Neither account gets a shell-capable open login or Docker group access; keys are
    dedicated and private halves live only in operator/GitHub secrets.
11. Generate two dedicated key pairs (API and Demo), place the public keys in the
    respective `authorized_keys`, verify each host key fingerprint against an independent
    trusted source, and record `<HOST_KEY_FINGERPRINT>` and the verified `known_hosts` line
    `<DEPLOY_KNOWN_HOSTS>`.

### 7.4 GitHub configuration

12. In repository Settings → Environments create/verify:
    - `production`: deployment branch `master` only; secrets `DEPLOY_SSH_KEY`
      (`<DEPLOY_API_PRIVATE_KEY>`), `DEPLOY_KNOWN_HOSTS`; variables
      `DEPLOY_HOST=<VPS_HOST>`, `DEPLOY_USER=github-deploy`;
    - `react-production`: deployment branch `master` only; secrets `DEPLOY_SSH_KEY`
      (`<DEPLOY_DEMO_PRIVATE_KEY>`), `DEPLOY_KNOWN_HOSTS`; variables
      `DEPLOY_HOST=<VPS_HOST>`, `DEPLOY_USER=github-react-production`,
      `DEPLOY_BASE_URL=<PUBLIC_BASE_URL>`.
    Keep application secrets (`<DATABASE_URL>`, `<API_KEY>`, `<DEMO_SESSION_SECRET>`,
    `<LLM_API_KEY>`, `<TMDB_READ_ACCESS_TOKEN>`) on the VPS only. No repository-level
    `DEPLOY_*` secrets.
13. Ensure the GitHub repository is the origin expected by the workflows/triggers
    (`ghcr.io/abr-ya/ai-researcher-py` by default) and that `ci.yml`, `release.yml`,
    `react-release.yml`, `release-state.yml` match the tracked `master` workflows. GHCR
    image publication must be enabled for the repository; the API image is built and pushed
    by `release.yml`'s `publish` job.

### 7.5 First API deployment and migration

14. Publish or select a verified green `master` API digest in GHCR (CI + `release.yml`).
    For the first manual cutover, as `deploy` from a clean `/opt/ai-researcher`:
    `ops/deploy.sh '<API_IMAGE_DIGEST>'`.
    The script adopts the running/adopted state, pulls the digest, checks OCI revision,
    applies `alembic upgrade head` in a one-off container if needed, switches Compose,
    waits for readiness/health and runs the release smoke.
15. If a schema migration changes and the previous image must be rollback-compatible, prove
    on the Neon `dev` branch first and pass `--rollback-compatible` once; automatic releases
    never pass that flag. Verify `/health/ready`, `/api/v1/research` with `<API_KEY>` and
    `/api/demo/v1/session` gateway behavior.

### 7.6 Demo activation and automatic selective state

16. Provision at least one temporary tester on the VPS:
    `sudo -u deploy /opt/ai-researcher/ops/demo-testers.sh add <username> --days <N>`
    (delivers the 8-char key once; keep it out of logs and Git). Confirm sign-in, active
    session probe, suspend/activate or revoke semantics over HTTPS.
17. Publish the first demo version through **React release** with a green `master` SHA
    containing `ops/react-artifact.py` (or emergency build/publish path); verify
    `/demo/manifest.json`, `/demo/login/`, assets and gateway rejection. Keep the version
    directory outside the checkout; clean `.staging/<sha>/` after publication and retain
    `current` plus the previous version.
18. Seed the selective release state on GitHub Actions → **Seed release state**:
    - component `api`: SHA `<CURRENT_API_SHA>`, digest `<API_IMAGE_DIGEST>`;
    - component `demo`: SHA `<CURRENT_DEMO_SHA>`, empty digest.
    Confirm non-expired artifacts `release-state-api` and `release-state-demo` exist.
    On a new host, run the seed workflow whenever state is absent/expired (90-day artifact
    retention) or after a manual release that should become the baseline.
19. Exercise one controlled `master` push/re-run and verify the selective `release.yml`:
    `select` reports `api`/`demo` targets; API publish/deploy and demo release run in order;
    combined release summary lists both components; docs-only selects neither; frontend-only
    deploys only demo; API failure skips demo; failed demo verification triggers rollback
    to the previous pointer. Compare API image digest, Alembic revision and `/health/ready`
    before/after frontend-only work to prove the API/DB were untouched.
20. Record redacted evidence (UTC times, run IDs, requested/served SHAs, digest, timings,
    rollback result) in the active OpenSpec change; never record keys, cookies, `.env`
    contents, snippet contents or private SSH material.

### 7.7 Ongoing operational notes

- Rotating `API_KEY`: update `.env`, recreate the snippet from `.env`, reload Nginx, and
  recreate the API container through the locked `--force-recreate api` procedure; update
  any provider/GitHub checks as needed. Rotating `DEMO_SESSION_SECRET` invalidates every
  tester session.
- Manual API release: `ops/deploy.sh '<digest>'` on VPS; manual demo release: **React
  release** with a green 40-hex SHA; rollback demo: `ops/publish-demo.sh --rollback <SHA>`;
  API rollback uses guarded `ops/deploy.sh` with the previously recorded digest after
  schema compatibility proof.
- Keep the host Nginx file byte-identical to the tracked file; use `nginx -t` then reload;
  never `nginx -T` with the real snippet.
- Keep `manual-011` local full-suite run, `debt-003` shared-host hardening and `ops-021`
  negative checks as separate tracked items.
