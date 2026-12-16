# Tasks

## 1. First GHCR image gate

- [ ] 1.1 Verify the first `master` publish against its successful CI run, full SHA tag, OCI source/revision labels, architecture, non-root user, image contents and immutable top-level digest; record the commands and results in the change verification notes.
- [ ] 1.2 Capture the GitHub run summary's build, push and job seconds, uncompressed bytes and cache count; verify failed or skipped stages cannot report a published result; record the exact values and summary link in the change verification notes.
- [ ] 1.3 Confirm anonymous GHCR access and pull the first image by digest on the VPS without starting it; verify the running container image ID and `/health/ready` are unchanged, and record pull seconds and disk space before/after.

## 2. Image startup and production Compose

- [ ] 2.1 Add `compose.prod.yml` with a required digest image and the existing runtime settings, loopback port, healthcheck, restart policy and external database; verify `docker compose config` resolves correctly and contains no `build` service.
- [ ] 2.2 Move Alembic out of `docker/entrypoint.sh` and provide a one-off migration command from the new image; verify with disposable PostgreSQL that startup/restart does not rerun migrations and a controlled migration reaches head once.
- [ ] 2.3 Update `docs/ci-cd/deployment.md` and `AGENTS.md` for the local build path, production digest path, dev-first migration check and first-release fallback; verify the documented Compose and migration commands against a disposable environment.

## 3. Guarded manual deploy

- [ ] 3.1 Implement `ops/deploy.sh` digest validation, exclusive host lock and disk preflight; verify tests reject tags, other repositories, malformed digests, concurrent calls and insufficient space before any service change.
- [ ] 3.2 Implement atomic release state, current-container reconciliation, interrupted-run handling and an idempotent same-digest result; verify disposable tests cover state mismatch, interruption and retry without an unnecessary restart.
- [ ] 3.3 Add the measured GHCR pull and controlled one-off migration before `compose up --no-build`; verify disposable tests distinguish cached/downloaded pulls, report digest/seconds/result, and leave the old service running on pull or migration failure.
- [ ] 3.4 Document operator invocation, state location, lock behavior, pull report and recovery steps in `docs/ci-cd/deployment.md`; verify the examples match script usage and expose no secrets.

## 4. Verification, rollback and retention

- [ ] 4.1 Add bounded readiness and external HTTPS smoke checks to the deploy path; verify disposable tests record success only after both pass and return a failed result on timeout.
- [ ] 4.2 Implement conditional rollback to the previous compatible image, including the first transition from `ai-researcher:0.1.0`; verify disposable tests preserve the attempted release failure, separately record rollback failure and refuse automatic rollback when schema compatibility is unknown.
- [ ] 4.3 Retain current and previous working images and clean only unused images owned by this project; verify a disposable Docker test keeps rollback images and unrelated service images.
- [ ] 4.4 Document bounded smoke, rollback compatibility evidence, no database downgrade, first-transition recovery and image retention in `docs/ci-cd/deployment.md`; verify the runbook against the disposable failure scenarios.
- [ ] 4.5 Run the relevant Ruff, pytest, Compose and disposable integration checks; record commands and results in this file before requesting archive.

## Workflow follow-up

- Archive this change on its branch after all tracked tasks pass, following `docs/openspec-workflow.md` and the required commit approvals.
- After the branch merges, begin `ops-010` with the first live digest deployment, measured VPS pull, external smoke, rollback and redeploy before adding automatic deployment.
