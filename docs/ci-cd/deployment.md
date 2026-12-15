# Deployment runbook

How the AI Researcher API runs in production: one Ubuntu VPS, Docker Compose, the database in
Neon, and a host Nginx that terminates TLS. Public address:
`https://31.187.73.201.sslip.io`.

The procedure is written for the provisioned server (1 vCPU / 1 GB RAM / 10 GB disk). Steps
marked **operator** need a human at the keyboard — a password, a GitHub page, a secret, an
e-mail address or a provider panel.

Related: [the certificate chapter](https-without-domain.md), the compose file
[`docker-compose.yml`](../../docker-compose.yml), the image
[`docker/Dockerfile`](../../docker/Dockerfile) and the site config
[`ops/nginx/ai-researcher.conf`](../../ops/nginx/ai-researcher.conf).

## What the deployment consists of

| Piece | Where it lives |
|---|---|
| Application container | `docker compose` in `/opt/ai-researcher`, built from the checkout |
| Database | Neon, reached through `DATABASE_URL`; never containerized |
| Reverse proxy and TLS | host Nginx, site file from `ops/nginx/`, certificate by certbot |
| Secrets | `/opt/ai-researcher/.env`, mode `600`, owner `deploy` |
| Access | SSH with a dedicated ed25519 key, password login disabled |

The container applies `alembic upgrade head` in its entrypoint before the server starts, so a
deployment never serves on a stale schema.

## 1. SSH access and the deploy user (**operator**)

On the workstation, create the key pair for this server:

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
docker compose up -d --build
docker compose ps                     # wait for "healthy"
docker compose logs --tail=50
```

The entrypoint applies `alembic upgrade head` before the server starts, so expect roughly 30–60
seconds until the container reports healthy — longer when Neon has to wake up from a pause. A
`502` from the proxy during that window is expected, not a failure.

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

## 8. Release procedure

Every release is the same sequence; the first one was step 5.

```bash
cd /opt/ai-researcher
git fetch --prune
git checkout master
git pull --ff-only
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" && echo 'checkout matches master'

docker compose up -d --build
docker builder prune -f                        # the disk is 10 GB
docker compose ps
curl -s https://31.187.73.201.sslip.io/health/ready
sudo env BASE=https://31.187.73.201.sslip.io ops/smoke-test.sh
docker system df
```

The smoke test exits non-zero when any check fails, so it is also the gate of a release: a
release that does not pass it is rolled back.

If `ops/nginx/ai-researcher.conf` changed, install it again and reload:

```bash
sudo cp ops/nginx/ai-researcher.conf /etc/nginx/sites-available/ai-researcher.conf
sudo nginx -t && sudo systemctl reload nginx
```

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
release, where the container entrypoint already runs `alembic upgrade head`.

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
| Stop everything | `docker compose down` |
| Disk usage | `docker system df` and `du -sh /var/lib/docker` |
| Certificate state | `sudo certbot certificates` |
| Renewal timer | `systemctl list-timers \| grep certbot` |
| Public health | `curl -s https://31.187.73.201.sslip.io/health/ready` |
| Release smoke test | `sudo env BASE=https://31.187.73.201.sslip.io ops/smoke-test.sh --full` |

Run `sudo certbot renew --dry-run` once a month. Nothing alerts on an expiring certificate at
this stage, so the timer and the dry run are the guard.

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

To go back to a previous release while staying deployed:

```bash
git checkout <previous-commit>
docker compose up -d --build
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
- **10 GB of disk.** Build cache is pruned on every release, and Docker logs are capped at
  30 MB per container; the disk is still the first thing to watch.
