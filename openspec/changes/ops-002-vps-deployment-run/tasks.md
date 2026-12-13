# Tasks

Tasks marked **operator action** need the user's hands (a GitHub page, a secret, an e-mail
address, a provider panel). The agent prepares the command, the user runs it, and the agent
verifies the result.

The runbook in `docs/deployment.md` is the long form of every step below.

## 1. Repository and secrets on the server

- [ ] 1.1 *(operator action)* Generate the read-only deploy key on the server, add its public part
      in the repository's GitHub settings, then clone to `/opt/ai-researcher` — verify that
      `git pull` works, a push is rejected, and `git rev-parse HEAD` equals `origin/master`
- [ ] 1.2 *(operator action)* Create `/opt/ai-researcher/.env` with `DATABASE_URL` and a
      disposable temporary `API_KEY` (mode `600`, owner `deploy`) — verify with
      `docker compose config --quiet` that Compose resolves both without printing their values

## 2. First start, loopback only

- [ ] 2.1 Run `docker compose up -d --build` and verify that `docker compose ps` reports the
      container healthy and that the logs show the Alembic upgrade reaching the head revision
- [ ] 2.2 Verify the stack on the server itself: `/health` answers `200`, `/health/ready` answers
      with the database connected, and `/api/v1/research` without a key answers `401`

## 3. Exposure

- [ ] 3.1 Verify with `ss -tlnp` that nothing is published except the container on
      `127.0.0.1:8000` — the proxy is not installed yet, so 80 and 443 are still closed — and
      that a connection to 8000 from the workstation is refused; *(operator action)* open 443 in
      the provider's firewall

## 4. TLS

- [ ] 4.1 Install Nginx, **remove the packaged default site**, then stop Nginx — verify with
      `ss -tlnp` that nothing listens on 80, so the certbot post-hook can never serve the
      packaging's "Welcome to nginx" page on a host that has no firewall
- [ ] 4.2 *(operator action: certificate account e-mail)* Issue the certificate with
      `certbot certonly --standalone -d 31.187.73.201.sslip.io --pre-hook "systemctl stop nginx"
      --post-hook "systemctl start nginx" --agree-tos --no-eff-email -m <email>` — verify that
      `certbot certificates` lists the lineage with a future expiry
- [ ] 4.3 Copy `ops/nginx/ai-researcher.conf` into `sites-available`, link it and start Nginx —
      verify that `nginx -t` passes with the certificate in place, that the file on the server is
      byte-identical to the checkout (`cmp`), and close `manual-006-tracked-nginx-config` in the
      manual testing backlog
- [ ] 4.4 Verify the public HTTPS behaviour **from the workstation**: 443 answers, `/health`
      answers `200`, `/health/ready` answers with the database connected, and `http://…/health`
      answers `301` to HTTPS
- [ ] 4.5 Inspect the served certificate — issuer Let's Encrypt, subject carrying the sslip.io
      name, dates in the future — and update `manual-005-vps-certificate-and-renewal` with the
      result
- [ ] 4.6 Confirm unattended renewal: `systemctl list-timers` shows the certbot timer and
      `certbot renew --dry-run` succeeds with the stop/start hooks

## 5. Production key

- [ ] 5.1 *(operator action)* Replace the temporary key in `.env` with the production value and
      `docker compose up -d` — verify over HTTPS that the old key answers `401` and the new one
      `200`

## 6. End-to-end verification

- [ ] 6.1 Verify the public contract through the proxy: `GET /health` → `200`, `GET /health/ready`
      → `200` with `"database":"connected"`, `POST /api/v1/research` with the key → `201`, the
      created record deleted → `204`, `GET /api/v1/research` without the key → `401`; record the
      commands and answers in the verification section
- [ ] 6.2 Verify that the deployed release is the pushed one: `git rev-parse HEAD` on the server
      equals `origin/master` on the workstation
- [ ] 6.3 Verify restart-on-failure: `docker kill` the container, confirm Compose brings it back
      and `/health` answers `200` again
- [ ] 6.4 Verify logs: one request appears in `/var/log/nginx/access.log`, `docker compose logs`
      shows the application output, and neither log contains the API key value
- [ ] 6.5 Run `docker builder prune -f` and record `docker system df` — verify the build cache is
      gone and the disk headroom is documented

## 7. Documentation and final checks

- [ ] 7.1 Update the deployed-state documentation: `AGENTS.md` §1 and §11 (MVP 0.1 complete, the
      service reachable over HTTPS, TLS terminated by the host Nginx, certbot not owning the site
      file), and `README.md`, whose CI section still says the release belongs to `ops-001` —
      verify by grepping `AGENTS.md` and `README.md` for `ops-001` and for the "not deployed"
      wording and confirming that no stale statement survives the deployment
- [ ] 7.2 Run `uv run ruff check .` and confirm with `git diff --stat master...HEAD` that no
      application code changed; if `app/` or `tests/` did change, run the suite against the
      disposable PostgreSQL and record the result
- [ ] 7.3 Run `openspec validate ops-002-vps-deployment-run --strict` and
      `openspec validate --specs --strict`, and verify that both report no problem
- [ ] 7.4 Record the result of every check in this file and verify that no deferred check is
      missing from `docs/manual-testing-backlog.md`

## Verification

_(to be filled during implementation with the commands run and their results)_

## Workflow follow-up

- Propose each commit stage (`ops(deploy)`, `docs(deploy)`) and wait for user approval.
- After every task passes: archive the change with `openspec archive`, set the backlog row to
  `Done`, and propose the archive commit.
- Do not push, open a PR or merge unless the user asks.
