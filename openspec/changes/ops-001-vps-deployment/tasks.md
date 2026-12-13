# Tasks

Tasks marked **operator action** need the user's hands (typing a password, a GitHub UI, a
secret, an email address) — the agent prepares the command and verifies the result, but the
step blocks until the user performs it.

## 1. Repository artifacts

- [ ] 1.1 Add the Nginx site config `ops/nginx/ai-researcher.conf` (port 80 →
  `127.0.0.1:8000`, `server_name 31.187.73.201.sslip.io`, the standard proxy headers, no
  custom `log_format` so nothing records the `X-API-Key` header) — verify that `nginx -t`
  accepts it when installed on the server in task 4.1
- [ ] 1.2 Write the runbook `docs/deployment.md`: server provisioning (deploy user, a 2 GB
  swap file, Docker, clone via read-only deploy key), `.env` handling with the
  disposable-key-first ordering from design decision 4, the certificate steps from
  `docs/https-without-domain.md`, the release procedure ending in
  `docker builder prune -f` and a `git rev-parse HEAD` vs `master` check, log inspection,
  and rollback — verify by dry-reading: every file path and command it names matches the
  repository and the design decisions
- [ ] 1.3 Point `README.md` at the deployment procedure (MVP 0.1 §15) — verify the README
  names the runbook and the public HTTPS endpoint
- [ ] 1.4 Update `AGENTS.md` where this change makes it stale: §1 (the deployed state —
  MVP 0.1 complete, no open rows) and §11 (the deployment exists; TLS is terminated by the
  host Nginx with a Let's Encrypt certificate for the sslip.io name) — verify by dry-reading
  both sections against the spec delta after deployment
- [ ] 1.5 Add the certificate check (issuer, subject, dates) and the renewal dry-run to
  `docs/manual-testing-backlog.md` — verify the row exists with expected results and
  `Pending` status

## 2. SSH access hardening

- [ ] 2.1 *(operator action)* Generate the dedicated ed25519 key on the workstation and
  install the public key on the server during a password session — verify
  `ssh -i <key> <user>@31.187.73.201` logs in without a password
- [ ] 2.2 Create the non-root `deploy` user (sudo, `docker` group) with that key — verify
  `ssh deploy@31.187.73.201 id` returns `deploy` and `docker ps` runs without sudo
- [ ] 2.3 Disable SSH password authentication on the server — verify key login still works
  and a password attempt is refused

## 3. Host provisioning

- [ ] 3.1 Add a 2 GB swap file before any build — verify `swapon --show` lists it and
  `free -h` reports the swap
- [ ] 3.2 Install Docker Engine and the Compose plugin from the official apt repository —
  verify `docker compose version` answers under the `deploy` user
- [ ] 3.3 *(operator action)* Add a read-only GitHub deploy key in the repository's GitHub
  UI, then clone the repository to `/opt/ai-researcher` — verify `git pull` on the server
  succeeds, a push attempt is rejected, and `git rev-parse HEAD` matches the workstation's
  `origin/master`
- [ ] 3.4 *(operator action)* Create `/opt/ai-researcher/.env` (owner `deploy`, mode `600`)
  with `DATABASE_URL` and a **disposable temporary** `API_KEY`, typed by the operator in an
  interactive SSH session — verify via `docker compose config --quiet` that Compose resolves
  both variables without printing their values

## 4. Reverse proxy and firewall

- [ ] 4.1 Install Nginx, copy `ops/nginx/ai-researcher.conf` from the checkout into
  `sites-available`, link it, reload — verify `nginx -t` passes, the default site is gone,
  and `GET http://31.187.73.201.sslip.io/health` answers `200` over plain HTTP (the
  temporary-key state, no API calls yet)
- [ ] 4.2 Enable ufw with ports 22, 80 and 443 open — *(operator action)* open 443 in the
  provider's firewall too — verify from the workstation that 80 and 443 answer and a direct
  connection to port 8000 is refused

## 5. TLS

- [ ] 5.1 *(operator action: provide the certificate account e-mail)* Install certbot and
  issue the certificate with the redirect:
  `certbot --nginx -d 31.187.73.201.sslip.io --redirect` — verify
  `https://…/health` answers `200` and `http://…/health` answers `301`
- [ ] 5.2 Inspect the served certificate (issuer, subject, dates) and record the result —
  verify the issuer is Let's Encrypt, the subject carries the name, the dates are in the
  future, and update the manual-testing-backlog row from task 1.5
- [ ] 5.3 Confirm automatic renewal — verify `systemctl list-timers` shows the certbot timer
  and `certbot renew --dry-run` succeeds

## 6. Production key and end-to-end verification

- [ ] 6.1 *(operator action)* Replace the temporary key in `.env` with the production value
  and `docker compose up -d` — verify the old temporary key gets `401` and the production
  key gets `200`, both over HTTPS
- [ ] 6.2 Verify the public endpoint through the proxy over HTTPS: `GET /health` → 200,
  `GET /health/ready` → 200 with `"database":"connected"`, `POST /api/v1/research` with the
  key → 201 followed by `DELETE` of the created record → 204, and `GET /api/v1/research`
  without the key → 401 — record the commands and results in the verification section below
- [ ] 6.3 Verify the deployed release matches the pushed `master`: `git rev-parse HEAD` on
  the server equals `origin/master` on the workstation
- [ ] 6.4 Verify restart-on-failure at the host level: `docker kill` the container and
  confirm Compose brings it back and `/health` answers `200` again
- [ ] 6.5 Verify logs: one request appears in `/var/log/nginx/access.log` and
  `docker compose logs` shows the application's output — and neither log contains the API
  key value
- [ ] 6.6 Run `docker builder prune -f` after the successful build and record
  `docker system df` output — verify the build cache is gone and the disk headroom is
  documented in the runbook's release procedure

## Verification

_(to be filled during implementation with the commands run and their results)_

## Workflow follow-up

- Propose each commit stage (`docs(deploy)`, `ops(deploy)`) and wait for user approval.
- After all tasks pass: re-run `openspec validate "ops-001-vps-deployment" --strict`,
  archive the change, set the backlog row to `Done`, and propose the archive commit.
- Do not push, open a PR or merge unless the user asks.
