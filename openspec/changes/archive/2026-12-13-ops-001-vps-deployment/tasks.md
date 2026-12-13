# Tasks

This change delivered the deployment artifacts and the prepared host. The deployment itself, the
certificate and the end-to-end verification are `ops-002-vps-deployment-run`.

Tasks marked **operator action** needed the user's hands: a key generated on the workstation, a
secret typed on the server.

## 1. Repository artifacts

- [x] 1.1 Add `ops/nginx/ai-researcher.conf` in its final shape — port 80 redirects to HTTPS, port
      443 terminates TLS and proxies to `127.0.0.1:8000`, no custom `log_format` — with the syntax
      check deferred to `manual-006-tracked-nginx-config` and performed in `ops-002` once the
      certificate exists
- [x] 1.2 Write `docs/deployment.md`: provisioning, secrets, the release procedure, operating
      commands, rollback and known limits
- [x] 1.3 Add the deployment section to `README.md` with the public address and links to the
      runbook and the site file
- [x] 1.4 Add `manual-005-vps-certificate-and-renewal` and `manual-006-tracked-nginx-config` to
      `docs/manual-testing-backlog.md`

## 2. Access

- [x] 2.1 *(operator action)* Create the ed25519 key on the workstation and install its public
      part for `deploy` — verified by a key login that reports `uid=1000(deploy)` and the `sudo`
      group
- [x] 2.2 Create the non-root `deploy` user with sudo and the `docker` group — verified by
      `docker ps` answering without `sudo`
- [x] 2.3 Leave the shared host's authentication policy untouched — verified by recording
      `sshd -T` before the change and making no drop-in, allow-list or `fail2ban` change

## 3. Host preparation

- [x] 3.1 Add a 2 GB swap file — verified by `swapon --show` and `free -h`
- [x] 3.2 Install Docker Engine and the Compose plugin and cap container logs — verified by
      `docker compose version`, `docker ps` without sudo, the reported `json-file` driver and the
      `daemon.json` contents

## Verification

Run on 2026-12-13 against the VPS `31.187.73.201`. The record contains no secret: the connection
string, the API key and the fallback password never appear below.

| Check | Result |
|---|---|
| `ssh -i … deploy@31.187.73.201 "id; lsb_release -a; nproc; free -h"` | `uid=1000(deploy)` with groups `deploy,sudo`; Ubuntu 24.04.5 LTS; 1 CPU; 961 MiB RAM |
| `df -h /` | 9.4 GB total, 6.5 GB free before Docker, 4.1 GB after |
| `swapon --show` | `/swapfile file 2G`, priority `-2` |
| `docker compose version` | `v5.8.1` |
| `docker ps` as `deploy` without `sudo` | empty table, exit 0 |
| `docker system info --format '{{.LoggingDriver}}'` | `json-file` |
| `/etc/docker/daemon.json` | `max-size: 10m`, `max-file: 3` |
| `sshd -T` baseline | `permitrootlogin yes`, `passwordauthentication yes`, no `allowusers` — unchanged by this change |
| `ss -tlnp` baseline | `22` (SSH), `53` on loopback (systemd-resolved), `*:8800` (another project); 80 and 443 free |
| Ports from the workstation before deployment | `22` open; `80`, `443`, `8000` closed |

Deferred checks: `manual-005` (certificate and renewal) and `manual-006` (the tracked site file
accepted by `nginx -t`) both need the deployed host with a certificate, so they are performed by
`ops-002`.

## Workflow follow-up

- Archive with `--skip-specs`: the change carries no spec delta, because the deployed behaviour is
  published by `ops-002-vps-deployment-run`.
- Set the backlog row to `Done` and keep `ops-002` as the `In Progress` row.
