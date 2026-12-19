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
`ops-007`…`ops-013`.

## Change map

| Change | Result | Depends on | Estimate |
|---|---|---|---|
| ops-007-release-preparation | Contract and audit | — | 1–1.5 h |
| ops-008-container-publishing | Audited publishing workflow | 007 | 1.5–2 h |
| ops-009-image-deployment | First GHCR audit and tested manual digest deploy path | 008 | 2.5–3.5 h |
| ops-010-first-live-image-release | First successful production cutover and timing baseline | 009 | 1–2 h plus operator window |
| ops-011-auto-deployment | Restricted GitHub access and tested automatic release path before merge | 010 | 4–6 h |
| ops-012-first-automatic-release | First merged-workflow production release and automatic timing baseline | 011 | 1–2 h plus operator window |
| ops-013-release-verification | Repeated release, recovery checks and operations docs | 012 | 2–3.5 h |

The first six changes are complete; Change 7 is in progress. The original Change 5
combined implementation before merge with a first automatic release that can only happen after merge. The latter is now Change 6; the
extended checks are Change 7. Remaining estimates are provisional and exclude waiting on GitHub,
a production maintenance window and unexpected VPS or database recovery work. Priority P1 for the
initiative. Production rollback drills are separate from the first happy-path cutover.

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

- [x] **3.1 First GHCR publish gate.** After the `ops-008` workflow reaches `master`, inspect
      its first published image, successful CI linkage and run summary. Verify
      the full SHA tag, OCI source/revision labels, immutable digest, build/push/job durations,
      uncompressed size and cache count; verify failed or skipped stages never claim success.
      Confirm public GHCR visibility, then pull the exact digest read-only on the VPS.
      Record the first values and confirm production still runs the old image. If the run failed,
      diagnose and fix it before starting server deployment.
- [x] **3.2 Production Compose.** A proposed `compose.prod.yml` uses the image by digest, without
      `build`. Keep env, ports, volumes, healthcheck and restart policy. Acceptance: the Compose
      config is valid, local and production scenarios are separated, and configuration and
      scripts are updated in a controlled way compatible with a release.
- [x] **3.3 Deploy script.** `ops/deploy.sh`: strict check of the allowed
      registry/repository/digest, `flock`, disk check, pull, saving the previous state,
      `compose up --no-build`. Store release state atomically and plan recovery after an
      interruption. Acceptance before merge: disposable-environment deployment is idempotent;
      a wrong digest and a parallel run are rejected safely. Instrument actual VPS pull seconds,
      digest and result on every deployment; distinguish cached from downloaded layers. The first
      live deployment measurement moves to Change 4.
- [x] **3.4 Database migrations.** Check the current entrypoint; prevent a double Alembic run.
      Run migrations as a separate controlled step from the new image, ensure compatibility with
      the old version and a data recovery plan. Acceptance before merge: a migration error blocks
      the release; there is no automatic downgrade; verified on a separate test database and dev.
- [x] **3.5 Smoke & rollback.** Use `ops/smoke-test.sh` with a bounded wait for readiness and
      HTTPS; keep the previous digest and compatible configuration. On failure restore the
      previous image only when the database schema is compatible, then repeat smoke; otherwise
      stop and report that manual recovery is needed. Acceptance before merge: short
      disposable checks prove compatible rollback preserves the failed release result;
      focused tests verify separate rollback-failure reporting.
- [x] **3.6 Retention.** Keep the current and previous working images; remove only unused
      versions owned by the project after a success. Acceptance before merge: short
      disposable Docker checks show the current, previous and unrelated images remain available;
      focused tests verify only eligible project images are removed.

**Gate:** first published image audited and pulled read-only on the VPS; the manual release path,
rollback and retention pass the short disposable core gate (same-schema success, migration
failure with the old service still running, compatible rollback after readiness or HTTPS
failure, and image retention). Focused tests cover rejection, state and interruption.
The extended fault matrix moves to Change 7. Production keeps its current image.
Archive before merge; the first live digest cutover is the opening gate of Change 4.

## Change 4 — ops-010-first-live-image-release

- [x] **4.1 Candidate identity.** Select the image published after `ops-009` merged from a
      successful `master` CI run. Match the exact SHA, immutable top-level digest, OCI labels,
      architecture and publish run. Record available build, push and job durations; mark
      inaccessible counters unavailable. The older audited image has migration-on-start and is
      not a cutover candidate.
- [x] **4.2 Preflight.** Update the VPS checkout to the selected `master` SHA; record disk space,
      current image ID, release state and Alembic revisions. Preserve the old image and recovery
      route. If a candidate changes schema, require prior proof on Neon `dev` that the old image
      can serve with the new schema and a data recovery plan before touching production.
- [x] **4.3 First live release.** Run the existing `ops/deploy.sh` by digest once. Confirm its
      zero exit status, matching running image, readiness and external HTTPS smoke. Record pull
      seconds, cached/downloaded status, completed smoke time and prior/current identities in
      the change and runbook. Do not induce a production failure to test rollback here. An actual
      release failure follows the existing guarded recovery rules and blocks completion.

**Gate:** production serves the verified digest and external HTTPS smoke passes; baseline
measurements and recovery state are recorded. No GitHub deployment credential is introduced.

## Change 5 — ops-011-auto-deployment

- [x] **5.1 SSH security.** Add a dedicated key and account, verified host key and restricted
      command or narrow privileged wrapper. No arbitrary shell, forwarding, shared root key or
      deploy-writable privileged scripts. Test the restriction before storing the key in GitHub.
- [x] **5.2 GitHub environment.** Configure a production environment with the deployment key,
      host/user and verified `known_hosts`; keep application secrets on the VPS. Confirm pull
      requests and build jobs receive no SSH secret and logs reveal no keys.
- [x] **5.3 Automatic deploy job.** After a successful publish, pass the verified digest and SHA
      to the VPS with bounded timeout and non-cancelling serialization. Check that `master` is
      still current and retain the server lock. Report the deploy result, final smoke time and
      elapsed time from the triggering `master` CI run's `created_at` to verified production.
- [x] **5.4 Pre-merge gate.** Test the restricted key, identity/stale-SHA rejection, serialized
      release path and workflow result against a disposable target. Confirm a PR or failed CI
      cannot access the deployment key or start deployment. Record results before archive.

**Gate:** restricted production access and the automatic path are configured and tested before
archive and merge. The Linux/Docker `ops/tests/deploy-check.sh --core` manual-release regression
gate is deferred to High-priority `manual-008-deploy-check-core-ops-011` in
`docs/manual-testing-backlog.md`. The live service remains on its current digest until Change 6.

## Change 6 — ops-012-first-automatic-release

- [x] **6.1 First automatic release.** After `ops-011` merges, verify the successful `master`
      CI run publishes and automatically deploys the same SHA/digest. Confirm the running image,
      readiness and external HTTPS smoke; record the deploy result, VPS pull and final smoke time.
      If the run fails, diagnose and recover before completing this change.
- [x] **6.2 Baseline and exclusions.** Record build, registry push, VPS pull and
      CI-created-to-verified-production durations for the first successful automatic release.
      Confirm PR and failed-CI runs deploy nothing using workflow evidence and contract checks.

**Gate:** the first controlled automatic production release succeeds with restricted access and
its timing baseline is recorded. Archive before merge; the next master push enters Change 7.

## Change 7 — ops-013-release-verification

- [x] **7.1 Repeatability.** Verify another release and a safe rerun, comparing build, registry
      push, VPS pull and CI-created-to-smoke durations with the first automatic baseline.
- [x] **7.2 Recovery checks.** Exercise rollback and failure paths in a disposable or staging
      environment, including stale SHA, unavailable pull/SSH, migration or smoke failure,
      interruption and rollback failure. Do not induce a production outage for a drill. Record
      a result matrix and any remaining limits; the rare extended multi-image matrix can be
      tracked separately if it would delay the primary release gate.
- [ ] **7.3 Operations closure.** Document key rotation, manual release and emergency recovery,
      update `AGENTS.md` and the runbook, validate specs and archive the change after checks pass.
      A GitHub manual dispatch interface is optional follow-up work; `ops/deploy.sh` remains the
      emergency manual path.

The second release and local recovery results are recorded in `docs/ci-cd/deployment.md`
§8d and `openspec/changes/ops-013-release-verification/tasks.md`. Item 7.3 stays open
until the separately approved archive step.

## Definition of Done

- [x] After a successful CI run on `master`, the exact verified image is published and deployed
      automatically; pull requests and failed CI runs deploy nothing.
- [x] The VPS does not build the application; production secrets never reach GHCR or GitHub logs.
- [x] Smoke confirms readiness and the external API; a release failure is visible in Actions.
- [x] Application rollback, the migration policy, reruns and recovery after an interruption are
      verified.
- [x] Serialisation, SSH restrictions, host key and retention are verified.
- [x] The runbook is current; manual emergency recovery is available.
- [x] Every successful release reports build, publication, VPS pull and push-to-verified-prod
      durations with SHA and digest; failures report completed stage timings and their cause.

## Release timing convention

Collect these measurements for the first manual release and every later real release, in seconds.
The manual cutover records evidence in the change and runbook; later automatic releases use the
workflow summary as the per-release record; include UTC timestamps, SHA, digest,
result and whether the image pull reused cached layers. Measure build and publication stages
on GitHub, the actual `docker pull` on the VPS, and production completion after the external
HTTPS smoke test passes. The end-to-end start is the triggering `master` push CI run's GitHub
`created_at`; this is the earliest durable workflow timestamp, a close proxy for the push time
rather than an exact Git ref-update timestamp. The manual interval includes operator wait and is not an automatic delivery baseline. A failed release has no successful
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

Current paths: `.github/workflows/release.yml`, `ops/deploy.sh`, `compose.prod.yml`,
`docs/ci-cd/deployment.md` and `AGENTS.md`. A separate rollback command is optional future work. Keep this backlog in `docs/ci-cd/auto-deploy-backlog.md`, not in
the OpenSpec archive.

The `ops-007` design settled GHCR visibility, acceptable downtime, SSH direction, migration
strategy and environment separation. `ops-008` implements the publisher and its local checks;
`ops-009` audited the first live publish and visibility. The completed changes have
recorded their actual verification evidence; the Change 7 estimate remains provisional
until archive.
