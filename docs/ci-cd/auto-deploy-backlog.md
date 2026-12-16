# AI Researcher — Automatic Deployment Backlog

Version 0.2 · 2026-12-16 · P1 · proposal for implementation · language: English (per `AGENTS.md` §10)

Goal: merge/push to `master` → successful CI → Docker build on GitHub → GHCR → SSH → VPS pull →
Compose → smoke → release confirmed or safe rollback.

Basis: the options review of 2026-12-15 (options A/B/C) and the selected combination **A+C**
(option D). The existing secret-free CI, manual release and smoke script stay until the
replacement is verified. Change IDs are provisional: check the taken IDs and naming rules in
`AGENTS.md` and `openspec/backlog.md` before creating each one. Do not create all changes upfront.
Note (2026-12-15): `ops-001`, `ops-002` and `ops-006-custom-domain-https` are already taken in the
backlog, and the MVP 0.2 plan names `ops-003`…`ops-005`; this plan therefore proposes
`ops-007`…`ops-011`.

## Change map

| Change (proposed ID) | Result | Depends on | Estimate |
|---|---|---|---|
| ops-007-release-preparation | Contract and audit | — | 1–1.5 h |
| ops-008-container-publishing | Audited publishing workflow | 007 | 1.5–2 h |
| ops-009-image-deployment | First GHCR audit and tested manual digest deploy path | 008 | 2.5–3.5 h |
| ops-010-auto-deployment | First live digest release, then automatic deploy from GitHub | 009 | 1.5–2 h |
| ops-011-release-verification | Verification and operations documentation | 010 | 2–3.5 h |

20 tasks in total, roughly 8.5–12.5 hours. Priority P1 for the initiative; every task below is
required to complete it. Security checks are performed in each change, not only in the last one.

## Change 1 — ops-007-release-preparation

- [x] **1.1 Infrastructure audit.** Check `ci.yml`, the Dockerfile, Compose, VPS CPU
      architecture, free disk, SSH, Nginx, `ops/smoke-test.sh`, Alembic, the restart policy and
      the current runbook. Known as of 2026-12-15 (confirm and record what remains): the
      repository is public; `ci.yml` runs Ruff and pytest on `postgres:17-alpine`; the VPS is
      Ubuntu 24.04.5, 1 vCPU, 961 MiB RAM, 9.4 GB disk with 3.7 GB free, Docker Compose v5.8.1,
      Nginx + certbot, server-side build about 61 s; `debt-001` (bounded database calls) is Done;
      `ops-003` (environment separation) is Done. Acceptance: a list of actual paths,
      limits and blockers; do not enable automation on an unsafe configuration.
- [x] **1.2 Release design.** Agree GHCR visibility, SHA/digest, acceptable downtime, migration
      order, rollback rules, state storage and recovery. Acceptance: an ADR/design with explicit
      decisions; a public image contains no private data.
- [x] **1.3 OpenSpec contracts.** Record the agreed rule (2026-12-15): `ci.yml` stays
      secret-free, read-only and non-deploying; a separate release/CD workflow may deploy only a
      verified `master` SHA after a successful `CI` run, using a GitHub Environment-scoped
      deployment credential and no application secrets. Update the `continuous-integration`
      spec, `tests/test_ci_workflow.py` and `AGENTS.md` accordingly. Acceptance: the requirements
      distinguish CI from CD; tests assert no deployment on pull requests and the exact-SHA gate
      of the release workflow.

**Gate:** agreed design; no production change before the next stage.

## Change 2 — ops-008-container-publishing

- [x] **2.1 Docker image audit.** Check the uv lock, non-root runtime, `.dockerignore`, absence of
      `.env`, keys and secrets in the layers, and the target architecture. Acceptance: local
      run and image inspection.
- [x] **2.2 Build workflow.** Create `release.yml` with a gate on a successful `CI` run for
      the exact `master` SHA (for example `workflow_run` with `event = push`,
      `branch = master`, `conclusion = success`, checkout of `head_sha`). Never use unverified
      pull-request code. Acceptance here: contract tests reject unsafe gates and verify that
      the workflow measures build time, SHA and cache reuse; first live values move to `ops-009`.
- [x] **2.3 GHCR publishing.** Use `GITHUB_TOKEN` with `contents: read` and `packages: write`
      only in the publishing job. Acceptance here: the workflow has no application secret and
      reports registry publication time and image size; the first GHCR and VPS pull checks move
      to `ops-009`.
- [x] **2.4 Image identity.** SHA tag, OCI source/revision labels, digest as output. Acceptance
      here: workflow checks bind the image to the verified SHA and refuse to replace an existing
      SHA tag; the actual published digest is checked in `ops-009`.

**Gate:** the publishing workflow and local image audit pass; production is not changed.

## Change 3 — ops-009-image-deployment

- [ ] **3.1 First GHCR publish gate.** After the `ops-008` workflow reaches `master`, inspect
      its first published image, successful CI linkage and run summary. Verify
      the full SHA tag, OCI source/revision labels, immutable digest, build/push/job durations,
      uncompressed size and cache count; verify failed or skipped stages never claim success.
      Confirm public GHCR visibility, then pull the exact digest read-only on the VPS.
      Record the first values and confirm production still runs the old image. If the run failed,
      diagnose and fix it before starting server deployment.
- [ ] **3.2 Production Compose.** A proposed `compose.prod.yml` uses the image by digest, without
      `build`. Keep env, ports, volumes, healthcheck and restart policy. Acceptance: the Compose
      config is valid, local and production scenarios are separated, and configuration and
      scripts are updated in a controlled way compatible with a release.
- [ ] **3.3 Deploy script.** `ops/deploy.sh`: strict check of the allowed
      registry/repository/digest, `flock`, disk check, pull, saving the previous state,
      `compose up --no-build`. Store release state atomically and plan recovery after an
      interruption. Acceptance before merge: disposable-environment deployment is idempotent;
      a wrong digest and a parallel run are rejected safely. Instrument actual VPS pull seconds,
      digest and result on every deployment; distinguish cached from downloaded layers. The first
      live deployment measurement moves to Change 4.
- [ ] **3.4 Database migrations.** Check the current entrypoint; prevent a double Alembic run.
      Run migrations as a separate controlled step from the new image, ensure compatibility with
      the old version and a data recovery plan. Acceptance before merge: a migration error blocks
      the release; there is no automatic downgrade; verified on a separate test database and dev.
- [ ] **3.5 Smoke & rollback.** Use `ops/smoke-test.sh` with a bounded wait for readiness and
      HTTPS; keep the previous digest and compatible configuration. On failure restore the
      previous image only when the database schema is compatible, then repeat smoke; otherwise
      stop and report that manual recovery is needed. Acceptance before merge: short
      disposable checks prove compatible rollback preserves the failed release result;
      focused tests verify separate rollback-failure reporting.
- [ ] **3.6 Retention.** Keep the current and previous working images; remove only unused
      versions owned by the project after a success. Acceptance before merge: short
      disposable Docker checks show the current, previous and unrelated images remain available;
      focused tests verify only eligible project images are removed.

**Gate:** first published image audited and pulled read-only on the VPS; the manual release path,
rollback and retention pass the short disposable core gate (same-schema success, migration
failure with the old service still running, compatible rollback after readiness or HTTPS
failure, and image retention). Focused tests cover rejection, state and interruption.
The extended fault matrix moves to Change 5. Production keeps its current image.
Archive before merge; the first live deployment and rollback are the opening gate of Change 4.

## Change 4 — ops-010-auto-deployment

- [ ] **4.0 First live image deployment.** After `ops-009` merges to `master`, wait for successful
      CI and GHCR publication of that exact SHA. Inspect the new image's labels and digest; update
      the VPS checkout, record the old image ID and schema compatibility, check disk, then run the
      manual digest deploy. Record actual VPS pull seconds, cached/downloaded status, readiness
      and external HTTPS smoke. Verify a safe rollback and redeploy while preserving the original
      failed-attempt status. Acceptance: production runs the verified digest, previous image and
      schema remain compatible, and all measurements and recovery evidence are recorded before
      automatic SSH deployment is configured.

- [ ] **4.1 SSH security.** A dedicated key and account, a verified host key, a restricted
      entrypoint/forced command or a narrow sudo wrapper, with no arbitrary shell or forwarding
      and no shared root key. Scripts and configuration of the privileged path are not writable
      by the deploy account. Acceptance: the key allows no arbitrary commands; the Docker group
      is not presented as a fake root restriction.
- [ ] **4.2 GitHub environment.** A production environment, the SSH private key in a secret,
      host/user and verified `known_hosts` in configuration, minimal permissions. Application
      secrets stay on the VPS. Acceptance: pull requests and the build job receive no SSH secret;
      logs reveal no keys.
- [ ] **4.3 Deploy job.** After a successful publish, pass the digest and SHA over SSH; bound the
      timeout; serialise production deployments without cancelling an active release and check
      that `master` is current before starting automatically. A server-side lock is mandatory.
      Acceptance: GitHub receives a correct exit code; an old automatic release does not
      overwrite a new one; an interrupted SSH session is diagnosed from the saved state.
      Record when the verified production smoke test completes and report elapsed seconds from
      the triggering `master` push CI run's GitHub `created_at` to that moment.
- [ ] **4.4 Manual release.** `workflow_dispatch` for a controlled redeploy of a verified image;
      a separate explicit rollback operation with a database compatibility check. Acceptance: an
      arbitrary image cannot be deployed; a rerun and recovery are documented.

**Gate:** the first controlled automatic release; do not expose production access until the
security checks are complete.

## Change 5 — ops-011-release-verification

- [ ] **5.1 Happy path.** Verify PR → CI without deployment, merge → CI → GHCR → SSH → HTTPS;
      match the SHA and digest with the container actually running. Verify a VPS reboot and a
      repeated release. Acceptance: record the first successful release's GitHub build time,
      registry publication time, VPS pull time and push-CI-created-to-smoke time as a baseline;
      verify a repeated release reports the same fields and compare the two runs.
- [ ] **5.2 Failure scenarios.** Expand the disposable `ops/deploy.sh` matrix from the
      `ops-009` core gate with chained releases, repeated runs, interruption and recovery,
      alternate smoke failures, rollback failure and image cleanup. Verify failed CI/build/pull,
      low disk space, unavailable SSH,
      release conflict, stale SHA, migration error, smoke failure and rollback failure. Use a
      staging/isolated environment or safe simulations; do not break production for a test.
      Acceptance: a result matrix, known limits and recovery instructions.
- [ ] **5.3 Documentation & closure.** Update `docs/ci-cd/deployment.md`, `AGENTS.md`, OpenSpec
      and the instructions for key rotation, manual release, recovery and image cleanup.
      Acceptance: tests are green, the documents match the actual process, and the change is
      validated and archived.

## Definition of Done

- [ ] After a successful CI run on `master`, the exact verified image is published and deployed
      automatically; pull requests and failed CI runs deploy nothing.
- [ ] The VPS does not build the application; production secrets never reach GHCR or GitHub logs.
- [ ] Smoke confirms readiness and the external API; a release failure is visible in Actions.
- [ ] Application rollback, the migration policy, reruns and recovery after an interruption are
      verified.
- [ ] Serialisation, SSH restrictions, host key and retention are verified.
- [ ] The runbook is current; manual emergency recovery is available.
- [ ] Every successful release reports build, publication, VPS pull and push-to-verified-prod
      durations with SHA and digest; failures report completed stage timings and their cause.

## Release timing convention

Collect these measurements for the first release and every later real release, in seconds.
The release workflow summary is the per-release record; include UTC timestamps, SHA, digest,
result and whether the image pull reused cached layers. Measure build and publication stages
on GitHub, the actual `docker pull` on the VPS, and production completion after the external
HTTPS smoke test passes. The end-to-end start is the triggering `master` push CI run's GitHub
`created_at`; this is the earliest durable workflow timestamp, a close proxy for the push time
rather than an exact Git ref-update timestamp. A failed release has no successful
push-to-verified-prod duration; report its last completed stage and any rollback separately.
Compare later releases with the first baseline and investigate sustained regressions. Choose
an alert threshold only after several real releases establish normal variation; no separate
scheduled deployment or monitoring service is required for these per-release measurements.
These timings track delivery health; continuous API availability between releases would
require a separate external uptime check.

## Working with OpenSpec

1. Cross-check IDs and existing specs, and read `AGENTS.md`.
2. Take the first unfinished change and create `proposal.md`, `design.md`, `tasks.md` and the
   delta specs according to the repository's OpenSpec workflow. Use the commands of the installed
   OpenSpec version; do not assume slash-command syntax.
3. Implement and verify only its scope, keep the evidence, run validation and archive it. Update
   the status of the matching items in this backlog.
4. Move to the next change. The last change records the end-to-end acceptance without replacing
   the checks of the earlier changes.

Proposed paths: `.github/workflows/release.yml`, `ops/deploy.sh`, `ops/rollback.sh` (or a shared
deploy entrypoint), `compose.prod.yml`, the existing `docs/ci-cd/deployment.md` and `AGENTS.md`.
Confirm exact paths in the audit. Keep this backlog in `docs/ci-cd/auto-deploy-backlog.md`, not in
the OpenSpec archive.

The `ops-007` design settled GHCR visibility, acceptable downtime, SSH direction, migration
strategy and environment separation. `ops-008` implements the publisher and its local checks;
`ops-009` begins with the first live publish and visibility check. Estimates for
`ops-009`…`ops-011` remain provisional.
