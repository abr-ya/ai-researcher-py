# Design

## Context

`ops-001` left the machine and the repository ready: `deploy` with sudo, Docker with a 2 GB swap
file and capped container logs, the tracked site file `ops/nginx/ai-researcher.conf`, the runbook
`docs/deployment.md`, the certificate procedure `docs/https-without-domain.md` and the manual
checks. Nothing of the service runs on the host yet, and `docker-compose.yml` publishes the API on
`127.0.0.1:8000` only. This design covers the execution: get the code there, feed it secrets,
expose it over TLS and prove it works.

## Goals / Non-Goals

**Goals**

- The service answering at `https://31.187.73.201.sslip.io` with a real certificate.
- Secrets that exist only in `/opt/ai-researcher/.env` on the server.
- A deployment that can be repeated from `master` with one documented sequence.
- Evidence for every acceptance item: HTTPS, deployed VPS, README instructions.

**Non-Goals**

- Changing the application, the image or the compose file.
- Host-wide SSH and firewall policy (`debt-003`), a purchased domain, CI/CD.
- Zero-downtime releases: the container is recreated, and a restart of a few seconds is accepted.

## Decisions

### 1. The deployment is a checkout of `master`, built on the host

`/opt/ai-researcher` is a clone; every release is `git pull --ff-only` plus
`docker compose up -d --build`, and the runbook compares `git rev-parse HEAD` with
`origin/master` before the build so the deployed commit is known. A read-only deploy key gives the
server no way to push.
*Alternative rejected:* building in CI and shipping an image through a registry — a new external
dependency for a stage that allows a manual release.

### 2. The production key enters the environment last

The container first starts with a disposable key and is checked on the loopback interface. The
certificate is issued next, the site is installed, HTTPS is verified, and only then does the
operator replace the key in `.env` and recreate the container. The temporary key is refused
immediately afterwards, which is also the check that the swap took effect.
*Alternative rejected:* starting with the production key — it would exist in an environment that
has not been proven to be HTTPS-only yet.

### 3. TLS comes from certbot, and certbot never edits the tracked config

The site file in the repository is final: port 80 redirects to HTTPS, port 443 terminates TLS and
proxies to the container. The certificate is issued with `certbot certonly --standalone` while
Nginx is stopped, and renewals reuse the same command through the stored
`--pre-hook`/`--post-hook` that stop and start Nginx. A `git pull` plus a re-copy of the site file
therefore cannot drop TLS, which is exactly what `certbot --nginx` would invite.
*Alternative rejected:* `certbot --nginx` — it rewrites the server copy, so the repository and the
server diverge after the first issuance.

### 4. The host's own policy stays as `ops-001` left it

No firewall is installed and no SSH setting is changed: the machine runs other projects and is
reached from several machines (`debt-003` owns that decision). This change only adds the Nginx
ports 80 and 443; the application port stays on the loopback interface and is checked from outside
to be unreachable.

### 5. "Deployed" is a set of observable answers

The change is done when, through the proxy: `/health` answers `200`, `/health/ready` reports the
database as connected, a create answers `201` and a delete `204`, a request without the key answers
`401`, `http` answers `301`, the certificate is issued by Let's Encrypt for the name, a killed
container comes back, and neither the proxy log nor the container log contains the key.

## Risks / Trade-offs

- **One Neon database for development and production** → a destructive local migration reaches
  production on the next deploy; there is no staging environment at this stage.
- **The name belongs to `sslip.io`** → it is bound to the IP and depends on a third party's DNS;
  a real domain later changes only the name and the certificate paths.
- **Nothing alerts on certificate expiry** → the renewal timer and the monthly dry run are the
  guard; recorded in `docs/deployment.md` §9.
- **A renewal stops Nginx for a few seconds** → accepted; webroot validation is the alternative if
  the pause ever matters.
- **The host is shared** → another project already listens on `*:8800`; this deployment adds only
  80/443 and must not touch anything else.
- **`docker kill` counts as a manual stop, so the restart policy does not fire** → the restart
  check terminates the server process inside the container instead. Anything that stops the
  container from the host side is an operator action and is not expected to come back on its own.

## Migration Plan

1. Deploy key, clone, verify the checkout equals `master`.
2. `.env` with the temporary key; `docker compose config --quiet`.
3. `docker compose up -d --build`; verify on `127.0.0.1:8000`.
4. Install Nginx, stop it, issue the certificate with the stop/start hooks.
5. Install the tracked site file, `nginx -t`, start; verify HTTPS and the redirect.
6. Replace the temporary key with the production one; verify the old key is refused.
7. Verify restart, logs, pruning and the deployed commit.

Rollback: `docker compose down`, disable the site, stop Nginx, `certbot delete --cert-name …` — in
that order, so Nginx never reloads a configuration pointing at removed certificates. The Neon
database keeps what the service wrote.
