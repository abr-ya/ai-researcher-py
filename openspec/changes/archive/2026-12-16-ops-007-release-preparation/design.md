# Design

## Context

The audit basis — verified against the repository and the VPS on 2026-12-15
(`docs/ci-cd/auto-deploy-roadmap.md` §5); mutable facts are re-confirmed by the tasks,
and the roadmap's stale line about `ops-003` is corrected:

- The repository is public and uses `master`. `.github/workflows/ci.yml` runs Ruff and
  pytest against a `postgres:17-alpine` service container on every push to `master` and
  every pull request against it; it uses a read-only token (`contents: read`),
  cancels superseded runs, pins its actions to exact releases, carries no secret and
  does not deploy. `tests/test_ci_workflow.py` asserts all of that from the file.
- The release is manual: SSH → `git pull --ff-only` → `docker compose up -d --build` →
  `docker builder prune -f` → `ops/smoke-test.sh`
  (`docs/ci-cd/deployment.md` §8). The image is built on the VPS in ~61 s.
- The VPS: Ubuntu 24.04.5, 1 vCPU, 961 MiB RAM, 2 GB swap, 9.4 GB disk (3.7 GB free
  after pruning), Docker Compose v5.8.1, host Nginx + certbot (certificate valid until
  2027-03-13), the production `.env` on the host, a checkout of `master` at
  `/opt/ai-researcher` through a read-only deploy key, the container published on
  `127.0.0.1:8000` only.
- The release gate is `ops/smoke-test.sh` — 15 checks; `--full` adds a restart check
  and the certificate renewal dry run.
- Since the roadmap was written: `ops-003` is Done — development runs on the `dev`
  Neon branch with its own password, migrations are applied to development first
  (`docs/ci-cd/deployment.md` §9). `debt-001` (bounded database calls) is Done;
  `debt-003` (shared-host SSH/firewall policy) is open and re-checked on 2026-12-15.
- The only normative statement about deployment is the `continuous-integration`
  requirement "The pipeline does not deploy … deployment stays a separate, explicitly
  requested operation". Auto-deploy will make the second half false, so the contract
  must be rewritten before the automation exists.

## Goals / Non-Goals

**Goals:**

- An owner-ratified release design (ADR) recorded before any automation is built.
- A normative CI/CD boundary, enforced by tests, that `ops-008`…`ops-011` inherit
  instead of invent.
- A refreshed, honest fact base (audit) for the later changes.

**Non-Goals:**

- No workflow, registry, compose file, script or server change — this change produces
  documentation, a spec delta and tests only.
- No zero-downtime deploys, no blue-green (roadmap §7).

## Decisions

The owner ratified the three previously-open choices on 2026-12-15; everything else was
already fixed by the roadmap.

### D1: Public GHCR

**Choice:** the image is published to GHCR as public.

**Why:** the repository is public, the image contains no secret by construction
(configuration arrives at runtime through the environment; `.env` never enters the
build context), and a public image lets the VPS pull anonymously — no registry
credential stored on the server, nothing to rotate. **Precondition:** `ops-008`
audits the built layers for private data before the first public publish; if the audit
finds anything, the decision is revisited before publishing.

**Alternatives:** private GHCR — stronger against information leak, but adds a
read-only token on the VPS and pull credentials in Compose; rejected for a public
repository with a secret-free image.

### D2: Short downtime accepted

**Choice:** a release may stop the old container before the new one is healthy;
downtime of seconds is acceptable.

**Why:** one VPS, no orchestration; blue-green and zero-downtime are out of scope
(roadmap §7). The smoke gate bounds the window: a failed release rolls back.

**Alternative:** rolling/blue-green — rejected as machinery without a requirement.

### D3: CI and CD are different workflows behind a hard gate

**Choice:** `ci.yml` stays exactly as it is — secret-free, read-only, non-deploying.
A deployment workflow, when it exists (`ops-008`+), starts only from a completed check
run whose event was a push to `master` and whose conclusion was success
(`workflow_run`), and deploys exactly that run's head SHA. No workflow ever deploys
from a pull request.

**Why:** unverified code must never reach production; the gate is mechanical, not
procedural. The spec delta makes it normative, and the extended tests hold it from the
moment a second workflow file appears.

**Alternative:** deploy job inside `ci.yml` — rejected: it would drag the check
pipeline into secret territory and break the secret-free guarantee tests already
enforce.

### D4: Release identity is the commit

**Choice:** the image is tagged with the SHA; deployment pins the immutable digest.
`latest` is never the source of truth.

**Why:** a release must be reproducible and attributable; a re-run must not silently
replace what a previous release selected.

### D5: Migrations are a controlled release step, verified on development first

**Choice:** migrations run once, as a controlled step of the release, from the new
image; the schema prefers backward-compatible expand/contract so the old version keeps
serving during the window; every migration is applied to and verified on the `dev`
branch before the release (`docs/ci-cd/deployment.md` §9). No automatic downgrade.

**Why:** doubles and mid-air schema changes are the classic failure mode of scripted
deploys; expand/contract plus dev-first keeps the rollback question (D6) answerable.

### D6: Rollback is conditional and honest

**Choice:** a failed release restores the previous digest only when the database
schema is compatible; otherwise it stops and asks for manual recovery. A rolled-back
release still counts as a failed release — the failure is recorded, not hidden.

**Why:** restoring code over an incompatible schema trades a visible failure for a
silent data-integrity problem.

### D7: The automation's SSH access is a forced command

**Choice (direction, implemented in `ops-010`):** the deployment credential is a
single-purpose SSH key whose forced command runs one deploy entrypoint; no arbitrary
shell, no forwarding. The Docker group stays what it is — root-equivalent, not a
security boundary.

**Why:** the deploy key must not become a remote root shell; a forced command is the
smallest enforceable restriction and is easy to verify. **Alternative:** a narrow
sudo wrapper — more flexible, more moving parts on a shared host; rejected.

### D8: Release state is atomic on disk

**Choice (for `ops-009`):** the deploy entrypoint writes the release state (previous
digest, current digest, stage) atomically, so an interrupted SSH session or a reboot
can be diagnosed and resumed safely; a server-side lock serialises releases.

**Why:** an interrupted deploy must never leave "unknown state" behind.

## Risks / Trade-offs

- **Public image.** Mitigated by construction (no secret in the image) and by the
  `ops-008` layer audit before the first publish; revisit D1 if that audit surprises.
- **Downtime window.** Bounded by the smoke gate and the accepted D2; documented so
  nobody mistakes it for an outage.
- **Vacuous tests.** The new contract tests pass trivially while `ci.yml` is the only
  workflow. That is intended: they bind exactly when `ops-008` adds `release.yml`,
  and `ops-008`'s own tests will exercise the real workflow file against them.

## Migration Plan

Documentation, a spec delta and tests; no production change, nothing to roll back.
The order inside the change: audit first (facts), then the ADR (decisions), then the
contract (spec + tests + AGENTS.md).
