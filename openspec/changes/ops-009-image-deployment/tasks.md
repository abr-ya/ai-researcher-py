# Tasks

## 1. First GHCR image gate

- [x] 1.1 Verify the first `master` publish against its successful CI run, full SHA tag, OCI source/revision labels, architecture, non-root user, image contents and immutable top-level digest; record the commands and results in the change verification notes.
- [ ] 1.2 Capture the GitHub run summary's build, push and job seconds, uncompressed bytes and cache count; verify failed or skipped stages cannot report a published result; record the exact values and summary link in the change verification notes.
- [ ] 1.3 Confirm anonymous GHCR access and pull the first image by digest on the VPS without starting it; verify the running container image ID and `/health/ready` are unchanged, and record pull seconds and disk space before/after.

## 2. Image startup and production Compose

- [x] 2.1 Add `compose.prod.yml` with a required digest image and the existing runtime settings, loopback port, healthcheck, restart policy and external database; verify `docker compose config` resolves correctly and contains no `build` service.
- [x] 2.2 Move Alembic out of `docker/entrypoint.sh` and provide a one-off migration command from the new image; verify with disposable PostgreSQL that startup/restart does not rerun migrations and a controlled migration reaches head once.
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

## Verification notes

### 1.1 First publish audit (2026-12-16)

- Successful `CI` push run for `c6e9de90b8406454c1721e12246b15d76f30f43d`:
  <https://github.com/abr-ya/ai-researcher-py/actions/runs/49740988923>; successful
  `Publish image` `workflow_run` for the same SHA:
  <https://github.com/abr-ya/ai-researcher-py/actions/runs/49741073141> (GitHub REST API, anonymous).
- `docker pull ghcr.io/abr-ya/ai-researcher-py:c6e9de90b8406454c1721e12246b15d76f30f43d`
  anonymously → top-level digest `sha256:4840803de120d5183baf6cf59b34dd06ec363adf0fe95e1ecb558863042e44ed`;
  `docker manifest inspect` shows an OCI index whose `linux/amd64` child is
  `sha256:3713932975af1e23178778aa10adcc13a0ab058c18ef80399741e858f38a0155` plus an attestation
  manifest — deployment records the top-level digest, never the child.
- `docker image inspect`: `linux/amd64`, `Config.User = app`, size 70 854 248 bytes,
  labels `org.opencontainers.image.revision=c6e9de9…` and
  `org.opencontainers.image.source=https://github.com/abr-ya/ai-researcher-py`.
- Contents checked read-only via `docker image save` + layer tar listing (no image execution,
  per session permission rules): 11 layers, none of `/app/.env`, `/app/.git`, `/app/tests`,
  `/app/docs`, `/app/openspec` present.

### 1.2 Run timings and the failure-report contract (partial, 2026-12-16)

- GitHub REST API (`/actions/runs/49741073141/jobs`): job `publish` succeeded in **39 s**
  (07:09:01→07:09:40 UTC); `Build candidate` step **27 s**; `Publish image` (push) step **4 s**.
- Uncompressed image size 70 854 248 bytes, measured with the same
  `docker image inspect --format '{{.Size}}'` the workflow reports.
- The step summary page requires sign-in, so the workflow's internally measured seconds and
  cached-step count are not readable anonymously; the API step timings above stand in until an
  authenticated look at the summary confirms them.
- "Failed or skipped stages cannot report a published result" verified from
  `release.yml`: `Report publication` runs `if: always()` but prints `Result: published` only
  when `PUBLISH_OUTCOME = success` **and** the digest output is set; the digest output is set
  only after a successful push and a `^…@sha256:[0-9a-f]{64}$` check; when the job-level gate
  (`workflow_run` conclusion/event/branch) is false no report runs at all.

### 2.1/2.2 Production Compose and the migration-free startup (2026-12-16)

- `docker compose -p <project> -f compose.prod.yml config --quiet` resolves; the resolved
  configuration contains no `build` key (`config | grep -c build` → 0). `--quiet` prints
  nothing, so no interpolated secret reaches the terminal.
- `ops/tests/entrypoint-migration-check.sh` (committed, disposable: own compose projects,
  `docker/compose.test.yml` PostgreSQL, port override, cleanup trap) — `ALL CHECKS PASSED`:
  a plain start serves `/health/ready` with no Alembic in the logs and no `alembic_version`
  table; the one-off `docker compose … run --rm api alembic upgrade head` reaches head
  `20261210_0001` once; a restart leaves the logs clean and the schema at head.
- `uv run ruff check .` clean; `uv run pytest` against the disposable PostgreSQL:
  **194 passed** (including the new `tests/test_production_compose.py` and the updated
  entrypoint contract in `tests/test_container_contract.py`).
