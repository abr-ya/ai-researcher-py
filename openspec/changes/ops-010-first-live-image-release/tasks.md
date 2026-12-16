# Tasks

## 1. Verified release candidate

- [ ] 1.1 Identify a successful `master` CI run after `ops-009` merged and its matching successful GHCR publish; verify the full SHA, immutable top-level digest, OCI source/revision labels, `linux/amd64` image and publication link with recorded run URLs or API output.
- [ ] 1.2 Record the available GitHub build, registry push and publication-job durations for that candidate; verify each number against the run output or job-step timestamps and mark inaccessible counters unavailable.

## 2. First production cutover

- [ ] 2.1 Update the VPS checkout to the verified `master` SHA and inspect disk space, current container image ID, release state and production Alembic revision against the candidate head; verify the old image remains available and either the schema is unchanged or dev-first compatibility evidence and a data recovery path exist before any switch.
- [ ] 2.2 Invoke the existing `ops/deploy.sh` with the verified top-level digest once; verify a zero exit status, a matching running container image, healthy container/readiness state and a passing bounded external HTTPS release smoke result. If it fails, record the failure and follow the existing recovery procedure rather than marking this task complete.

## 3. Baseline and handoff

- [ ] 3.1 Record the live VPS pull seconds, cached/downloaded result, final digest, prior image ID, migration outcome and smoke completion time from release state, logs and direct inspection; verify the evidence agrees with the running container and excludes secrets. Label any CI-to-smoke interval as operator-driven rather than automatic deployment latency.
- [ ] 3.2 Update `docs/ci-cd/deployment.md` with the observed first cutover, reproducible identity checks and measured baseline; verify the runbook matches the commands used and the recorded OpenSpec verification notes.

## Workflow follow-up

- After all tracked tasks pass, validate and archive this change on its branch under `docs/openspec-workflow.md` and the required commit approvals.
- Plan restricted GitHub SSH access and the automatic deployment trigger as a separate `ops-011` change. Keep an intentional production rollback drill and the extended disposable failure matrix in later verification work.
