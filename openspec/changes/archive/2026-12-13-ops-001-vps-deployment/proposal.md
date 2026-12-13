# Proposal

## Why

The VPS was blank: no deployment user that can run containers, no swap file to survive a build on
1 GB of RAM, no Docker, and nothing in the repository describing how to put the container on the
machine or how to expose it over TLS. Running the deployment without those artifacts would be a
one-off sequence of shell commands, forgotten by the next person. This change delivers the
artifacts and the prepared host; the deployment itself is `ops-002-vps-deployment-run`.

## What Changes

- Add `ops/nginx/ai-researcher.conf` — the site file in its final shape: port 80 redirects to
  HTTPS, port 443 terminates TLS and proxies to `127.0.0.1:8000`, no custom `log_format`, so no
  log line can record the `X-API-Key` header.
- Add `docs/deployment.md` — the runbook: provisioning, secrets, the release procedure, operating
  commands, rollback and known limits.
- Add `docs/https-without-domain.md` — the certificate procedure: a Let's Encrypt certificate for
  the `sslip.io` name, issued and renewed with `certbot certonly --standalone` so certbot never
  rewrites the tracked site file.
- Update `README.md` with a deployment section and the public address.
- Prepare the host: the non-root `deploy` user with sudo and Docker access, a 2 GB swap file,
  Docker Engine with capped container logs, and a recorded baseline of the host's SSH policy and
  listening ports — the machine is shared with other projects, so this change measures that state
  instead of changing it.
- Record the checks that can only be performed on the host in `docs/manual-testing-backlog.md`.

**Out of scope:** running the service, the certificate itself and the end-to-end verification
(`ops-002-vps-deployment-run`); the host-wide SSH and firewall policy
(`debt-003-shared-host-ssh-hardening`); a purchased domain; any application code.

**Affected layers**: `deploy`, `docs`.

## Capabilities

### New Capabilities

None. This change adds documentation, a proxy configuration and host preparation; it does not
change the behaviour a client observes, so it carries no spec delta and is archived with
`--skip-specs`. The deployed behaviour is published by `ops-002`.

### Modified Capabilities

None.

## Impact

- **Repository:** `ops/nginx/ai-researcher.conf`, `docs/deployment.md`,
  `docs/https-without-domain.md`, a README section and two rows in the manual testing backlog.
- **Systems:** the VPS gains a `deploy` user, a swap file and Docker; no port is opened to the
  public yet, and no service runs.
- **No application code, no dependency, no migration, no API change.**
