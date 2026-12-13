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
- Access control that this project owns: a dedicated SSH key and a non-root deploy user. The
  deployment adds no port beyond the proxy and leaves the host's own firewall and SSH policy
  alone, because other projects share the machine.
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

### 1. Host Nginx terminates TLS; certbot never edits the tracked configuration

The VPS gets Nginx via `apt install nginx`. Its site configuration is tracked in the
repository **in its final form** — `ops/nginx/ai-researcher.conf` — with a port-80 block that
redirects every request to the same location on HTTPS and a port-443 block that terminates TLS
and proxies to `127.0.0.1:8000`, where the compose stack already listens. The file is copied to
the server as it is; what the repository describes and what the server runs are the same file.

The certificate is issued with `certbot certonly --standalone` while Nginx is not yet serving
port 80, and renewals keep using `--standalone` with a pre-hook that stops Nginx and a
post-hook that starts it again (`--pre-hook`/`--post-hook`, stored in the lineage). Certbot
therefore never rewrites the site file, so a later `git pull` plus a re-copy cannot silently
drop the 443 block — the drift a `certbot --nginx` deployment invites. Alternatives considered:
`certbot --nginx` (rewrites the server copy, so the tracked file and the server file diverge
after issuance, and re-copying it during a release breaks TLS); webroot validation (needs a
served challenge path before the site that serves it exists); a dedicated plain-HTTP site kept
only for provisioning (a second config file to maintain for one step).
*Alternative rejected:* adding an nginx service to the compose file — it would modify the
out-of-scope `docker-compose.yml`, and the host proxy is where renewal hooks belong.
*Alternatives rejected for the certificate itself:* Cloudflare Tunnel / ngrok (a third party in
the request path plus an account and a daemon); self-signed certificates (rejected by every
client); short-lived Let's Encrypt IP certificates (a renewal cadence not worth it while the
API matures).

### 2. The server runs a git checkout; the image is built on the server

The repository is cloned to `/opt/ai-researcher` and `docker compose up -d --build` builds
the image there — the same path CI uses, with no registry in the middle. GitHub access from
the VPS uses a **read-only deploy key** added to the repository (works whether the repository
is public or private, and grants no push rights). Alternatives considered: building the image
in CI and pushing to a registry (a new external dependency, and MVP 0.1 §14 marks automation
optional); `docker save` over SSH from the workstation (a ~1 GB artifact transfer per
release, and the server no longer matches the repository). The runbook verifies on every
release that the deployed `git rev-parse HEAD` matches the pushed `master`.

### 3. A non-root `deploy` user owns the deployment; the SSH policy of the host stays untouched

The runbook creates a `deploy` user with sudo, adds it to the `docker` group (so compose
runs without sudo; the group is root-equivalent and this is accepted for MVP 0.1), and
performs all work under it. SSH access for this user uses a new ed25519 key pair generated
on the workstation (`ssh-keygen -t ed25519 -C ai-researcher-vps`).

The host is **shared with other projects** and is reached from several machines, so this
deployment does not change its authentication policy: no password switch, no allow-list, no
`fail2ban` tuning. A deployment that narrowed logins to `deploy` would lock the other projects
out of their own server. The hardening is real work, but it belongs to a host-wide change with
knowledge of every project on the machine; it is recorded as a separate backlog item with
medium priority.
*Alternative rejected:* disable password authentication in this change. It is the stronger
default for a dedicated server, but this machine is not dedicated, and the requirement now says
the policy stays as it is.
*Alternative rejected:* `AllowUsers deploy` plus `fail2ban`. Same reason: an allow-list scoped
to one project breaks the others, and a host-wide ban policy needs a host-wide decision.

### 4. Secrets live only in the server's `.env`, and the production key arrives last

The operator creates `/opt/ai-researcher/.env` (mode `600`, owner `deploy`) in an interactive
SSH session and types the values there; nothing secret passes through the repository, the
image, the runbook or the chat. Compose interpolates that file directly. The provisioning
sequence protects the production key without ever exposing the service over plain HTTP: the
stack is first started and checked **on the loopback interface** (`curl
http://127.0.0.1:8000/health` on the server) with a **disposable temporary key**, the
certificate is issued while Nginx is not yet serving, the tracked site configuration is
installed and HTTPS is verified, and only then does the operator replace the key value in
`.env` and recreate the container. The same Neon database as development is used (user decision
for MVP 0.1); the entrypoint's `alembic upgrade head` keeps both environments on one schema
chain, at the acknowledged cost of dev and prod sharing migrations.

### 5. No host firewall change; the loopback binding is the boundary

The host runs other projects and has no `ufw` installed, so this deployment neither installs nor
enables a host-wide firewall: a policy written from one project's perspective would either block
another project's ports or give a false sense of protection. What the deployment does guarantee
is narrower and verifiable: Compose publishes the API on `127.0.0.1:8000`, so the only ports this
deployment adds are Nginx's 80 and 443, and a connection to 8000 from outside is refused. The
runbook checks that with `ss -tlnp` on the server and a connection attempt from the workstation.
Host-level filtering, if the machine should have it, belongs to `debt-003` with the SSH policy,
because it is a decision about every project on the server.
*Alternative rejected:* `ufw enable` with 22/80/443 only. It would cut off the other projects the
moment it was enabled, and the machine already exposes whatever they need.

### 6. Logging stays local and key-free

The container writes JSON-file logs readable via `docker compose logs`; Nginx logs land in
`/var/log/nginx/` as on any Ubuntu host. No custom `log_format` is introduced — in
particular nothing writes `$http_x_api_key` — so the default access log never records the
API key header. The `json-file` driver does not rotate by default, which would fill a 10 GB
disk, so the runbook provisions `/etc/docker/daemon.json` with `max-size=10m` and
`max-file=3` before the first start; Nginx keeps logrotate's stock configuration. Together
they bound the logs without a log aggregation service.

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
- **Docker publishes a port through its own iptables chain, not the host firewall** → the only
  published port is the loopback-bound one in the compose file, and the runbook verifies from
  outside that 8000 is refused. No host firewall is expected to hide a mistake here.
- **Dev and prod share one Neon database** → schema drift between environments is impossible
  by construction, but a bad local migration hits production on the next deploy. Accepted for
  MVP 0.1 by user decision; revisit when traffic or contributors appear.
- **Nginx on the host is one more thing to keep patched** → Ubuntu unattended-upgrades keeps
  it current; a containerized proxy can replace it later if that proves better.
- **The host has no host-wide firewall** → the provider's firewall is the only inbound filter,
  and every project on the machine decides its own exposure. Accepted for MVP 0.1 and tracked in
  `debt-003-shared-host-ssh-hardening` together with the SSH policy.
- **The shared host keeps password authentication enabled and permits root login** → port 22 is
  a brute-force target for every account on the machine, this deployment included. The
  host-wide hardening (key-first login, allow-list, `fail2ban`, firewall) is deferred to
  `debt-003-shared-host-ssh-hardening`, because changing it from one project's change would
  break the other projects on the server.
- **Nothing alerts on a certificate about to expire** → the renewal timer and the monthly
  `certbot renew --dry-run` in the runbook are the only guard. A monitoring service is out of
  scope for MVP 0.1; the certificate is visible in `openssl s_client` and in the runbook's
  check list.
- **HSTS is deliberately not enabled** → a one-off `sslip.io` name does not deserve a
  long-lived policy, and the header belongs with the real domain in a later change. The gap is
  recorded rather than forgotten.
- **Standalone renewal stops Nginx for a few seconds** → the pre/post hooks trade a short
  outage every ~60 days for a configuration that certbot never rewrites. Acceptable at this
  stage; a webroot setup is the alternative if the pause ever matters.

## Migration Plan

Deployment (once, then per release): prepare the SSH key (operator) → create the `deploy` user
→ add the swap file → install Docker Engine and the Compose plugin → clone the repository with
the read-only deploy key (operator) → create `.env` with the temporary key (operator) → verify
that the only ports the deployment publishes are 80 and 443 and that 8000 is refused from
outside → `docker compose up -d --build` → verify the stack on `127.0.0.1:8000` on the server
(health, readiness, `401` without the key) → install Nginx and stop it again so port 80 is free →
`certbot certonly --standalone` for the sslip.io name with the stop/start hooks → copy the
tracked site configuration, `nginx -t`, enable the site, reload → verify HTTPS and the redirect →
replace the temporary key with the production value (operator) and recreate the container →
verify the old key is refused → check restart-on-failure, logs and `docker builder prune -f`.

Rollback: `docker compose down` on the server, disable the Nginx site and stop Nginx, then
`certbot delete --cert-name <name>` — in that order, so Nginx never reloads a configuration
that points at removed certificate files. The host stays provisioned; the Neon database keeps
whatever the service wrote while deployed.
