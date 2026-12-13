# Proposal

## Why

MVP 0.1 is complete in code — the app, the database layer, the API, the tests, the image and
CI all exist and are archived — but the service still runs only on a developer machine. The
stage's remaining acceptance criteria (MVP 0.1 §16 items 12–14) require a deployed service
reachable over HTTPS, and the backlog's only open MVP 0.1 row is `ops-001-vps-deployment`.

## What Changes

- Deploy the existing containerized service to the provisioned Ubuntu VPS
  (IP `31.187.73.201`, 1 vCPU / 1 GB RAM / 10 GB disk) using Docker Engine and
  `docker-compose.yml` from the repository.
- Install Nginx on the same VPS as the TLS-terminating reverse proxy. It serves HTTPS on port
  443 for the public name `31.187.73.201.sslip.io` (a public DNS service that answers any
  `<ip>.sslip.io` query with that IP — no domain purchase, no DNS account) and forwards to
  the compose-published loopback port 8000. Port 80 answers only with a redirect to HTTPS
  and the ACME challenge path.
- Obtain a normal Let's Encrypt certificate for that name with
  `certbot certonly --standalone` (HTTP-01 validation on port 80, with stop/start hooks for
  renewal) and rely on certbot's renewal timer. Certbot never edits the tracked site
  configuration, so the repository and the server stay on the same file.
- The API is therefore **HTTPS-only**: no cleartext period, no `ops-002` backlog split —
  this change closes MVP 0.1 acceptance item 13 itself. The approach, prerequisites and
  alternatives are argued in `docs/https-without-domain.md`.
- Establish SSH access with a dedicated ed25519 key for routine operation. The host is shared
  with other projects and is reached from several machines, so its authentication policy —
  password login, allow-lists, brute-force protection — is left exactly as it is; the host-wide
  hardening is tracked as a separate backlog item.
- Write the production runbook: server provisioning (non-root deploy user, a swap file for
  the 1 GB RAM host, Docker install, clone via read-only GitHub deploy key, build-cache
  hygiene on the 10 GB disk), release procedure, secret handling (`DATABASE_URL` and
  `API_KEY` in a server-side `.env`, typed by the operator; a temporary key serves until the
  redirect is in place, the production key only after it), logging and rollback.
- Use the same Neon database as development (decision for MVP 0.1).
- Update `README.md` with deployment instructions (MVP 0.1 §15).
- Update `AGENTS.md` — the single source of truth for agents — where this change makes it
  stale: §1 (the "only ops-001 remains" state) and §11 (what the deployment owns,
  including TLS, which this change now delivers).

**Out of scope:** buying a domain and creating a DNS zone (the sslip.io name can be swapped
for a real domain later without changing the steps — `docs/https-without-domain.md`
"Alternatives"); automated CD (deployment stays manual, per MVP 0.1 §14); any change to the
application code, the API contract, the compose file or the Docker image.

## Capabilities

### New Capabilities

- `production-deployment`: how the service is deployed and operated on the production VPS —
  the TLS-terminating Nginx reverse proxy in front of the container, public reachability
  over HTTPS with a real certificate, secrets supplied through a server-side `.env`, SSH
  access with a dedicated key, container restart on failure, recovery from container
  failure, and the operational logging of the deployment.

### Modified Capabilities

_(none — the image, the compose stack, the API and the health endpoints keep their current
spec-level behavior; `container-image` already covers what the container does. The
deployment consumes them as they are.)_

## Impact

- **Layers:** `deploy`, `docs`.
- **Systems:** the VPS (Docker Engine, Docker Compose, Nginx, certbot, a swap file; its SSH and
  firewall policy stays untouched), the Neon production database (same as development), the
  developer workstation (new SSH key), the provider firewall (port 443 must be open there too).
- **Repository:** new ops runbook and deployment docs under `docs/`, a tracked Nginx site
  config, README deployment section, `AGENTS.md` §1 and §11 updates, no `ops-002` backlog
  split (row removed again). No application code changes.
- **Security posture:** the redirect is installed before the production API key serves its
  first request, so the key never travels in cleartext; the temporary key that serves during
  provisioning is disposable by construction. No log format writes the `X-API-Key` header.
