# Design

## Context

The container stack is deployment-ready as shipped: `docker-compose.yml` publishes the API on
`127.0.0.1:8000`, requires `DATABASE_URL` and `API_KEY`, restarts the container on failure,
checks `/health/ready`, and interpolates a `.env` next to it; the entrypoint applies
`alembic upgrade head` before starting the server. What does not exist yet is the server
itself: the VPS (Ubuntu, 1 vCPU / 1 GB RAM / 10 GB disk, IP `31.187.73.201`) is a blank
machine, and nothing in the repository describes how to put the stack on it and expose it
safely. See `proposal.md` for motivation.

## Goals / Non-Goals

**Goals:**

- A runbook that takes the blank VPS to a running public endpoint
  (`http://31.187.73.201`) reproducibly and records how to operate it: deploy, inspect logs,
  restart.
- Host-level access control: dedicated SSH key, non-root deploy user, firewall with only
  the SSH and reverse proxy ports open.
- A tracked Nginx site config, so the proxy configuration lives in the repository rather
  than only on the server.
- An explicit security story for the HTTP-only period (disposable API key, rotation plan).

**Non-Goals (design-level):**

- No TLS termination, domain or DNS — the Nginx config must simply leave room for certbot
  to add the 443 server block later without re-architecting.
- No image registry, no CD pipeline: deployment stays a manual `git pull` +
  `docker compose up -d --build` on the server (MVP 0.1 §14 allows this).
- No changes to the application, the compose file, the Dockerfile or the CI workflow.

## Decisions

### 1. Nginx runs on the host, not as a second container

The VPS gets Nginx via `apt install nginx`; its site config proxies port 80 to
`127.0.0.1:8000`, where the compose stack already listens. Alternative considered: adding an
nginx service to the compose file — rejected because it would modify `docker-compose.yml`
(out of scope) and because a host-level Nginx is where certbot will later drop the
certificate and 443 block for the HTTPS follow-up. The site config is tracked in the
repository (`ops/nginx/ai-researcher.conf`) and copied into
`/etc/nginx/sites-available/` on the server, linked from `sites-enabled/`.

### 2. The server runs a git checkout; the image is built on the server

The repository is cloned to `/opt/ai-researcher` and `docker compose up -d --build` builds the
image there — the same path CI uses, with no registry in the middle. GitHub access from the
VPS uses a **read-only deploy key** added to the repository (works whether the repository is
public or private, and grants no push rights). Alternatives considered: building the image in
CI and pushing to a registry (a new external dependency, and MVP 0.1 §14 marks automation
optional); `docker save` over SSH from the workstation (a ~1 GB artifact transfer per release,
and the server no longer matches the repository).

### 3. A non-root `deploy` user owns the deployment

The runbook creates a `deploy` user with sudo, adds it to the `docker` group (so compose
runs without sudo; the group is root-equivalent and this is accepted for MVP 0.1), and
performs all work under it. SSH access for this user uses a new ed25519 key pair generated
on the workstation (`ssh-keygen -t ed25519 -C ai-researcher-vps`); once key login is
verified, password authentication is disabled via a drop-in file in `/etc/ssh/sshd_config.d/`.

### 4. Secrets live only in the server's `.env`

The operator creates `/opt/ai-researcher/.env` (mode `600`, owner `deploy`) in an interactive
SSH session and types the values there; nothing secret passes through the repository, the
image, the runbook or the chat. Compose interpolates that file directly. The same Neon
database as development is used (user decision for MVP 0.1); the entrypoint's
`alembic upgrade head` keeps both environments on one schema chain, at the acknowledged
cost of dev and prod sharing migrations.

### 5. Firewall: ufw allows 22 and 80 only

`ufw allow 22`, `ufw allow 80`, `ufw enable`. Port 8000 needs no rule: compose binds it to
`127.0.0.1` already, so it is not reachable externally even though Docker's iptables rules
bypass ufw for published ports — the runbook verifies this with `ss -tlnp` from the server
and a connection attempt from the workstation.

### 6. Logging stays local

The container writes JSON-file logs readable via `docker compose logs`; Nginx logs land in
`/var/log/nginx/` as on any Ubuntu host. No log rotation tuning in this change: Docker's
default rotation plus logrotate's stock Nginx integration are enough for MVP 0.1 volumes.

## Risks / Trade-offs

- **Cleartext HTTP exposes the API key on the wire** → the runbook mandates a key dedicated
  to this period, records the rotation step for when `ops-002-https-domain` lands, and the
  spec turns that into a requirement.
- **Building the image on a 1 GB RAM VPS may fail or swap heavily** → the wheel-based
  dependency install is expected to fit, but the runbook carries a documented fallback:
  build on the workstation, `docker save | ssh … docker load`, then
  `docker compose up -d --no-build`.
- **Docker published ports bypass ufw** → the only published port stays loopback-bound by the
  compose file; the runbook verifies it after deployment.
- **Dev and prod share one Neon database** → schema drift between environments is
  impossible by construction, but a bad local migration hits production on the next deploy.
  Accepted for MVP 0.1 by user decision; revisit when traffic or contributors appear.
- **Nginx on the host is one more thing to keep patched** → Ubuntu unattended-upgrades keeps
  it current; a containerized proxy can replace it in the HTTPS change if that proves better.

## Migration Plan

Deployment (once, then per release): prepare SSH key → create `deploy` user → install
Docker Engine + Compose plugin → clone the repository with the read-only deploy key →
create `.env` (operator, interactive) → install the Nginx site → enable ufw →
`docker compose up -d --build` → verify through the proxy.

Rollback: `docker compose down` on the server, remove the Nginx symlink and reload — the
VPS returns to a blank-but-provisioned machine; the Neon database retains whatever the
service wrote while deployed.
