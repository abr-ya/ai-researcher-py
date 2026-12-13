# Tasks

Tasks marked **operator action** need the user's hands (typing a password, a GitHub UI, a
secret, an email address, a provider panel) — the agent prepares the command and verifies the
result, but the step blocks until the user performs it.

## 1. Repository artifacts

- [ ] 1.1 Add `ops/nginx/ai-researcher.conf` in its **final** form: a port-80 block that
      redirects every request with `301` to the same location on `https`, and a port-443 block
      that terminates TLS with `/etc/letsencrypt/live/31.187.73.201.sslip.io/{fullchain,privkey}.pem`,
      proxies to `127.0.0.1:8000` with the standard proxy headers, and adds no custom
      `log_format` — verify that `nginx -t` accepts it once the certificate exists (task 5.3) and
      that the file on the server is byte-identical to the checkout (`cmp`)
- [x] 1.2 Write the runbook `docs/deployment.md`: server provisioning (deploy user, a 2 GB swap
      file, Docker, clone via read-only deploy key), `.env` handling with the temporary key
      first and the production key last, the certificate steps from
      `docs/https-without-domain.md`, the rule that the site file is copied from the checkout and
      that certbot never edits it, the release procedure ending in `docker builder prune -f` and
      a `git rev-parse HEAD` vs `master` check, log inspection and the rollback order — verify by
      dry-reading: every file path and command it names matches the repository and the design
      decisions
- [x] 1.3 Point `README.md` at the deployment procedure (MVP 0.1 §15) — verify the README names
      the runbook and the public HTTPS endpoint
- [ ] 1.4 Update `AGENTS.md` where this change makes it stale: §1 (the deployed state — MVP 0.1
      complete, no open rows) and §11 (the deployment exists; TLS is terminated by the host
      Nginx with a Let's Encrypt certificate for the sslip.io name, and certbot never rewrites
      the tracked configuration) — verify by dry-reading both sections against the spec delta
      after deployment
- [x] 1.5 Add the certificate inspection (issuer, subject, dates) and the renewal dry-run to
      `docs/manual-testing-backlog.md` — verify the row exists with expected results and
      `Pending` status

## 2. SSH access hardening

- [x] 2.1 *(operator action)* Generate the dedicated ed25519 key on the workstation and install
      the public key on the server during a password session — verify
      `ssh -i <key> <user>@31.187.73.201` logs in without a password
- [x] 2.2 Create the non-root `deploy` user (sudo, `docker` group) with that key — verify
      `ssh deploy@31.187.73.201 id` returns `deploy` and `docker ps` runs without sudo
- [ ] 2.3 Leave the authentication policy of the shared host as it is: add no drop-in, no
      allow-list and no `fail2ban` change — verify that the dedicated key logs in, that
      `sudo sshd -T | grep -E '^(passwordauthentication|permitrootlogin|allowusers)'` reports the
      same values it reported before the deployment, and that the other projects on the host are
      still reachable the way they were

## 3. Host provisioning

- [x] 3.1 Add a 2 GB swap file before any build — verify `swapon --show` lists it and `free -h`
      reports the swap
- [x] 3.2 Install Docker Engine and the Compose plugin from the official apt repository — verify
      `docker compose version` answers under the `deploy` user
- [ ] 3.3 *(operator action)* Add a read-only GitHub deploy key in the repository's GitHub UI,
      then clone the repository to `/opt/ai-researcher` — verify `git pull` on the server
      succeeds, a push attempt is rejected, and `git rev-parse HEAD` matches the workstation's
      `origin/master`
- [ ] 3.4 *(operator action)* Create `/opt/ai-researcher/.env` (owner `deploy`, mode `600`) with
      `DATABASE_URL` and a **disposable temporary** `API_KEY`, typed by the operator in an
      interactive SSH session — verify via `docker compose config --quiet` that Compose resolves
      both variables without printing their values

## 4. Firewall and the first start

- [ ] 4.1 Verify the exposure the deployment itself creates and touch nothing host-wide: `ss
      -tlnp` shows the proxy on 80/443 and the container on `127.0.0.1:8000` only, and no ufw or
      other host firewall is installed or changed by this change — *(operator action)* open 443
      in the provider's firewall too — verify from the workstation that 80 and 443 answer and
      that 8000 is refused
- [ ] 4.2 Run `docker compose up -d --build` on the server — verify `docker compose ps` reports
      the container healthy and, **on the server**, that `curl -s
      http://127.0.0.1:8000/health` answers `200`, `/health/ready` answers with the database
      connected, and `/api/v1/research` without a key answers `401`; nothing is exposed publicly
      yet

## 5. TLS

- [ ] 5.1 Install Nginx, then stop it so port 80 is free for the standalone challenge — verify
      with `ss -tlnp` that nothing listens on 80 and that the packaged default site is disabled
- [ ] 5.2 *(operator action: provide the certificate account e-mail)* Issue the certificate:
      `certbot certonly --standalone -d 31.187.73.201.sslip.io --pre-hook "systemctl stop nginx"
      --post-hook "systemctl start nginx" --agree-tos --no-eff-email -m <email>` — verify
      `certbot certificates` lists the lineage with a future expiry and the live directory exists
- [ ] 5.3 Copy `ops/nginx/ai-researcher.conf` from the checkout into `sites-available`, link it
      from `sites-enabled`, run `nginx -t`, start Nginx — verify `nginx -t` passes, the file on
      the server equals the checkout, and `https://…/health` answers `200` while `http://…/health`
      answers `301`
- [ ] 5.4 Inspect the served certificate — verify the issuer is Let's Encrypt, the subject carries
      the sslip.io name, the dates are in the future, and record the output
- [ ] 5.5 Confirm renewal — verify `systemctl list-timers` shows the certbot timer and
      `certbot renew --dry-run` succeeds with the stop/start hooks, then update the
      manual-testing-backlog row from task 1.5

## 6. Production key and end-to-end verification

- [ ] 6.1 *(operator action)* Replace the temporary key in `.env` with the production value and
      `docker compose up -d` — verify the old temporary key gets `401` and the production key
      gets `200`, both over HTTPS
- [ ] 6.2 Verify the public endpoint through the proxy over HTTPS: `GET /health` → 200,
      `GET /health/ready` → 200 with `"database":"connected"`, `POST /api/v1/research` with the
      key → 201 followed by `DELETE` of the created record → 204, and `GET /api/v1/research`
      without the key → 401 — record the commands and results in the verification section below
- [ ] 6.3 Verify the deployed release matches the pushed `master`: `git rev-parse HEAD` on the
      server equals `origin/master` on the workstation
- [ ] 6.4 Verify restart-on-failure at the host level: `docker kill` the container and confirm
      Compose brings it back and `/health` answers `200` again
- [ ] 6.5 Verify logs: one request appears in `/var/log/nginx/access.log` and
      `docker compose logs` shows the application's output — and neither log contains the API key
      value
- [ ] 6.6 Run `docker builder prune -f` after the successful build and record `docker system df`
      output — verify the build cache is gone and the disk headroom is documented in the
      runbook's release procedure

## 7. Final checks

- [ ] 7.1 Run `uv run ruff check .` and confirm with `git diff --stat origin/master...HEAD` that
      the change touches no application code; if anything under `app/` or `tests/` did change,
      run the full suite against a disposable PostgreSQL from `docker/compose.test.yml` and
      record the result
- [ ] 7.2 Run `openspec validate ops-001-vps-deployment --strict` and
      `openspec validate --specs --strict`, and verify that both report no problem
- [ ] 7.3 Record the result of every check above in this file, together with the checks that
      were deferred to the manual testing backlog, and verify that no deferred check is missing
      from `docs/manual-testing-backlog.md`

## Verification

_(to be filled during implementation with the commands run and their results)_

## Workflow follow-up

- Propose each commit stage (`docs(deploy)`, `ops(deploy)`) and wait for user approval.
- After all tasks pass: re-run `openspec validate "ops-001-vps-deployment" --strict`, archive
  the change, set the backlog row to `Done`, and propose the archive commit.
- Do not push, open a PR or merge unless the user asks.
