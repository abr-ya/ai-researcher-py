# Proposal

## Why

`ops-001` prepared the ground: the VPS has the `deploy` user, a 2 GB swap file and Docker with
capped logs, and the repository ships the tracked Nginx site, the certificate procedure and the
runbook. The service itself still answers only on the developer machine, so acceptance items
12–14 of `docs/MVP_0.1.md` §16 are unmet. This change runs the prepared deployment.

## What Changes

- Add a read-only GitHub deploy key on the server, clone the repository to `/opt/ai-researcher`
  and pin the checkout to `master`.
- Create the server-side `.env` with `DATABASE_URL` and a disposable temporary `API_KEY`, typed by
  the operator; replace it with the production key only after HTTPS answers.
- Start the compose stack, verify it on `127.0.0.1:8000`, then install the tracked Nginx site and
  confirm that the only public ports are 80 and 443.
- Issue a Let's Encrypt certificate for `31.187.73.201.sslip.io` with
  `certbot certonly --standalone` and the stop/start hooks, and verify the served certificate,
  the HTTPS-only redirect and the renewal dry run.
- Verify the public contract end to end: health, readiness, `201` create, `204` delete and `401`
  without the key.
- Verify operation: restart on container failure, logs that hold no key, pruned build cache, and a
  deployed commit equal to `master`.
- Update `AGENTS.md` §1 and §11 to the deployed state, because the repository is the source of
  truth for the next agent.

**Out of scope:** the deployment artifacts and host preparation (`ops-001`, done); the host-wide
SSH and firewall policy (`debt-003`); a purchased domain; automated CI/CD; any application code.

**Affected layers**: `deploy`, `docs`.

## Capabilities

### New Capabilities

- `production-deployment`: the deployed service as an operator and a client see it — the TLS
  proxy, HTTPS-only reachability, secrets supplied at run time, restart on failure, and logs
  without the key.

### Modified Capabilities

None. The API, its error envelope, the health endpoints and the container image keep their
published behavior; this change only puts them on the VPS.

## Impact

- **Systems:** the VPS (Nginx, certbot, the compose stack), the Neon database (the same one as
  development), the provider firewall (443 must be open).
- **Repository:** `AGENTS.md` §1 and §11 move from "not deployed yet" to the deployed state; the
  backlog closes `ops-002` when the change is archived. No application code, no dependency, no
  migration.
- **Clients:** the API becomes reachable at `https://31.187.73.201.sslip.io` with the production
  key; the temporary key used during provisioning stops working.
