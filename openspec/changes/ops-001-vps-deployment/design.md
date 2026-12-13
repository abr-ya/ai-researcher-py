# Design

## Context

The container stack is deployment-ready as shipped: `docker-compose.yml` publishes the API on
`127.0.0.1:8000`, requires `DATABASE_URL` and `API_KEY`, restarts the container on failure,
checks `/health/ready`, and interpolates a `.env` next to it; the entrypoint applies
`alembic upgrade head` before starting the server. What does not exist yet is the server
itself: the VPS (Ubuntu, 1 vCPU / 1 GB RAM / 10 GB disk, IP `31.187.73.201`) is a blank
machine, and nothing in the repository describes how to put the stack on it and expose it
safely. The HTTPS-without-domain approach — a Let's Encrypt certificate for the public
`sslip.io` name — is argued in `docs/https-without-domain.md`; this design folds it into the
deployment. See `proposal.md` for motivation.

## Goals / Non-Goals

**Goals:**

- A runbook that takes the blank VPS to a running public HTTPS endpoint
  (`https://31.187.73.201.sslip.io`) reproducibly and records how to operate it: deploy,
  inspect logs, restart, renew the certificate.
- Host-level access control: dedicated SSH key, non-root deploy user, firewall with only the
  SSH and proxy ports open.
- A tracked Nginx site config, so the proxy configuration lives in the repository rather
  than only on the server.
- An ordering guarantee that the production API key never serves over plain HTTP: a
  disposable temporary key runs the service until the HTTPS redirect is active, and only
  then does the operator write the production key.

**Non-Goals (design-level):**

- No own domain, no DNS zone management: the sslip.io name stays until a real domain is
  bought; swapping the name later does not change any step (`docs/https-without-domain.md`
  lists the alternatives, including short-lived Let's Encrypt IP certificates and tunnels,
  and why they are not taken).
- No image registry, no CD pipeline: deployment stays a manual `git pull` +
  `docker compose up -d --build` on the server (MVP 0.1 §14 allows this).
- No changes to the application, the compose file, the Dockerfile or the CI workflow.
- No log aggregation service: local logs only.

## Decisions

### 1. Host Nginx terminates TLS; the certificate comes from certbot over the sslip.io name

The VPS gets Nginx via `apt install nginx`; its site config (tracked as
`ops/nginx/ai-researcher.conf`) proxies port 443 to `127.0.0.1:8000` where the compose stack
already listens. `certbot --nginx -d 31.187.73.201.sslip.io --redirect` obtains a normal
Let's Encrypt certificate via HTTP-01 on port 80 and rewrites the port-80 block into a `301`
redirect to HTTPS; certbot keeps the renewal timer. The sslip.io name needs no purchase and
no DNS account — it resolves to the server's IP by construction. Alternatives considered:
adding an nginx service to the compose file (would modify the out-of-scope
`docker-compose.yml`, and the host proxy is where certbot manages the certificate);
Cloudflare Tunnel / ngrok (a third party in the request path plus an account and a daemon);
self-signed certificates (rejected by every client); short-lived Let's Encrypt IP
certificates (a renewal cadence not worth it while the API matures).

### 2. The server runs a git checkout; the image is built on the server

The repository is cloned to `/opt/ai-researcher` and `docker compose up -d --build` builds
the image there — the same path CI uses, with no registry in the middle. GitHub access from
the VPS uses a **read-only deploy key** added to the repository (works whether the repository
is public or private, and grants no push rights). Alternatives considered: building the image
in CI and pushing to a registry (a new external dependency, and MVP 0.1 §14 marks automation
optional); `docker save` over SSH from the workstation (a ~1 GB artifact transfer per
release, and the server no longer matches the repository). The runbook verifies on every
release that the deployed `git rev-parse HEAD` matches the pushed `master`.

### 3. A non-root `deploy` user owns the deployment

The runbook creates a `deploy` user with sudo, adds it to the `docker` group (so compose
runs without sudo; the group is root-equivalent and this is accepted for MVP 0.1), and
performs all work under it. SSH access for this user uses a new ed25519 key pair generated
on the workstation (`ssh-keygen -t ed25519 -C ai-researcher-vps`); once key login is
verified, password authentication is disabled via a drop-in file in `/etc/ssh/sshd_config.d/`.

### 4. Secrets live only in the server's `.env`, and the production key arrives last

The operator creates `/opt/ai-researcher/.env` (mode `600`, owner `deploy`) in an interactive
SSH session and types the values there; nothing secret passes through the repository, the
image, the runbook or the chat. Compose interpolates that file directly. The provisioning
sequence protects the production key: the container first starts with a **disposable
temporary key**, the plain-HTTP smoke check and the certificate issuance happen in that
state, `certbot --redirect` turns on the HTTPS-only redirect, and only then does the operator
replace the key value in `.env` and recreate the container. The same Neon database as
development is used (user decision for MVP 0.1); the entrypoint's `alembic upgrade head`
keeps both environments on one schema chain, at the acknowledged cost of dev and prod
sharing migrations.

### 5. Firewall: ufw allows 22, 80 and 443 only

`ufw allow 22`, `ufw allow 80`, `ufw allow 443`, `ufw enable`; the provider's firewall must
have 443 open as well (operator action in the provider panel). Port 8000 needs no rule:
compose binds it to `127.0.0.1` already, so it is not reachable externally even though
Docker's iptables rules bypass ufw for published ports — the runbook verifies this with
`ss -tlnp` on the server and a connection attempt from the workstation.

### 6. Logging stays local and key-free

The container writes JSON-file logs readable via `docker compose logs`; Nginx logs land in
`/var/log/nginx/` as on any Ubuntu host. No custom `log_format` is introduced — in
particular nothing writes `$http_x_api_key` — so the default access log never records the
API key header. No rotation tuning in this change: Docker's default rotation plus
logrotate's stock Nginx integration are enough for MVP 0.1 volumes.

### 7. The small host gets a swap file and build-cache hygiene

The VPS has 1 GB RAM and 10 GB disk — enough to run the service, tight for building its
image. The runbook provisions a 2 GB swap file at provisioning time (before any build), and
the release procedure ends with `docker builder prune -f` so the build cache does not eat
the 10 GB disk across rebuilds. This is host setup, not a compose change: the stack file
itself stays untouched.

## Risks / Trade-offs

- **The sslip.io name is served by a third party** → if that DNS dies, the name stops
  resolving. The issued certificate stays valid for its 90-day lifetime, the API keeps
  serving clients that cache DNS, and the escape hatch is buying a real domain and repeating
  the same steps with a new `NAME`. Recorded as a limitation in
  `docs/https-without-domain.md`.
- **Let's Encrypt rate-limits duplicate certificates** (five per name per week) → the runbook
  issues once and relies on the renewal timer; it explicitly warns against re-running
  certbot in a loop.
- **Building the image on a 1 GB RAM VPS may swap heavily or fail** → the swap file from
  decision 7 covers the build; if the build still fails, the runbook's fallback is building
  on the workstation, `docker save | ssh … docker load`, then `docker compose up -d
  --no-build`.
- **10 GB disk fills with build cache** → decision 7's `docker builder prune -f` in the
  release procedure, plus checking `docker system df` in the runbook.
- **Docker published ports bypass ufw** → the only published port stays loopback-bound by
  the compose file; the runbook verifies it after deployment.
- **Dev and prod share one Neon database** → schema drift between environments is impossible
  by construction, but a bad local migration hits production on the next deploy. Accepted for
  MVP 0.1 by user decision; revisit when traffic or contributors appear.
- **Nginx on the host is one more thing to keep patched** → Ubuntu unattended-upgrades keeps
  it current; a containerized proxy can replace it later if that proves better.

## Migration Plan

Deployment (once, then per release): prepare SSH key → create `deploy` user → add swap →
install Docker Engine + Compose plugin → clone the repository with the read-only deploy key →
create `.env` with the temporary key (operator, interactive) → install the Nginx site →
enable ufw → `docker compose up -d --build` → plain-HTTP smoke check (`/health`, no key
involved) → open 443 in the provider firewall → `certbot --nginx --redirect` → replace the
temporary key with the production value (operator) → verify through HTTPS.

Rollback (full): `docker compose down` on the server, `certbot --delete` to remove the
certificate and the 443 block, remove the Nginx symlink and reload — the VPS returns to a
blank-but-provisioned machine; the Neon database retains whatever the service wrote while
deployed. Rollback (TLS only): `certbot --delete` leaves the plain-HTTP site that
`ops/nginx/ai-researcher.conf` describes; the container is untouched.
