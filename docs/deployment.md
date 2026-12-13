# Deployment runbook

How the AI Researcher API runs in production: one Ubuntu VPS, Docker Compose, the database in
Neon, and a host Nginx that terminates TLS. Public address:
`https://31.187.73.201.sslip.io`.

The procedure is written for the provisioned server (1 vCPU / 1 GB RAM / 10 GB disk). Steps
marked **operator** need a human at the keyboard — a password, a GitHub page, a secret, an
e-mail address or a provider panel.

Related: [the certificate chapter](https-without-domain.md), the compose file
[`docker-compose.yml`](../docker-compose.yml), the image
[`docker/Dockerfile`](../docker/Dockerfile) and the site config
[`ops/nginx/ai-researcher.conf`](../ops/nginx/ai-researcher.conf).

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

Keep that session open and disable password authentication in a drop-in file:

```bash
sudo tee /etc/ssh/sshd_config.d/99-ai-researcher.conf >/dev/null <<'CONF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
CONF
sudo sshd -t && sudo systemctl reload ssh
```

Verify from a second terminal that the key still works and that a password login is refused.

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

## 4. Firewall

```bash
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status verbose
```

Open 80 and 443 in the provider's firewall as well (**operator**). Port 8000 needs no rule:
Compose publishes it on `127.0.0.1` only. Verify from the workstation that 80 and 443 answer
and that 8000 is refused.

## 5. First start, on the loopback interface only

```bash
cd /opt/ai-researcher
docker compose up -d --build
docker compose ps                     # wait for "healthy"
docker compose logs --tail=50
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
docker system df
```

If `ops/nginx/ai-researcher.conf` changed, install it again and reload:

```bash
sudo cp ops/nginx/ai-researcher.conf /etc/nginx/sites-available/ai-researcher.conf
sudo nginx -t && sudo systemctl reload nginx
```

## 9. Operating the deployment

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

Run `sudo certbot renew --dry-run` once a month. Nothing alerts on an expiring certificate at
this stage, so the timer and the dry run are the guard.

## 10. Rollback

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

## 11. Known limits

- **One Neon database for development and production** (decision for MVP 0.1). A destructive
  local migration reaches production on the next deploy; there is no staging environment.
- **The name is `sslip.io`, not a domain.** It resolves to the IP by construction; changing the
  VPS address means a new name and a new certificate. Buying a domain later changes only
  `server_name`, the certificate paths and `NAME` in the proxy steps.
- **No certificate alerting.** The renewal timer and the monthly dry run are the only guards.
- **Renewal stops Nginx for a few seconds**, because the challenge uses `--standalone`.
- **The `deploy` user is in the `docker` group**, which is root-equivalent on the host. Accepted
  for MVP 0.1; a rootless Docker setup is the follow-up if that ever matters.
- **10 GB of disk.** Build cache is pruned on every release, and Docker logs are capped at
  30 MB per container; the disk is still the first thing to watch.
