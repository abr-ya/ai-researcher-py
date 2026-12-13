# Tasks

## 1. Repository artifacts

- [ ] 1.1 Add the Nginx site config `ops/nginx/ai-researcher.conf` (port 80 →
  `127.0.0.1:8000`, room for a future 443/certbot block) — verify that `nginx -t` accepts it
  when installed on the server in task 4.1
- [ ] 1.2 Write the runbook `docs/deployment.md`: server provisioning (deploy user, Docker,
  clone via read-only deploy key), `.env` handling with a disposable HTTP-period API key and
  its rotation steps for the TLS follow-up, Nginx installation, ufw, release procedure
  (`git pull` + `docker compose up -d --build`), the low-RAM fallback build path, log
  inspection and rollback — verify by dry-reading: every file path and command it names
  matches the repository and the design decisions
- [ ] 1.3 Point `README.md` at the deployment procedure (MVP 0.1 §15) — verify the README
  names the runbook and the public endpoint form
## 2. SSH access hardening

- [ ] 2.1 Generate a dedicated ed25519 key on the workstation and install the public key on
  the server — verify `ssh -i <key> <user>@31.187.73.201` logs in without a password
- [ ] 2.2 Create the non-root `deploy` user (sudo, `docker` group) with that key — verify
  `ssh deploy@31.187.73.201 id` returns `deploy` and `docker ps` runs without sudo
- [ ] 2.3 Disable SSH password authentication on the server — verify key login still works
  and a password attempt is refused

## 3. Host provisioning

- [ ] 3.1 Install Docker Engine and the Compose plugin from the official apt repository —
  verify `docker compose version` answers under the `deploy` user
- [ ] 3.2 Add a read-only GitHub deploy key (user action in the GitHub UI) and clone the
  repository to `/opt/ai-researcher` — verify `git pull` on the server succeeds and a push
  attempt is rejected
- [ ] 3.3 Create `/opt/ai-researcher/.env` (owner `deploy`, mode `600`) with `DATABASE_URL`
  and `API_KEY`, typed by the operator in an interactive SSH session — verify via
  `docker compose config --quiet` that Compose resolves both variables without printing
  their values

## 4. Reverse proxy and firewall

- [ ] 4.1 Install Nginx, copy `ops/nginx/ai-researcher.conf` from the checkout into
  `sites-available`, link it, reload — verify `nginx -t` passes and the default site is gone
- [ ] 4.2 Enable ufw with only ports 22 and 80 open — verify from the workstation that port
  80 answers and a direct connection to port 8000 is refused

## 5. Deployment and end-to-end verification

- [ ] 5.1 Run `docker compose up -d --build` on the server — verify `docker compose ps`
  reports the container healthy (readiness check passing)
- [ ] 5.2 Verify the public endpoint through the proxy: `GET /health` → 200,
  `GET /health/ready` → 200 with `"database":"connected"`, `POST /api/v1/research` with the
  key → 201, `GET /api/v1/research` without the key → 401 — record the commands and results
  in the verification section below
- [ ] 5.3 Verify restart-on-failure at the host level: `docker kill` the container and
  confirm Compose brings it back and `/health` answers 200 again
- [ ] 5.4 Verify logs: one public request appears in `/var/log/nginx/access.log` and
  `docker compose logs` shows the application's output

## Verification

_(to be filled during implementation with the commands run and their results)_

## Workflow follow-up

- Propose each commit stage (`docs(deploy)`, `ops(deploy)`) and wait for user approval.
- After all tasks pass: re-run `openspec validate "ops-001-vps-deployment" --strict`,
  archive the change, set the backlog row to `Done`, and propose the archive commit.
- Do not push, open a PR or merge unless the user asks.
