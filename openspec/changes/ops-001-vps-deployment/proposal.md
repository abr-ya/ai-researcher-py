# Proposal

## Why

MVP 0.1 is complete in code — the app, the database layer, the API, the tests, the image and
CI all exist and are archived — but the service still runs only on a developer machine. The
stage's remaining acceptance criteria (MVP 0.1 §16 items 12–14) require a deployed, publicly
reachable service and deployment instructions, and the backlog's only open MVP 0.1 row is
`ops-001-vps-deployment`.

## What Changes

- Deploy the existing containerized service to the provisioned Ubuntu VPS
  (IP `31.187.73.201`, 1 vCPU / 1 GB RAM / 10 GB disk) using Docker Engine and
  `docker-compose.yml` from the repository.
- Install Nginx on the same VPS as a reverse proxy: it listens on port 80 and forwards to the
  compose-published loopback port 8000, so the API is reachable at
  `http://31.187.73.201`.
- Establish manual SSH access from the developer workstation using a new dedicated
  ed25519 key (no password logins afterwards).
- Write the production runbook: server provisioning (Docker install, non-root deploy user),
  deployment steps, secret handling (`DATABASE_URL`, `API_KEY` in a server-side `.env`,
  entered by the user, never in the image or the repository), logging and restart behavior.
- Use the same Neon database as development (decision: one database for MVP 0.1; the key is
  a temporary value to be rotated when TLS arrives).
- Update `README.md` with deployment instructions (MVP 0.1 §15).
- Split the backlog: narrow `ops-001` to the HTTP-over-IP deployment above and add
  `ops-002-https-domain` (Proposed) for the domain, certbot and HTTPS-only switch that
  close the remaining acceptance criterion "reachable over HTTPS".

**Out of scope:** domain name, DNS records, TLS certificates and HTTPS (all move to
`ops-002-https-domain`); automated CD (deployment stays manual, per MVP 0.1 §14); any
change to the application code, the API contract, the compose file or the Docker image.

## Capabilities

### New Capabilities

- `production-deployment`: how the service is deployed and operated on the production VPS —
  the Nginx reverse proxy in front of the container, public reachability over plain HTTP by
  IP, secrets supplied through a server-side `.env`, SSH access with a dedicated key,
  container restart on failure, and the operational logging of the deployment.

### Modified Capabilities

_(none — the image, the compose stack, the API and the health endpoints keep their current
spec-level behavior; `container-image` already covers what the container does. The
deployment consumes them as they are.)_

## Impact

- **Layers:** `deploy`, `docs`.
- **Systems:** the VPS (Docker Engine, Docker Compose, Nginx, ufw), the Neon production
  database (same as development), the developer workstation (new SSH key).
- **Repository:** new ops runbook and deployment docs under `docs/`, a tracked Nginx site
  config, README deployment section, backlog update (narrowed `ops-001` scope, new
  `ops-002-https-domain` row). No application code changes.
- **Security note:** until `ops-002` lands, the `X-API-Key` header travels in cleartext;
  the runbook must mandate a disposable key for this period and its rotation at TLS time.
