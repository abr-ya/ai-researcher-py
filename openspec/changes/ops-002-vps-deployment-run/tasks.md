# Tasks

Tasks marked **operator action** need the user's hands (a GitHub page, a secret, an e-mail
address, a provider panel). The agent prepares the command, the user runs it, and the agent
verifies the result.

The runbook in `docs/deployment.md` is the long form of every step below.

## 1. Repository and secrets on the server

- [x] 1.1 *(operator action)* Generate the read-only deploy key on the server, add its public part
      in the repository's GitHub settings, then clone to `/opt/ai-researcher` — verify that
      `git pull` works, a push is rejected, and `git rev-parse HEAD` equals `origin/master`
- [x] 1.2 *(operator action)* Create `/opt/ai-researcher/.env` with `DATABASE_URL` and a
      disposable temporary `API_KEY` (mode `600`, owner `deploy`) — verify with
      `docker compose config --quiet` that Compose resolves both without printing their values

## 2. First start, loopback only

- [x] 2.1 Run `docker compose up -d --build` and verify that `docker compose ps` reports the
      container healthy and that the logs show the Alembic upgrade reaching the head revision
- [x] 2.2 Verify the stack on the server itself: `/health` answers `200`, `/health/ready` answers
      with the database connected, and `/api/v1/research` without a key answers `401`

## 3. Exposure

- [x] 3.1 Verify with `ss -tlnp` that nothing is published except the container on
      `127.0.0.1:8000` — the proxy is not installed yet, so 80 and 443 are still closed — and
      that a connection to 8000 from the workstation is refused; *(operator action)* open 443 in
      the provider's firewall

## 4. TLS

- [x] 4.1 Install Nginx, **remove the packaged default site**, then stop Nginx — verify with
      `ss -tlnp` that nothing listens on 80, so the certbot post-hook can never serve the
      packaging's "Welcome to nginx" page on a host that has no firewall
- [x] 4.2 *(operator action: certificate account e-mail)* Issue the certificate with
      `certbot certonly --standalone -d 31.187.73.201.sslip.io --pre-hook "systemctl stop nginx"
      --post-hook "systemctl start nginx" --agree-tos --no-eff-email -m <email>` — verify that
      `certbot certificates` lists the lineage with a future expiry
- [x] 4.3 Copy `ops/nginx/ai-researcher.conf` into `sites-available`, link it and start Nginx —
      verify that `nginx -t` passes with the certificate in place, that the file on the server is
      byte-identical to the checkout (`cmp`), and close `manual-006-tracked-nginx-config` in the
      manual testing backlog
- [x] 4.4 Verify the public HTTPS behaviour **from the workstation**: 443 answers, `/health`
      answers `200`, `/health/ready` answers with the database connected, and `http://…/health`
      answers `301` to HTTPS
- [x] 4.5 Inspect the served certificate — issuer Let's Encrypt, subject carrying the sslip.io
      name, dates in the future — and update `manual-005-vps-certificate-and-renewal` with the
      result
- [x] 4.6 Confirm unattended renewal: `systemctl list-timers` shows the certbot timer and
      `certbot renew --dry-run` succeeds with the stop/start hooks

## 5. Production key

- [x] 5.1 Confirm that the key generated during provisioning is the long-lived one: it never left
      the server and never travelled over plain HTTP, so no rotation is needed at this stage —
      verify over HTTPS that a request without the header answers `401` and the same request with
      the value from `.env` answers `200`

## 6. End-to-end verification

- [x] 6.1 Verify the public contract through the proxy: `GET /health` → `200`, `GET /health/ready`
      → `200` with `"database":"connected"`, `POST /api/v1/research` with the key → `201`, the
      created record deleted → `204`, `GET /api/v1/research` without the key → `401`; record the
      commands and answers in the verification section
- [x] 6.2 Verify that the deployed release is the pushed one: `git rev-parse HEAD` on the server
      equals `origin/master` on the workstation
- [x] 6.3 Verify restart-on-failure: stop the server process **inside** the container
      (`docker exec ai-researcher-api-1 kill -TERM 1`), which is a crash from Compose's point of
      view, and confirm the container comes back and `/health` answers `200` again — note that
      `docker kill` is a manual stop and would not exercise the restart policy
- [x] 6.4 Verify logs: one request appears in `/var/log/nginx/access.log`, `docker compose logs`
      shows the application output, and neither log contains the API key value — use
      `ops/smoke-test.sh --full`, which checks both logs and counts key occurrences without
      printing them
- [x] 6.5 Run `docker builder prune -f` and record `docker system df` — verify the build cache is
      gone and the disk headroom is documented

## 7. Documentation and final checks

- [x] 7.1 Update the deployed-state documentation: `AGENTS.md` §1 and §11 (MVP 0.1 complete, the
      service reachable over HTTPS, TLS terminated by the host Nginx, certbot not owning the site
      file), and `README.md`, whose CI section still says the release belongs to `ops-001` —
      verify by grepping `AGENTS.md` and `README.md` for `ops-001` and for the "not deployed"
      wording and confirming that no stale statement survives the deployment
- [x] 7.2 Run `uv run ruff check .` and confirm with `git diff --stat master...HEAD` that no
      application code changed; if `app/` or `tests/` did change, run the suite against the
      disposable PostgreSQL and record the result
- [x] 7.3 Run `openspec validate ops-002-vps-deployment-run --strict` and
      `openspec validate --specs --strict`, and verify that both report no problem
- [x] 7.4 Record the result of every check in this file and verify that no deferred check is
      missing from `docs/manual-testing-backlog.md`

## Verification

Run on 2026-12-13 from a Windows 11 workstation against the VPS `31.187.73.201`
(Ubuntu 24.04.5, 1 vCPU, 961 MiB RAM, 9.4 GB disk). No secret appears below.

| Check | Result |
|---|---|
| Clone on the server | `HEAD` and `origin/master` both `4d0a3f4` |
| Push from the server | rejected: `The key you are authenticating with has been marked as read only` |
| `git pull --ff-only` | works, checkout stays on `master` |
| `.env` | `-rw------- deploy deploy`, `docker compose config --quiet` silent |
| Image build | `61.3 s`, image `ai-researcher:0.1.0`, container `Up (healthy)` |
| `alembic current` | `20261210_0001 (head)` |
| Loopback checks | `/health` `200`, `/health/ready` `200 connected`, `/api/v1/research` `401` |
| Certificate issuance | `certbot certonly --standalone` with stop/start hooks, `Successfully received certificate` |
| `nginx -t` and `cmp` | configuration accepted; server file byte-identical to `ops/nginx/ai-researcher.conf` |
| Listeners | Nginx on `*:80` and `*:443`; container on `127.0.0.1:8000` only |
| Public checks | `https /health` `200`, `/health/ready` `200 connected`, `/api/v1/research` without a key `401`, `http` → `301`, TLS chain verified |
| Served certificate | issuer `C = US, O = Let's Encrypt, CN = YE2`, subject `CN = 31.187.73.201.sslip.io`, valid 2026-12-13 → 2027-03-13 |
| Renewal | `certbot renew --dry-run` succeeded with the hooks; `certbot.timer` enabled and active |
| API key | `401` without the header, `200` with the value from `.env` (kept as the long-lived key, no rotation) |
| `ops/smoke-test.sh` | `15 passed, 0 failed`; with `--full`: `17 passed, 0 failed` |
| Restart on failure | container returns `healthy` after the server process inside it is terminated |
| Logs | no occurrence of the key in `/var/log/nginx/access.log` or in `docker compose logs` |
| Disk | after `docker builder prune -f`: 3.7 GB free, build cache 299 MB, 0% reclaimable |
| Lint and code diff | `uv run ruff check .` clean; `git diff --name-only master...HEAD` contains no `app/` or `tests/` path |
| OpenSpec | change valid with `--strict`; `openspec validate --specs --strict` → `11 passed, 0 failed` |

One incident was found and fixed during the run: the first version of the restart check used
`docker kill`, which Docker treats as a manual stop, so the `unless-stopped` policy did not fire
and the service stayed down. The check now terminates the server process inside the container,
which is a crash from Compose's point of view; the runbook and this file record the difference.

`manual-005-vps-certificate-and-renewal` and `manual-006-tracked-nginx-config` are `Passed`; no
check of this change stays deferred.

## Workflow follow-up

- Propose each commit stage (`ops(deploy)`, `docs(deploy)`) and wait for user approval.
- After every task passes: archive the change with `openspec archive`, set the backlog row to
  `Done`, and propose the archive commit.
- Do not push, open a PR or merge unless the user asks.
