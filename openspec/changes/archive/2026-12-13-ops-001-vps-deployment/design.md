# Design

## Context

The VPS is a shared Ubuntu 24.04 machine (1 vCPU, 961 MiB RAM, 9.4 GB disk) that already runs
another project on `*:8800`. It was provisioned only for SSH access, without Docker, swap or a
deployment user. The container stack itself is ready: `docker-compose.yml` publishes the API on
`127.0.0.1:8000`, requires `DATABASE_URL` and `API_KEY`, restarts on failure and checks readiness.
This change prepares the host and the repository so that the deployment (`ops-002`) is a sequence
of documented commands rather than invention.

## Goals / Non-Goals

**Goals**

- The repository describes how the service is deployed: the site file, the runbook and the
  certificate procedure.
- The host can build and run the stack: a `deploy` user, a swap file, Docker with capped logs.
- The state of the shared host is recorded before anything is added to it.

**Non-Goals**

- Running the service, issuing the certificate or verifying the public endpoint — `ops-002`.
- Changing the host's SSH policy or installing a host firewall — a decision about every project on
  the machine, tracked as `debt-003`.
- Application code, the image or the compose file.

## Decisions

**The tracked site file is final, and certbot never edits it.**

`ops/nginx/ai-researcher.conf` contains both blocks from the start: the port-80 redirect and the
port-443 TLS server that proxies to `127.0.0.1:8000`, with the certificate paths under
`/etc/letsencrypt/live/31.187.73.201.sslip.io/`. Certbot issues with `--standalone` and the
stop/start hooks, so the copy in the repository and the copy on the server stay identical.
*Alternative rejected:* `certbot --nginx` — it rewrites the server copy, so the next `git pull` and
re-copy silently drops TLS.

**No host-wide policy change.**

The machine is shared. This change records the baseline (`sshd -T`, `ss -tlnp`, provider firewall)
and changes none of it; it opens no port, since nothing listens yet. Narrowing SSH logins or
enabling a firewall from one project's change would cut the other projects off.
*Alternative rejected:* installing `ufw` with 22/80/443 — it would block the other project on
`*:8800` the moment it was enabled.

**Swap and log caps are part of host preparation, not of the image.**

A 2 GB swap file keeps the image build from being killed on 1 GB of RAM, and
`/etc/docker/daemon.json` caps the `json-file` driver at 10 MB × 3 files, because that driver does
not rotate by default and the disk is 9.4 GB. Both are host settings, so the compose file stays
untouched.
*Alternative rejected:* relying on Docker defaults plus logrotate — logrotate does not cover
container logs.

**The behavior of the deployed service is specified by `ops-002`, not here.**

This change ships documentation, a proxy configuration and host preparation: a client observes
nothing new. Publishing a `production-deployment` delta here would describe an HTTPS endpoint that
does not exist yet, so the delta moves with the deployment.
*Alternative rejected:* one change for both — it would hold the specification hostage to an
environment the agent cannot reach, which is exactly what the split avoids.

## Risks / Trade-offs

- **The site file cannot be syntax-checked without a certificate** → `nginx -t` fails on missing
  `ssl_certificate` files. The check is deferred to `manual-006-tracked-nginx-config`, performed in
  `ops-002` right after issuance.
- **The runbook is written before it is executed** → the first real run may reveal a command that
  needs adjusting; `ops-002` updates it in place when that happens.
- **Host preparation touches a shared machine** → the baseline is recorded precisely so that the
  next change can prove nothing unintended moved.
