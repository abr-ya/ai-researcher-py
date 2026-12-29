# Deployment runbook

How the AI Researcher API runs in production: one Ubuntu VPS, Docker Compose, the database in
Neon, and a host Nginx that terminates TLS. Public address:
`https://31.187.73.201.sslip.io`.

The procedure is written for the provisioned server (1 vCPU / 1 GB RAM / 10 GB disk). Steps
marked **operator** need a human at the keyboard — a password, a GitHub page, a secret, an
e-mail address or a provider panel.

Related: [the certificate chapter](https-without-domain.md), the compose files
[`docker-compose.yml`](../../docker-compose.yml) and
[`compose.prod.yml`](../../compose.prod.yml), the image
[`docker/Dockerfile`](../../docker/Dockerfile), the release script
[`ops/deploy.sh`](../../ops/deploy.sh) and the site config
[`ops/nginx/ai-researcher.conf`](../../ops/nginx/ai-researcher.conf).

## What the deployment consists of

| Piece | Where it lives |
|---|---|
| Application container | `docker compose` in `/opt/ai-researcher`; releases run a verified GHCR image by digest through `compose.prod.yml`, the source-built `docker-compose.yml` stack is the emergency route |
| Database | Neon, reached through `DATABASE_URL`; never containerized |
| Reverse proxy and TLS | host Nginx, site file from `ops/nginx/`, certificate by certbot |
| Secrets | `/opt/ai-researcher/.env`, mode `600`, owner `deploy` |
| Release state | `/opt/ai-researcher/.deploy/` — lock, `release-state.json`, `deploy-log.jsonl`; never committed |
| Access | SSH with a dedicated ed25519 key, password login disabled |

A release checks the Alembic revision. When the database is behind, `ops/deploy.sh` runs
`alembic upgrade head` once in a one-off container from the candidate image **before** the
service switches. The container's
entrypoint does not migrate, so an ordinary start or restart never touches the schema and the
container never serves on a schema it was not released against.

## 1. SSH access and the deploy user (**operator**)

On a new workstation, create the key pair for this server:

```bash
ssh-keygen -t ed25519 -C ai-researcher-vps -f ~/.ssh/ai-researcher-vps
```

During the first password session on the server, create the non-root user that owns the
deployment:

```bash
sudo adduser deploy
sudo usermod -aG sudo deploy
```

Install the public key for `deploy`, then verify a key login:

```bash
ssh-copy-id -i ~/.ssh/ai-researcher-vps.pub deploy@31.187.73.201
ssh -i ~/.ssh/ai-researcher-vps deploy@31.187.73.201 id
```

Operator note (2026-12-17): the current Linux Mint 21.3 workstation already has
`~/.ssh/id_ed25519` from earlier work on this shared host and a matching `known_hosts`
entry. `ssh -o BatchMode=yes -o StrictHostKeyChecking=yes deploy@31.187.73.201 id`
succeeded as `deploy`; this workstation can use that existing key. The dedicated
`ai-researcher-vps` key procedure above was used for the initial Windows 11 setup,
according to the operator; its key path on that machine was not rechecked here.

The key is for routine operation. This host is **shared with other projects** and reached from
several machines, so its authentication policy stays exactly as it is: no password switch, no
allow-list, no `fail2ban` tuning here. Narrowing logins to `deploy` would lock the other
projects out of their own server. The host-wide hardening is tracked separately.

From a second terminal verify the key still works and that the policy is unchanged:

```bash
ssh -i ~/.ssh/ai-researcher-vps deploy@31.187.73.201 id
sudo sshd -T | grep -E '^(passwordauthentication|permitrootlogin|allowusers)'
```

Record the three values; the deployment must not change them.

## 2. Swap and Docker

The host has 1 GB of RAM; a 2 GB swap file keeps the image build from being killed:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
swapon --show && free -h
```

Install Docker Engine and the Compose plugin from the official apt repository:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  | sudo tee /etc/apt/keyrings/docker.asc >/dev/null
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker deploy
```

Docker keeps container logs without a size limit by default, which would fill a 10 GB disk, so
cap them before the first start:

```bash
sudo tee /etc/docker/daemon.json >/dev/null <<'CONF'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
CONF
sudo systemctl restart docker
```

Verify as `deploy`: `docker compose version` and `docker ps` answer without `sudo`.

## 3. Repository and secrets

The server needs read access to the repository and nothing more. Generate a key on the server
and add its public part as a **read-only deploy key** in the repository settings
(**operator**, GitHub UI):

```bash
ssh-keygen -t ed25519 -C ai-researcher-deploy -f ~/.ssh/id_ed25519 -N ''
cat ~/.ssh/id_ed25519.pub          # paste into GitHub → Settings → Deploy keys (read only)
ssh-keyscan github.com >> ~/.ssh/known_hosts
```

Clone and check that the checkout matches the pushed branch:

```bash
sudo mkdir -p /opt/ai-researcher && sudo chown deploy:deploy /opt/ai-researcher
git clone git@github.com:abr-ya/ai-researcher-py.git /opt/ai-researcher
cd /opt/ai-researcher && git rev-parse HEAD && git rev-parse origin/master
```

Create the environment file (**operator** types the values; `API_KEY` is a **temporary** key
for now, see step 7):

```bash
cd /opt/ai-researcher
install -m 600 /dev/null .env
printf 'DATABASE_URL=%s\nAPI_KEY=%s\nLOG_LEVEL=INFO\n' '<neon-url?sslmode=require>' "$(openssl rand -hex 32)" > .env
docker compose config --quiet        # must print nothing; never print the file
```

A missing `DATABASE_URL` or `API_KEY` makes Compose refuse to start instead of running
unconfigured. `.env` is git-ignored and never enters the image.

## 4. What the deployment exposes

The host is shared and has no host-wide firewall; this deployment does not install one, because
a policy written from one project's point of view would either cut the other projects off or give
a false sense of protection. What can be verified is the deployment's own surface:

```bash
ss -tlnp | grep -E ':(80|443|8000)\b'
```

Expect Nginx on 80 and 443 and the container on `127.0.0.1:8000` only — nothing else is added by
this project. Open 443 in the provider's firewall if it is closed (**operator**); 80 must be
reachable for the certificate.

From the workstation:

```powershell
Test-NetConnection 31.187.73.201 -Port 443    # True once the proxy runs
Test-NetConnection 31.187.73.201 -Port 8000   # False — the container is loopback-only
```

A host-wide firewall and the SSH policy are `debt-003-shared-host-ssh-hardening`, not this
change.

## 5. First start, on the loopback interface only

```bash
cd /opt/ai-researcher
docker compose -p ai-researcher -f docker-compose.yml up -d --build
docker compose ps                     # wait for "healthy"
docker compose logs --tail=50
```

The entrypoint no longer runs Alembic: the container comes up as soon as the server process
answers, and the schema is applied once, as a release step, through a one-off container:

```bash
docker compose -p ai-researcher -f docker-compose.yml run --rm --no-deps -T api alembic upgrade head
```

Nothing is public yet, so check the stack from the server itself:

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/health/ready
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/api/v1/research   # 401
```

## 6. TLS

Follow [the certificate chapter](https-without-domain.md): install Nginx and stop it, issue the
certificate with `certbot certonly --standalone` and the stop/start hooks, install
`ops/nginx/ai-researcher.conf`, then verify HTTPS and run the renewal dry run.

The site file is copied from the checkout **unchanged**; certbot never edits it. That is what
keeps a re-copy during a later release harmless.

## 7. Production key

Only after HTTPS answers (**operator**): replace `API_KEY` in `.env` with the production value
and recreate the container.

```bash
cd /opt/ai-researcher
docker compose up -d
curl -s -o /dev/null -w '%{http_code}\n' -H "X-API-Key: <temporary key>" https://31.187.73.201.sslip.io/api/v1/research   # 401
curl -s -o /dev/null -w '%{http_code}\n' -H "X-API-Key: <production key>" https://31.187.73.201.sslip.io/api/v1/research  # 200
```

## 7a. Demo tester access and hosting

The Math Tutor demo is a separate static client served by the same Nginx origin as the API.
The API exposes the demo session routes under `/api/demo/v1/...`; every `/api/demo/*` route
requires the existing service `X-API-Key` in addition to the tester session where applicable.
The browser never receives that key: Nginx injects it from a host-only root-owned snippet.

The Math Tutor demo adapter uses the existing `/api/demo/` gateway. It is gated by
`MATH_TUTOR_ENABLED=false` by default, shares the direct Math session implementation and
requires `MATH_TUTOR_DEMO_ALLOWED_ORIGIN` for its POST requests. Both Compose variants
pass these settings through; an empty Origin setting leaves demo mutations closed with
400 while direct Math requests remain independent. For a later approved hosted Math
pilot, configure the exact `https://31.187.73.201.sslip.io` origin in the mode-600 host
`.env` using the locked configuration-only recreate procedure in §8. Do not add a path
or trailing slash. The browser sends the signed tester cookie and Math session token;
Nginx supplies the upstream API key. The local adapter is checked by focused offline tests and expanded bypass/concurrency QA completed in archived `ops-026-math-tutor-demo-gateway-qa` before the hosted product release.

### Demo session secret

`DEMO_SESSION_SECRET` signs the `demo_session` cookie. While it is empty, the application
starts normally and the rest of the service works, but every `/api/demo/*` route answers
`503`. A set value must be at least 32 characters and is never printed, logged, committed, or
passed as a command argument. Install or rotate it on the VPS (`.env` stays mode `600`):

```bash
cd /opt/ai-researcher
python3 - <<'PY'
from pathlib import Path
import secrets

path = Path(".env")
lines = path.read_text(encoding="utf-8").splitlines()
lines = [line for line in lines if not line.startswith("DEMO_SESSION_SECRET=")]
lines.append(f"DEMO_SESSION_SECRET={secrets.token_hex(32)}")
path.write_text("\n".join(lines) + "\n", encoding="utf-8")
path.chmod(0o600)
PY
```

Apply the new value on the already running digest with the locked credentials-only procedure
described in §8 ("Movie Research provider activation"): it holds `.deploy/lock`, checks the
recorded digest against the running container, backs up `.env` at mode `600`, runs
`docker compose -p ai-researcher -f compose.prod.yml up -d --no-build --force-recreate api`,
checks the container identity and readiness, and restores the previous `.env` on failure. A
plain `ops/deploy.sh` run for the same digest only verifies the service and does not recreate
the container; a restart alone does not reload the Compose environment. Replacing the value
invalidates every existing tester session.

### Host-only gateway key snippet

Create the snippet that carries the service key for the `/api/demo/` gateway. It is owned by
`root:root` with mode `600`, contains only one `proxy_set_header X-API-Key "...";` line, and is
not part of the repository. This command reads `API_KEY` from `/opt/ai-researcher/.env` and
writes the snippet without printing the value:

```bash
sudo install -d -o root -g root -m 755 /etc/nginx/snippets
sudo python3 - <<'PY'
import os
from pathlib import Path

os.umask(0o077)
values = {}
for line in Path("/opt/ai-researcher/.env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        name, _, value = line.partition("=")
        values[name.strip()] = value.strip()
key = values.get("API_KEY", "")
if not key or any(character in key for character in '"\\\r\n'):
    raise SystemExit("API_KEY is missing or contains unsupported characters")
snippet = Path("/etc/nginx/snippets/ai-researcher-demo-key.conf")
snippet.write_text(f'proxy_set_header X-API-Key "{key}";\n', encoding="utf-8")
snippet.chmod(0o600)
PY
sudo chown root:root /etc/nginx/snippets/ai-researcher-demo-key.conf
```

Re-create the snippet whenever `API_KEY` is rotated. Install the tracked Nginx site file and
reload only after the snippet exists:

```bash
cd /opt/ai-researcher
sudo cp ops/nginx/ai-researcher.conf /etc/nginx/sites-available/ai-researcher.conf
sudo nginx -t && sudo systemctl reload nginx
```

Never run `sudo nginx -T` on the host with the real snippet: its output includes the key. The
site file stays byte-identical to the tracked one; the snippet exists only on the host.

| Path | Behavior |
|---|---|
| `/demo/login/` | public SPA login page |
| `/demo/assets/` | public versioned static assets |
| `/demo/` and `/demo/index.html` | `302 /demo/login/` without a `demo_session` cookie; the SPA page with it (a shallow presence gate; every API route revalidates) |
| `/api/demo/` | proxy to `127.0.0.1:8000` with `proxy_read_timeout 30s` and server-injected `X-API-Key` that overrides any client-sent value |
| other `/demo/` paths | `404` |

### Building, publishing and rolling back the demo page

The primary release route is the manual GitHub workflow: pick a green `master`
commit, run **React release** once, and the run builds, delivers, publishes,
verifies and reports — see `docs/ci-cd/react-demo-release.md`. The local
build-and-copy procedure below is the emergency manual route for when GitHub
Actions is unavailable.

Neither the API image nor the Compose files contain the demo client. `demo/dist/` is built
from the committed `demo/package-lock.json` and published to versioned directories outside the
checkout:

```bash
# build host (Node.js and npm), from the same commit as the VPS checkout
cd demo
npm ci
npm test
npm run build
# copy demo/dist/ to the VPS checkout, e.g.:
# rsync -az --delete demo/dist/ deploy@31.187.73.201:/opt/ai-researcher/demo/dist/

# on the VPS, from the clean checkout /opt/ai-researcher
test -z "$(git status --porcelain)" && ops/publish-demo.sh
```

`ops/publish-demo.sh` does not build. It requires a clean checkout and an existing
`demo/dist/index.html`, uses the full `HEAD` SHA as the version under
`/opt/ai-researcher-demo/versions/<sha>/`, writes `manifest.json` with the source SHA and UTC
publish time, copies through a temporary directory, fixes `deploy:deploy` ownership and
`755`/`644` permissions, refuses to overwrite an existing version, and switches
`/opt/ai-researcher-demo/current` with an atomic symlink rename. Publishing never touches the
API container or the database. Old versions are kept until removed manually; remove a version
directory only when it is not the one selected by `current`.

Roll back the page to an already published version without touching the API or database:

```bash
ls /opt/ai-researcher-demo/versions
ops/publish-demo.sh --rollback <full-40-character-git-sha>
```

### Activation order

1. Release the image containing the `demo_testers` migration (`ops/deploy.sh` or the
   automatic release); the release applies `alembic upgrade head` before the switch.
2. Install the host-only key snippet, then copy the tracked Nginx site file and reload.
3. Install `DEMO_SESSION_SECRET` in `.env` and recreate the API container.
4. Build and publish a demo page version (the **React release** workflow, or
   `ops/publish-demo.sh` in the emergency route).
5. Provision testers only after the migration is applied: `ops/demo-testers.sh add <username>`
   (see §10, Demo testers).

### Fixed Math Tutor model smoke (`feature-036` implementation; `ops-023` activation)

`GET` and `POST /api/demo/v1/model-smoke` serve one fixed question for an invited tester.
Both return `404` while `DEMO_MODEL_SMOKE_ENABLED=false` (the default). The browser sends
an empty JSON object; the server supplies the question and derives the owner from the
verified session. A result proves the technical model path, not Math Tutor teaching.

**Preparation before any VPS action:** The additive Alembic revision `20261226_0001`
creates `demo_model_interactions`. Apply it to the Neon **dev** branch, then check
readiness and existing Research, Movie and demo-session behavior with both the candidate
and previously deployed API images against the migrated dev schema. Record both digests,
schema revision, UTC time and redacted results in the change verification log. The older
image must still serve before using `ops/deploy.sh --rollback-compatible` (§8–9). The
automatic release stops on this schema change; it cannot supply the compatibility proof.
Never use the production Neon `main` branch for this check.

**VPS operator sequence, after release approval:**

1. Confirm the dev proof, disk space, provider account and spend ceiling. Keep
   `DEMO_MODEL_SMOKE_ENABLED=false` in `/opt/ai-researcher/.env`. From the clean
   `master` checkout, release the verified API digest with
   `ops/deploy.sh --rollback-compatible "$IMAGE_DIGEST"` as in §8. This applies the
   migration and switches the API while the paid action is inaccessible. Record the
   digest, full SHA, schema revision and UTC release time.
2. Verify `/health/ready`, the existing API and demo-session routes, and the protected
   demo page. For an authenticated active tester, the smoke routes must still be `404`.
   Stop and follow §8 recovery if readiness or existing behavior regresses.
3. On the running digest use the **locked configuration-only procedure** in §8
   ("Movie Research provider activation"): it takes the host release lock, checks the
   image ID, backs up the mode-600 `.env`, recreates only `api` and runs release smoke.
   Set `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN=https://31.187.73.201.sslip.io` (no path or
   trailing slash), `DEMO_MODEL_SMOKE_ENABLED=true` and the approved lifetime limits.
   `DEMO_SESSION_SECRET` must already be set. `LLM_ENABLED=true` requires the existing
   valid `LLM_API_KEY`, HTTPS `LLM_BASE_URL` and configured model. Check provider
   connectivity before paid testing. Both Compose files pass the four
`DEMO_MODEL_SMOKE_*` settings through from `.env`; changing them requires the locked
configuration-only recreate. Never print `.env` or container credentials.
4. Publish the matching verified demo artifact through `react-demo-release.md` after
   the API is healthy. Record the full SHA and UTC time. Verify `/demo/login/`,
   authenticated `/demo/` and the fixed question from GET before any POST.
5. Agree on the maximum admitted attempts and provider spend with two invited testers.
   For a first two-call trial, choose `DEMO_MODEL_SMOKE_PER_TESTER_LIMIT=1` and
   `DEMO_MODEL_SMOKE_GLOBAL_LIMIT=2` in step 3. Each tester gets one attempt;
   another POST returns `429` without a provider call. Failed or interrupted admitted
   attempts still consume a slot. Do not raise limits to retry without a new budget
   decision. Record redacted outcomes, nullable usage, owner isolation, revocation
   and quota behavior; do not record answer text or credentials.

The lifetime limits can only be lowered from hard caps of 3 attempts per tester and 20
globally. Admission is durable and permits one in-flight call globally. A reservation
older than 30 seconds is finalized as failed. Each call is capped at 8 seconds and 128
output tokens, with no retry; accepted answers are at most 1,000 characters. These
bounds do not determine a currency price: the operator sets the spend ceiling at the
provider account. A missing provider or failure returns a safe `503`; missing usage
remains unknown.

Monitor HTTP statuses, tester-scoped GET totals and redacted `event=demo_model_smoke`
logs. For global attempt and usage counts, run this **read-only** query in the Neon
console with production **`main` explicitly selected**, after activation:

```sql
SELECT outcome, count(*) AS attempts,
       count(*) FILTER (WHERE input_tokens IS NULL OR output_tokens IS NULL) AS unknown_usage,
       sum(input_tokens) AS reported_input_tokens,
       sum(output_tokens) AS reported_output_tokens
FROM demo_model_interactions
GROUP BY outcome;
```

Do not query answer text, tester secrets, cookies or provider payloads. A failure or
reserved attempt is evidence, not permission for an unbudgeted retry. Record aggregate
counts, HTTP statuses, digest/SHA and UTC observations in the verification log.

**Recovery:** First set `DEMO_MODEL_SMOKE_ENABLED=false` with the same locked
configuration-only procedure; verify the protected smoke routes return `404` and the
rest of the API remains ready. If needed, restore the previous demo pointer with
`ops/publish-demo.sh --rollback <full-40-character-git-sha>` (§7a). Roll back the
API digest with §11 only after checking dev proof that the older image serves on the
new schema. Never downgrade production data; admitted attempts remain counted. After
any manual API or demo release, refresh the selective release-state baseline per
`react-demo-release.md` §7 before relying on automatic selection (`ops-022` readiness).

## 8. Release procedure

A release deploys a verified, immutable GHCR image — never a mutable tag, never another
repository, never a build on the server. The normal route is the automatic `master` path in
§8d: successful CI leads to publication and deployment of the verified digest. The following
operator procedure is the manual fallback and uses the same guarded script.

For a manual release, update the checkout first, then release:

```bash
cd /opt/ai-researcher
git fetch --prune
git checkout master
git pull --ff-only
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" && echo 'checkout matches master'

IMAGE_DIGEST='ghcr.io/abr-ya/ai-researcher-py@sha256:<64 lowercase hex from the publish job>'
ops/deploy.sh "$IMAGE_DIGEST"
```

`ops/deploy.sh` is the guarded release path; every stage is recorded and every failure
returns a non-zero exit code even when its rollback succeeded:

- **Gate:** the reference must be exactly `ghcr.io/abr-ya/ai-researcher-py@sha256:<64 hex>`
  — a tag or a foreign repository is refused before anything happens.
- **Lock:** a non-blocking `flock` on `.deploy/lock`; a concurrent release is refused and
  left alone.
- **Disk:** at least `DEPLOY_MIN_FREE_MB` (default 800) free for the candidate plus the
  rollback reserve; less than that changes nothing.
- **State:** `.deploy/release-state.json` (mode 600, atomic rename) holds `current`,
  `previous`, `in_progress` and `last_failure`. The running container is reconciled with it
  on every invocation; a mismatch stops for manual inspection instead of guessing.
- **Pull:** measured — seconds and cached/downloaded land in `.deploy/deploy-log.jsonl`
  with the migration, health, smoke and disk numbers of the release.
- **Migration:** compare the database revision with the candidate image's head. If they
  match, skip the migration command. If they differ, run one-off `docker compose -p
  ai-researcher -f compose.prod.yml run --rm --no-deps -T api alembic upgrade head`
  before switching the service. When a current image exists, the release stops **before
  migrating** unless `--rollback-compatible` is passed after documented proof on the Neon
  `dev` branch that the current image serves with the new schema. A migration failure leaves
  the old container serving; the database is never downgraded automatically.
- **Switch and verify:** `IMAGE_DIGEST=<digest> docker compose -p ai-researcher -f
  compose.prod.yml up -d --no-build`, then a bounded readiness wait, a bounded wait for the
  Docker health state, and `ops/smoke-test.sh --release` under an overall timeout — the
  public HTTPS API, the 301 redirect, the certificate and the container, without the
  maintenance checks. Success is recorded only after all of it passes.
- **Rollback:** when readiness or smoke fails, the release restores what was serving —
  `state.current` — and re-verifies it, but still exits non-zero: a successful rollback
  never hides a failed release. Rollback runs only when compatibility is established
  (identical Alembic revisions or `--rollback-compatible` after proof on `dev`, including
  for the first transition from `ai-researcher:0.1.0`); otherwise the failure is recorded as
  `refused-schema-incompatible` and recovery is manual. A bare host with no previous release
  records `no-previous-release` and requires manual recovery.
- **Retention:** after a successful release, only unused images of exactly this project's
  GHCR repository are removed; current, previous, container-used and all unrelated images
  stay. No global or builder pruning ever runs on this shared host.
- **Idempotency:** re-running the script with the current digest verifies readiness
  without restarting the service and reports `already-current`.
- **Interruption:** an interrupted release (state `in_progress`, service already switched)
  resumes at the verification stage from the recorded target; an attempt that never switched
  starts fresh; a state that disagrees with the running container stops for reconciliation.

The release log is one JSON line per release in `.deploy/deploy-log.jsonl`:

```bash
tail -1 /opt/ai-researcher/.deploy/deploy-log.jsonl
```

A failure leaves the service in the state the message names — `restored` (previous release
serves again, the failed release is recorded), `failed` (rollback itself failed; manual
recovery), `refused-schema-incompatible` (schema changed without proven compatibility;
manual recovery, no downgrade), or `no-previous-release` (nothing to restore; manual
recovery). Recovery in every manual case: reconcile `.deploy/release-state.json` with the
running container (`docker ps`, `docker inspect`), bring the stack up explicitly —

```bash
# by digest, through the production compose file:
IMAGE_DIGEST='ghcr.io/abr-ya/ai-researcher-py@sha256:<digest>' \
  docker compose -p ai-researcher -f compose.prod.yml up -d --no-build
# or from source, through the emergency route:
docker compose -p ai-researcher -f docker-compose.yml up -d --no-build
```

— then `sudo env BASE=https://31.187.73.201.sslip.io ops/smoke-test.sh`. A direct Compose
switch is an interim recovery action: compare the actual image with `current` and
`in_progress` in `.deploy/release-state.json` before the next `ops/deploy.sh`. If they
disagree, stop and reconcile the state under operator review; the script intentionally
refuses a mismatched state. Do not retry automation until the checkout is clean and the
cause is fixed. `docker compose … -f compose.prod.yml down` also needs `IMAGE_DIGEST` in
the environment (the file interpolates it for every command); a placeholder value is
enough for inspection and teardown.

The environment for a release comes from the checkout's `.env` (loaded by Compose for
`DATABASE_URL` and `API_KEY`); the script itself takes no secrets as arguments and writes
none into its state or log.

If `ops/nginx/ai-researcher.conf` changed, make sure the host-only snippet exists (§7a), then
install the site file again and reload:

```bash
sudo cp ops/nginx/ai-researcher.conf /etc/nginx/sites-available/ai-researcher.conf
sudo nginx -t && sudo systemctl reload nginx
```

### Movie Research provider activation

The Movie Q&A application budget is **45 seconds** (at most 10 seconds per model call and
5 seconds per TMDB call). The exact `/api/v1/movie-research/query` Nginx location has a
**90-second** read timeout; clients should allow **at least 100 seconds**. Other routes keep
the **30-second** proxy read timeout. Both Compose modes allow **60 seconds** for an in-flight
request during container shutdown. All limits are finite. The separate Platform MVP 0.2
`POST /run` proposal has a 60-second application budget; it does not change this Movie Q&A
route or its 45-second budget.

Only the VPS operator installs `TMDB_READ_ACCESS_TOKEN` and `LLM_API_KEY`. Keep them in
`/opt/ai-researcher/.env`, owned by `deploy` with mode `600`; never put them in the image,
GitHub secrets, a shell command argument, or a displayed `docker compose config` or
`docker inspect` environment. Apply the tracked Compose and Nginx changes through the normal
verified digest release while both flags remain false. Confirm sufficient disk and memory
(`df -h /opt/ai-researcher`, `free -h`) and outbound HTTPS access from the VPS before paid
calls. If `polza.ai` needs the documented VPS SOCKS route, establish and test that route
before enabling Q&A; do not change the configured provider origin silently.

For a credentials-only change on the **already running digest**, use one operator shell on
the VPS. The release script's `already-current` path only verifies the service and does not
reload `.env`. The following keeps its release lock, checks the recorded image against the
running container, backs up the old environment at mode `600`, then recreates only `api`:

```bash
cd /opt/ai-researcher
set -euo pipefail
umask 077
exec 9>.deploy/lock
flock -n 9 || { echo 'release in progress'; exit 1; }
IMAGE_DIGEST=$(python3 - <<'PY'
import json, re
state = json.load(open('.deploy/release-state.json'))
assert not state.get('in_progress'), 'finish or reconcile the release first'
current = state['current']
assert current['kind'] == 'digest', 'use the normal release procedure for a source image'
assert re.fullmatch(r'ghcr\.io/abr-ya/ai-researcher-py@sha256:[0-9a-f]{64}', current['ref'])
print(current['ref'])
PY
)
RECORDED_ID=$(python3 -c "import json; print(json.load(open('.deploy/release-state.json'))['current']['image_id'])")
RUNNING_ID=$(docker inspect -f '{{.Image}}' ai-researcher-api-1)
test "$RUNNING_ID" = "$RECORDED_ID" || { echo 'release state differs from container'; exit 1; }
test "$(stat -c %a .env)" = 600 || { echo 'fix .env permissions first'; exit 1; }
install -m 600 .env .deploy/provider-env-backup
${EDITOR:-vi} .env                         # enter provider keys and set intended *_ENABLED flags
chmod 600 .env
export IMAGE_DIGEST
docker compose -p ai-researcher -f compose.prod.yml config --quiet
docker compose -p ai-researcher -f compose.prod.yml up -d --no-build --force-recreate api
test "$(docker inspect -f '{{.Image}}' ai-researcher-api-1)" = "$RECORDED_ID"
curl -fsS --max-time 10 http://127.0.0.1:8000/health/ready >/dev/null
BASE=https://31.187.73.201.sslip.io ENV_FILE=/opt/ai-researcher/.env ops/smoke-test.sh --release
exec 9>&-
```

The smoke checks health and the Research API without printing credentials. Verify the
configured provider flags by their expected endpoint behavior through HTTPS, not by
printing container environment: one bounded authenticated TMDB title search and, only with
an approved paid-call budget, one Movie Q&A request using a client timeout of at least
100 seconds. Record the date, digest, HTTP statuses and redacted result in the change's
verification record. Keep `.deploy/provider-env-backup` until these checks pass.

To disable either provider urgently, repeat the locked procedure above with its
`TMDB_ENABLED=false` or `LLM_ENABLED=false` flag and recreate the same digest. If activation
or verification fails, **while holding or reacquiring the same lock**, restore the old file
and recreate the same image, then rerun the release smoke:

```bash
cd /opt/ai-researcher
set -euo pipefail
umask 077
exec 9>.deploy/lock
flock -n 9 || { echo 'release in progress'; exit 1; }
IMAGE_DIGEST=$(python3 - <<'PY'
import json, re
state = json.load(open('.deploy/release-state.json'))
assert not state.get('in_progress'), 'finish or reconcile the release first'
current = state['current']
assert current['kind'] == 'digest', 'use the normal release procedure for a source image'
assert re.fullmatch(r'ghcr\.io/abr-ya/ai-researcher-py@sha256:[0-9a-f]{64}', current['ref'])
print(current['ref'])
PY
)
export IMAGE_DIGEST
RECORDED_ID=$(python3 -c "import json; print(json.load(open('.deploy/release-state.json'))['current']['image_id'])")
test "$(docker inspect -f '{{.Image}}' ai-researcher-api-1)" = "$RECORDED_ID"
install -m 600 .deploy/provider-env-backup .env
docker compose -p ai-researcher -f compose.prod.yml config --quiet
docker compose -p ai-researcher -f compose.prod.yml up -d --no-build --force-recreate api
BASE=https://31.187.73.201.sslip.io ENV_FILE=/opt/ai-researcher/.env ops/smoke-test.sh --release
exec 9>&-
```

This changes no image digest or release record and runs no migration. If the running image
does not match the recorded digest after recovery, stop and use the state reconciliation in
§8 instead of invoking another release. Remove the backup only after the new configuration
has been verified and a restorable copy is no longer needed.

### 8a. First transition and the emergency route

The stack on the server may still be the source-built `docker-compose.yml` one
(`ai-researcher:0.1.0`). The first digest release over it is the normal §8 procedure: the
script adopts the running container as `current` (kind `image`), checks the database revision
and migrates only if needed. If the revision changes, prove on Neon `dev` that the old image
serves with the new schema before using `--rollback-compatible`. On a failed release the
source-built stack is restored only when compatibility was established; its startup migration
does not prove this. Build that image only from the `master` checkout, never from a feature
branch, and only when the digest path is unusable:

```bash
cd /opt/ai-researcher
git checkout master && git pull --ff-only
docker compose -p ai-researcher -f docker-compose.yml up -d --build   # emergency route only
```

### 8b. First live digest release (2026-12-17)

The first operator-driven cutover succeeded from source-built `ai-researcher:0.1.0` to
the image published for `master` SHA `be298cbec02b07304b4ba51a91d533d13e066aaf`.
[CI run 49906812996](https://github.com/abr-ya/ai-researcher-py/actions/runs/49906812996)
and [publication run 49906955102](https://github.com/abr-ya/ai-researcher-py/actions/runs/49906955102)
both succeeded for that SHA. The immutable top-level OCI index digest is
`sha256:5e8edf49736aaab614cdaac4a382a5a72a431a0365e82ad7b79cd18a9b06350c`;
its `linux/amd64` child and OCI source/revision labels were verified before release.

| Observation | First live result |
|---|---|
| GitHub build / registry push / publication job | 12 s / 4 s / 24 s from second-resolution GitHub step/job timestamps; the internal monotonic counters were not publicly accessible |
| VPS image pull | 8.7 s, `downloaded` (not cached) |
| Schema | Production and candidate at `20261210_0001`; migration skipped (`already-at-head`) |
| Previous image | `ai-researcher:0.1.0`, image ID `sha256:df2bb18560526943903959eac8536b2b5fbe4a6d1c0e7beaed4e816a36366358`, retained |
| Running image | `ghcr.io/abr-ya/ai-researcher-py@sha256:5e8edf49736aaab614cdaac4a382a5a72a431a0365e82ad7b79cd18a9b06350c`, Docker `healthy` |
| Verification | Release smoke 12 passed, 0 failed; direct external `/health/ready` returned `{"status":"ready","database":"connected"}` |
| Release record | `success` at `2026-12-17T05:50:27Z`; disk free 3590 → 3592 MiB |

The release console reported readiness in 4.9 s, Docker health in 1.3 s and the
release smoke in 4.8 s. The first log record's `health_seconds=8.1s` and
`smoke_seconds=6.8s` were measured at final logging, so they include subsequent
verification/finalization time; use the console stage times when comparing those
individual checks. CI was created at `2026-12-16T21:15:59Z`, 8 h 34 min 28 s
before the release success record. That interval includes operator wait and is **not**
an automatic deployment latency baseline.

To reproduce the identity and availability checks after a release, use the
verified top-level digest (never the `linux/amd64` child digest):

```bash
cd /opt/ai-researcher
IMAGE_DIGEST='ghcr.io/abr-ya/ai-researcher-py@sha256:5e8edf49736aaab614cdaac4a382a5a72a431a0365e82ad7b79cd18a9b06350c'
docker inspect --format '{{.Image}} {{.Config.Image}} {{.State.Health.Status}}' ai-researcher-api-1
docker image inspect --format '{{.Id}} {{json .RepoDigests}}' "$IMAGE_DIGEST"
cat .deploy/release-state.json
tail -1 .deploy/deploy-log.jsonl
curl -fsS https://31.187.73.201.sslip.io/health/ready
```

The container image ID, local image ID and `release-state.json` current image ID
matched the top-level digest; `previous` retained the source-built image and
`in_progress` was null. The release report remains on the VPS at
`ops/smoke-report-20261217-055020.txt`; smoke reports match a Git-ignore pattern so they
never dirty the checkout the automatic trigger requires to be clean.

### 8c. Restricted GitHub release trigger (ops-011)

The automatic path is one root-owned wrapper at
`/usr/local/sbin/ai-researcher-release-trigger`, reached over SSH by a dedicated
`github-deploy` account whose key allows a single forced command. It accepts exactly one
request in `SSH_ORIGINAL_COMMAND` — two tokens, a full lowercase 40-hex `master` commit SHA
and the project digest `ghcr.io/abr-ya/ai-researcher-py@sha256:<64 hex>` — and rejects
everything else (extra arguments, shell syntax, another repository, a tag, a malformed SHA)
before changing anything. It runs `ops/deploy.sh` with the digest and the inherited host
release lock after fast-forwarding the checkout to the current remote `master`, which must
equal the requested SHA; `ops/deploy.sh` then checks the pulled image's
`org.opencontainers.image.revision` label equals that SHA before any migration or switch.
The automatic path never passes `--rollback-compatible`: a schema-changing release stops for
the operator proof on the Neon `dev` branch and the manual digest route in §8/§9.

Installation (**operator**; the account and key setup is completed before the GitHub
Environment in `ops-011` task 2.3):

1. Install the tracked wrapper outside the deploy-owned checkout with root ownership:

   ```bash
   cd /opt/ai-researcher
   sudo install -o root -g root -m 0755 ops/release-trigger.sh /usr/local/sbin/ai-researcher-release-trigger
   ls -l /usr/local/sbin/ai-researcher-release-trigger   # root root, -rwxr-xr-x, not writable by deploy
   ```

   `ops/deploy.sh` updates the checkout, not this installed copy: repeat this step whenever
   `ops/release-trigger.sh` changes on `master`.

2. Create the dedicated account — no sudo group, no Docker group, no repository write
   access; the login shell stays a valid shell because sshd executes the forced command
   through it, while `restrict` prevents interactive sessions:

   ```bash
   sudo adduser --disabled-password --gecos '' github-deploy
   id github-deploy    # only its own group; must not list sudo or docker
   ```

3. Install the trigger's public key for `github-deploy` with a single forced-command
   entry (directory `700`, file `600`, owner `github-deploy`):

   ```text
   restrict,command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-release-trigger" ssh-ed25519 AAAA... github-deploy-release-trigger
   ```

   `restrict` disables pty, port/agent/X11 forwarding and user-rc; the private key belongs
   only in the `production` GitHub Environment secret, never in the repository or logs.

4. Install the single sudo rule for that account and validate it:

   ```bash
   sudo tee /etc/sudoers.d/ai-researcher-release-trigger >/dev/null <<'CONF'
   Defaults:github-deploy env_keep += "SSH_ORIGINAL_COMMAND"
   github-deploy ALL=(root) NOPASSWD: /usr/local/sbin/ai-researcher-release-trigger
   CONF
   sudo chmod 0440 /etc/sudoers.d/ai-researcher-release-trigger
   sudo visudo -cf /etc/sudoers.d/ai-researcher-release-trigger
   ```

   The rule invokes only the root-owned wrapper, and `env_keep` preserves
   `SSH_ORIGINAL_COMMAND` from sshd while sudo resets everything else. The wrapper takes no
   process arguments, validates the request text, and drops to `deploy` with a clean
   environment and the two validated values as separate arguments. Do not add
   `github-deploy` to the `docker` or `sudo` groups.

5. Verify the trigger without releasing. Record the host-wide SSH policy before and after
   (`sudo sshd -T`) — it must not change. Check that an arbitrary command and forwarding are
   refused, and that a syntactically valid request carrying a stale or unknown 40-hex SHA
   with the real project digest fails with `stale request` before the checkout, image,
   database or service changes:

   ```bash
   ssh -i ~/.ssh/ai-researcher-release-trigger github-deploy@31.187.73.201 "id; echo not-allowed"
   ssh -N -L 9999:127.0.0.1:8000 -i ~/.ssh/ai-researcher-release-trigger github-deploy@31.187.73.201
   ```

   Confirm afterwards that `git -C /opt/ai-researcher rev-parse HEAD`, the running image digest
   and `.deploy/release-state.json` are unchanged.

**Manual recovery:** the operator's `deploy` login remains the recovery route. Check the
state and log in `/opt/ai-researcher/.deploy/` (`release-state.json`, `deploy-log.jsonl`),
then use the manual digest release in §8 — including `--rollback-compatible` when the Neon
`dev` branch proved the schema — or fix a dirty/diverged checkout to a clean `master` before
retrying the trigger. To revoke the automation, remove the `github-deploy` line from its
`authorized_keys` and delete the `production` Environment secret; the running service and the
manual release path are untouched by that removal.

### 8d. Automatic release path

The automated path is `.github/workflows/release.yml` (named `Publish image`). It runs only
on a completed `CI` `workflow_run` for a push to `master` and repeats the verified-master
gate in both jobs:

- `publish` builds and publishes `ghcr.io/${GITHUB_REPOSITORY,,}:<sha>`, records the
  immutable digest and build/publication metrics as job outputs, and never receives the
  deployment credential.
- `deploy` needs `publish`, runs only when the publication succeeded for that exact
  `master` push, and declares `environment: production`. It has read-only Actions
  permission, a 15-minute timeout, and the repository-wide `production` concurrency group
  with `cancel-in-progress: false`; overlapping runs are serialized and never cancelled.
  It reads the dedicated key and verified `known_hosts` from Environment secrets
  `DEPLOY_SSH_KEY` / `DEPLOY_KNOWN_HOSTS` and the target from Environment variables
  `DEPLOY_HOST` / `DEPLOY_USER`, writes the key and known_hosts with mode `600` into the
  runner temp directory with cleanup on exit, and invokes `ssh` with
  `StrictHostKeyChecking=yes`, `UserKnownHostsFile` pointing only at the verified file,
  `GlobalKnownHostsFile=/dev/null`, `BatchMode=yes`, `IdentitiesOnly=yes`,
  `UpdateHostKeys=no`, and a bounded `timeout`. The single remote argument is
  `"<verified sha> <published digest>"`, validated locally as the lowercase 40-hex head SHA
  and the exact project GHCR digest before connecting.

The wrapper accepts that request, updates the checkout to the current remote `master` under
the host release lock, and hands the lock to `ops/deploy.sh` (no `--rollback-compatible`).
The guarded script pulls the digest, checks the candidate's
`org.opencontainers.image.revision` label, migrates only with compatibility proof, switches,
verifies bounded readiness and external HTTPS smoke, and rolls back only when compatible.
The automatic path keeps every existing failure and conditional-rollback rule.

`ops/deploy.sh` appends a JSON record to `.deploy/deploy-log.jsonl` and emits the same record
on stdout as `HOST_RELEASE_RESULT=<json>` (including digest, result, pull seconds and cache
status, migration/health/smoke timings, rollback and `smoke_finished_utc` on success). The
deploy job captures bounded SSH output, validates the structured host result against the
requested digest, and an `always()` summary step writes the GitHub run summary: SHA, digest,
UTC timestamps, publish/build times, VPS pull timing and cache status, migration and smoke
results, and on success the elapsed seconds from the triggering CI run's `created_at` to the
external HTTPS smoke completion. A failed stage or a successful rollback remains a failed
job and the summary has no successful end-to-end duration.

**Environment configuration (already configured, see also
[`release-trigger-github-environment.md`](release-trigger-github-environment.md)):**

- Environment name: `production`;
- deployment branch restriction: selected branch `master` only;
- Environment secrets: `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS`;
- Environment variables: `DEPLOY_HOST`, `DEPLOY_USER=github-deploy`;
- no repository-level `DEPLOY_*` secrets; CI and `publish` never see the deployment
  credential.

**Observing an automatic release:** in GitHub open **Actions → Publish image**, select the
run for the `master` push, and read the `deploy` job summary (`Report deployment`). On the
VPS, alongside the state and log:

```bash
tail -1 /opt/ai-researcher/.deploy/deploy-log.jsonl
cat /opt/ai-researcher/.deploy/release-state.json
```

**First automatic release and timing baseline (2026-12-18, `ops-012`).** The automatic path is
now the normal release route: the merge of `ops-011` itself — `master` SHA
`c5ed814a3588a0a7d80e8dbdcd8a1c750babc415` (PR #20, a documentation-only change) — was released
end to end with no operator action.
[CI run 50372380498](https://github.com/abr-ya/ai-researcher-py/actions/runs/50372380498)
(push, success) triggered [publication run
50372563826](https://github.com/abr-ya/ai-researcher-py/actions/runs/50372563826), whose
`deploy` job released the immutable digest
`ghcr.io/abr-ya/ai-researcher-py@sha256:a9e816e75891b21517a94d9844b698e9baebdebbc45f55379740a76305dcba27`.

| Stage | First automatic result |
|---|---|
| CI (push, `c5ed814`) | created `2026-12-18T19:32:21Z`, success in 59 s |
| GitHub build | 8 s, 0 cached steps (runner-local), uncompressed image 70,853,256 bytes |
| Registry push | 4 s |
| VPS image pull | 9.7 s, `downloaded` (not cached) |
| Schema | `already-at-head` (0.0 s), no migration needed |
| Readiness and container health | 6.0 s |
| External HTTPS smoke | 4.8 s, finished `2026-12-18T19:34:46Z`, result `success` |
| **CI-created-to-verified-production** | **145 s** |

The whole chain — push to verified production — completed in 2 min 25 s with the operator
uninvolved. The commit carried no application change (documentation only), which explains the
fast 8 s build; compare later releases against this baseline with the commit's nature in mind
(`ops-013` does the first repeatability comparison). The per-release record for automatic
releases is the `deploy` job summary of the run; the state on the VPS is
`.deploy/release-state.json` and the last line of `.deploy/deploy-log.jsonl`.

Confirmed live after the release (`ops-012`, 2026-12-18T19:55Z): the running container's
image is the released digest, the checkout's deployed commit is `origin/master` `c5ed814a`,
and the full maintenance smoke passed 14/0 (`ops/smoke-report-20261218-195501.txt` on the
VPS).

**Second automatic release (`ops-013` repeatability check, 2026-12-18).** The merge of
`ops-012` reached `master` as SHA `946ccb08063aae5339c97fcb7880512c098edc70`.
[CI run 50377778413](https://github.com/abr-ya/ai-researcher-py/actions/runs/50377778413)
(push, success) was followed by [Publish image run
50377956841](https://github.com/abr-ya/ai-researcher-py/actions/runs/50377956841)
(`workflow_run`, publish and deploy jobs both successful) for that exact SHA. The public GHCR
SHA tag resolves to the top-level digest
`ghcr.io/abr-ya/ai-researcher-py@sha256:08402a7f5450805079551b8f65174b3d602fa723bed76d40eb7078c931460b40`.
The VPS deploy log records that same digest and a successful external HTTPS smoke at
`2026-12-18T20:05:47Z`. The container was still running that digest and healthy when checked
on 2026-12-19; its OCI revision label matched the full SHA, and the release state kept the
first automatic digest as `previous` with no release in progress. A fresh maintenance smoke
on 2026-12-19T10:48:57Z passed **14/0** (report
`/opt/ai-researcher/ops/smoke-report-20261219-104857.txt`).

| Stage | First automatic (`ops-012`) | Second automatic | Difference |
|---|---:|---:|---:|
| GitHub build | 8 s | about 14 s | about +6 s |
| Registry push | 4 s | about 4 s | about 0 s |
| VPS image pull | 9.7 s, downloaded | 8.6 s, downloaded | -1.1 s |
| Readiness and container health | 6.0 s | 5.8 s | -0.2 s |
| External HTTPS smoke | 4.8 s | 4.5 s | -0.3 s |
| CI-created-to-verified-production | 145 s | 139 s | -6 s |

The second CI run was created at `20:03:28Z`; its publish job ran `20:04:39–20:05:01Z`
and deploy job `20:05:09–20:05:50Z`. The second build and registry values are approximate
durations from public GitHub job-step timestamps; the first release used the authenticated
run summary. VPS timings come from `.deploy/deploy-log.jsonl`. Both releases carried
documentation-only commits, but their build cache state was not compared; two samples do
not establish a performance trend or an alert threshold.

**Revocation, rotation and recovery:**

- To disable the automatic credential from GitHub, delete `DEPLOY_SSH_KEY` and
  `DEPLOY_KNOWN_HOSTS` from the `production` Environment (and remove/disable the
  Environment if desired). The running service and manual §8 route are unchanged.
- To rotate the deployment authentication key, generate a new dedicated Ed25519 key
  as the operator. Add its public key as a *second, temporary* line in
  `/home/github-deploy/.ssh/authorized_keys`, with the exact same
  `restrict,command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-release-trigger"`
  prefix shown in §8c. Keep the directory owned by `github-deploy` at mode `700` and the
  file at mode `600`. From the operator workstation, use the new private key to send a
  valid request with a known stale 40-hex `master` SHA and a real project digest;
  for example, set `STALE_SHA` to a previous full `master` SHA and `DIGEST` to the
  latest verified `ghcr.io/abr-ya/ai-researcher-py@sha256:<64-hex>` reference, then run:

  ```bash
  ssh -o IdentitiesOnly=yes -i ~/.ssh/ai-researcher-release-trigger-new \
    github-deploy@31.187.73.201 "$STALE_SHA $DIGEST"
  ```

  Expect `stale request`, then confirm the checkout, running digest and release state did
  not change (the §8c non-release check). Update the `production` Environment's
  `DEPLOY_SSH_KEY` only after that check, then remove the old public-key line. A new
  GitHub run proves the Environment secret end to end; until then the operator's manual
  digest route remains the fallback. If the SSH *host* key changes, re-verify its
  fingerprint over a trusted operator connection before updating `DEPLOY_KNOWN_HOSTS`.
- If an automatic release fails, use the job summary and `deploy-log.jsonl` to identify the
  stage and rollback state, then recover manually with the digest route in §8. A checkout
  that is dirty or diverged must be fixed to a clean `master` before the trigger can retry.
  If the automatic path stops at the migration compatibility gate, prove the old image
  serves with the new schema on the Neon `dev` branch and rerun the manual release with
  `--rollback-compatible`; automation never manufactures that proof. A failed rollback is
  recovered manually from the recorded state and log.

## 9. Database environments

One Neon project, two branches:

| Branch | Role | Who connects |
|---|---|---|
| `main` | **production** | the container on the VPS, `DATABASE_URL` in `/opt/ai-researcher/.env` |
| `dev` | development | the local checkout, `DATABASE_URL` in the workstation `.env` |

A Neon branch is a copy-on-write clone with its own compute endpoint, its own
connection string and its own roles. The two branches' role passwords differ:
`dev` was created with the parent's password, which was then reset **on the dev
branch only** (`Branches → dev → Roles → Reset password`). Each credential opens
exactly one endpoint — an attempt with the other branch's password fails with
`password authentication failed`, verified in both directions on 2026-12-15.

To create or recreate the development database (**operator**, Neon console):

1. **Branches → Create branch**: name `dev`, parent `main`, with data and schema
   copied. An empty branch works too, but then run `uv run alembic upgrade head`
   before anything else.
2. On the `dev` branch, open **Roles** and reset the application role's
   password. The header must name the `dev` branch — a reset on `main` breaks
   production.
3. Copy the branch's connection string (with `?sslmode=require`) into the local
   `.env` as `DATABASE_URL`, and nowhere else.
4. `uv run alembic upgrade head`, then `uv run fastapi dev` and the AGENTS.md
   smoke.

The branch starts as a copy of production's current rows. Copy-on-write shares
storage with the parent, so the snapshot costs nothing, and new writes never
cross in either direction; if the copied rows ever become undesirable, delete
the branch and repeat the steps.

Caveats:

- **Cold starts.** A branch compute sleeps after a few idle minutes; the first
  request after a pause pays a short wake-up. The first `/health/ready` of a
  session can answer `{"status":"not_ready","database":"unavailable"}` until
  the compute is up — retry once; it is not a regression.
- **Stale schema.** `dev` advances only when someone migrates it. The procedure
  above ends with `alembic upgrade head`, and a change that adds a migration
  names its dev run explicitly.
- **No IPv6 on the VPS.** A connection attempt from the host can resolve the
  endpoint to an IPv6 address and fail with `Network is unreachable` before any
  credential is checked. When testing a Neon endpoint from the VPS, resolve an
  IPv4 address and pass it as `hostaddr` alongside the hostname.

**Migrations reach development first.** A change that adds a migration applies
and verifies it against `dev` (`uv run alembic upgrade head` with the local
`.env`) before it is merged; production receives migrations only during a
release, as a release step of `ops/deploy.sh` (§8) — the same proof on `dev` is
also the precondition of the release's `--rollback-compatible` flag.

**Fallback:** if the data grows sensitive or the project's shared free-tier
budget (100 compute-hours per month) becomes a constraint, move development to
a separate free Neon project and swap the local `DATABASE_URL`. The
application needs no change either way.

## 10. Operating the deployment

| Task | Command |
|---|---|
| Application logs | `docker compose logs -f --tail=100` |
| Container state | `docker compose ps` |
| Proxy logs | `sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log` |
| Restart the service | `docker compose restart` |
| Stop everything | `docker compose down` (or `IMAGE_DIGEST=x docker compose -p ai-researcher -f compose.prod.yml down`) |
| Disk usage | `docker system df` and `du -sh /var/lib/docker` |
| Release history | `tail -5 /opt/ai-researcher/.deploy/deploy-log.jsonl` |
| Release state | `cat /opt/ai-researcher/.deploy/release-state.json` |
| Certificate state | `sudo certbot certificates` |
| Renewal timer | `systemctl list-timers \| grep certbot` |
| Public health | `curl -s https://31.187.73.201.sslip.io/health/ready` |
| Demo login page | `https://31.187.73.201.sslip.io/demo/login/` |
| Publish demo UI version | one-button release: Actions → **React release** (`docs/ci-cd/react-demo-release.md`); emergency route: build `demo/dist` (§7a), then `ops/publish-demo.sh` |
| Roll back demo UI | `ops/publish-demo.sh --rollback <full-git-sha>` (`docs/ci-cd/react-demo-release.md` §4) |
| Release smoke test | `sudo env BASE=https://31.187.73.201.sslip.io ops/smoke-test.sh --full` |

Run `sudo certbot renew --dry-run` once a month. Nothing alerts on an expiring certificate at
this stage, so the timer and the dry run are the guard.

### Demo testers

The demo tester accounts live in the `demo_testers` table, added by the Alembic migration of
the release that includes `feature-035`. They are the platform's first user accounts, not
disposable test identities: `demo_tester` is only the current simple credential and React
demo access implementation. Preserve their stable IDs, account rows and attributed
interaction history across test periods and future migrations so they can be linked to a
durable user model later. Do not delete or wipe production accounts/history as test cleanup;
only local disposable QA databases are discarded. Provision testers only after that release has applied
its migration. All commands run on the VPS from `/opt/ai-researcher` as `deploy`; the wrapper
runs the CLI in a one-off container from the recorded release digest and refuses to run while
a release is in progress or when the recorded release is not a digest. No secret is passed in
an argument.

| Task | Command |
|---|---|
| Add a tester (`secret`, an 8-character key, is printed; deliver it out of band) | `ops/demo-testers.sh add <username>` |
| Add a tester with an explicit access period | `ops/demo-testers.sh add <username> --days 7` |
| Show the stored key again | `ops/demo-testers.sh show <username>` |
| Replace the key and renew the access period (also for an expired tester) | `ops/demo-testers.sh reissue <username> [--days N]` |
| Suspend protected demo routes for a tester | `ops/demo-testers.sh suspend <username>` |
| Clear a suspension | `ops/demo-testers.sh activate <username>` |
| Revoke a tester permanently | `ops/demo-testers.sh revoke <username>` |
| List testers and their status | `ops/demo-testers.sh list` |

Usernames are normalized to lowercase and accept `a-z`, `0-9`, `.`, `_` and `-` in 1–64
characters. Every tester has an access period: `add` applies the 14-day default unless
`--days N` overrides it, and no unlimited period exists — a tester whose period has passed
signs in only enough to receive the refusal `Demo access period has expired`, which the page
shows as a clear notice; `reissue [--days N]` renews the period from the current moment and
replaces the key, so the previous key stops authenticating immediately. `reissue` refuses a
revoked tester and leaves suspension to `activate`. `suspend` still lets the tester sign in
but protected demo routes answer the suspended notice; `revoke` is terminal.

The stored key is plaintext — a deliberate trade-off for a temporary invited demo: a database
or backup leak exposes usable keys until their expiry, compensated by the structural 14-day
default, the sign-in throttle and the attempt log. The key is 8 random characters, appears
only in the output of `add`/`show`/`reissue`, and never in `list` or any log. The same column
also accepts the `pbkdf2_sha256$...` hash form: if keys ever need to be hashed at rest, the
stored values are rewritten in place with no code change and no deploy.

Failed sign-ins are throttled per username: the fifth consecutive failure blocks that
username for 15 minutes, and blocked attempts answer the same `401` as any other refusal. The
counter is in-memory and resets when the API container restarts. Every attempt that reaches
credential verification writes one line to the container log
(`docker compose logs api`):

```
event=demo_sign_in username=<tester> outcome=<ok|failed> ip=<gateway address> ua="<user agent>"
```

A chain of `outcome=failed` for one username means someone is guessing credentials;
`outcome=ok` for one username across different `ip` values means one key is being reused from
several devices. Neither the submitted nor the stored key ever appears in a log line.

## 11. Rollback

Order matters: remove the site before deleting the certificate, so Nginx never reloads a
configuration that points at missing files.

```bash
cd /opt/ai-researcher
docker compose down
sudo rm -f /etc/nginx/sites-enabled/ai-researcher.conf
sudo systemctl stop nginx
sudo certbot delete --cert-name 31.187.73.201.sslip.io
```

To go back to a recorded previous **digest** while staying deployed, use the release
script so Compose and `.deploy/release-state.json` change together:

```bash
cd /opt/ai-researcher
PREVIOUS=$(python3 -c 'import json; print(json.load(open(".deploy/release-state.json"))["previous"]["ref"])')
ops/deploy.sh "$PREVIOUS"
```

If the previous release has `kind: image` (the first transition from the source-built
`ai-researcher:0.1.0`), the digest-only script cannot select it as a new target. Follow the
source-built recovery procedure in §8a after confirming schema compatibility, run the full
smoke check, and reconcile the state file with the actual container before another release.
Do not switch Compose manually and then invoke `ops/deploy.sh` with the old state: its
reconciliation guard correctly stops that sequence.

The rollback of a release never downgrades the database: if the target image's head differs
from the current schema revision, prove on the Neon `dev` branch that the older image serves
with the newer schema first (§9), and do not roll back at all if it does not.

The source-built emergency route stays available when no digest is usable:

```bash
git checkout master && git pull --ff-only
docker compose -p ai-researcher -f docker-compose.yml up -d --build   # emergency route only
```

The Neon database keeps the schema and the data the service wrote; a rollback of the code does
not roll back a migration.

## 12. Known limits

- **Development shares the Neon project with production.** Development runs on the
  `dev` branch with its own password (§9), so a local migration or a local write cannot
  reach production. What stays shared: one console — a branch operation aimed at the
  wrong branch can touch production — and the free tier's 100 compute-hours per month.
  The escape hatch is the separate-project fallback in §9.
- **The name is `sslip.io`, not a domain.** It resolves to the IP by construction; changing the
  VPS address means a new name and a new certificate. Buying a domain later changes only
  `server_name`, the certificate paths and `NAME` in the proxy steps.
- **No certificate alerting.** The renewal timer and the monthly dry run are the only guards.
- **Renewal stops Nginx for a few seconds**, because the challenge uses `--standalone`.
- **The `deploy` user is in the `docker` group**, which is root-equivalent on the host. Accepted
  for MVP 0.1; a rootless Docker setup is the follow-up if that ever matters.
- **Password authentication stays enabled on the shared host**, and so does whatever allow-list
  the other projects use. Port 22 is therefore still a brute-force target; the host-wide
  hardening is `debt-003-shared-host-ssh-hardening`.
- **10 GB of disk.** A digest release never builds on the host, so releases add no build
  cache (the emergency route does build, and its cache stays until removed by hand); Docker
  logs are capped at 30 MB per container; the disk is still the first thing to watch.
