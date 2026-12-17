# Tasks

## 1. Verified release candidate

- [x] 1.1 Identify a successful `master` CI run after `ops-009` merged and its matching successful GHCR publish; verify the full SHA, immutable top-level digest, OCI source/revision labels, `linux/amd64` image and publication link with recorded run URLs or API output.
- [x] 1.2 Record the available GitHub build, registry push and publication-job durations for that candidate; verify each number against the run output or job-step timestamps and mark inaccessible counters unavailable.

## 2. First production cutover

- [x] 2.1 Update the VPS checkout to the verified `master` SHA and inspect disk space, current container image ID, release state and production Alembic revision against the candidate head; verify the old image remains available and either the schema is unchanged or dev-first compatibility evidence and a data recovery path exist before any switch.
- [ ] 2.2 Invoke the existing `ops/deploy.sh` with the verified top-level digest once; verify a zero exit status, a matching running container image, healthy container/readiness state and a passing bounded external HTTPS release smoke result. If it fails, record the failure and follow the existing recovery procedure rather than marking this task complete.

## 3. Baseline and handoff

- [ ] 3.1 Record the live VPS pull seconds, cached/downloaded result, final digest, prior image ID, migration outcome and smoke completion time from release state, logs and direct inspection; verify the evidence agrees with the running container and excludes secrets. Label any CI-to-smoke interval as operator-driven rather than automatic deployment latency.
- [ ] 3.2 Update `docs/ci-cd/deployment.md` with the observed first cutover, reproducible identity checks and measured baseline; verify the runbook matches the commands used and the recorded OpenSpec verification notes.

## Workflow follow-up

- After all tracked tasks pass, validate and archive this change on its branch under `docs/openspec-workflow.md` and the required commit approvals.
- Plan restricted GitHub SSH access and the automatic deployment trigger as a separate `ops-011` change. Keep an intentional production rollback drill and the extended disposable failure matrix in later verification work.

## Verification — stage 1 (2026-12-17)

- Candidate commit: `be298cbec02b07304b4ba51a91d533d13e066aaf`, the `master` merge commit for `ops-009` (PR #18). Its parent `c6e9de90b8406454c1721e12246b15d76f30f43d` published the older image; the selected commit contains the no-migration-on-start `docker/entrypoint.sh`.
- [CI push run 49906812996](https://github.com/abr-ya/ai-researcher-py/actions/runs/49906812996): `master`, exact candidate SHA, completed successfully at `2026-12-16T21:16:38Z`. [Publish image run 49906955102](https://github.com/abr-ya/ai-researcher-py/actions/runs/49906955102): `workflow_run`, same SHA and branch, completed successfully at `2026-12-16T21:17:15Z`. The publisher's `workflow_run` gate requires a successful `master` push CI run and checks out its exact SHA.
- `docker buildx imagetools inspect ghcr.io/abr-ya/ai-researcher-py:be298cbec02b07304b4ba51a91d533d13e066aaf` returned top-level OCI index digest `sha256:5e8edf49736aaab614cdaac4a382a5a72a431a0365e82ad7b79cd18a9b06350c`. This is the release reference: `ghcr.io/abr-ya/ai-researcher-py@sha256:5e8edf49736aaab614cdaac4a382a5a72a431a0365e82ad7b79cd18a9b06350c`. The index contains a `linux/amd64` child manifest `sha256:6c724c364c6e3f4813438e15aac328398091c67a8fc1a30a81200a3f49085e45` and a separate `unknown/unknown` attestation manifest. Inspection of the child image configuration returned `org.opencontainers.image.revision=be298cbec02b07304b4ba51a91d533d13e066aaf` and `org.opencontainers.image.source=https://github.com/abr-ya/ai-researcher-py`.
- [Publication job 153809280966](https://github.com/abr-ya/ai-researcher-py/actions/runs/49906955102/job/153809280966) completed successfully. GitHub's public jobs API reports `Build candidate` `21:16:54–21:17:06Z` (**12 s**), `Publish image` `21:17:07–21:17:11Z` (**4 s**), and job `21:16:50–21:17:14Z` (**24 s**). These are second-resolution step/job wall times, not the workflow's internal monotonic counters. The exact build, registry-push and publication-job counters in the run summary/log are unavailable through the unauthenticated public API (job logs returned HTTP 403); the run itself lasted `21:16:42–21:17:15Z` (**33 s**, including scheduling and report completion).
- Stage 1 is read-only against GitHub and GHCR. Production cutover and VPS preflight remain open tasks.

## Verification — stage 2 (2026-12-17)

- Connected to `deploy@31.187.73.201` with the existing Linux Mint SSH key. Before updating, `/opt/ai-researcher` was a clean `master` checkout at `4d0a3f48ce8f03bc57c27ceb0957b533da9dba7e`. `git fetch --prune origin` advanced `origin/master` to the verified candidate `be298cbec02b07304b4ba51a91d533d13e066aaf`; `git pull --ff-only` moved the VPS checkout to that exact SHA. A repeat `git rev-parse HEAD` and `git status --short --branch` confirmed `be298cbec02b07304b4ba51a91d533d13e066aaf` and a clean `master...origin/master`.
- `df -Pm / /var/lib/docker` reported **3,591 MiB available** on their shared filesystem, above the deploy script's default 800 MiB minimum. The existing Compose container `8f4221d4d059` continued to serve `ai-researcher:0.1.0` as `healthy` after the checkout update. Both its running image ID and the retained local `ai-researcher:0.1.0` image ID are `sha256:df2bb18560526943903959eac8536b2b5fbe4a6d1c0e7beaed4e816a36366358`.
- `/opt/ai-researcher/.deploy/release-state.json` does not yet exist, as expected before the first digest release; the script will adopt the running source-built image. The source-built `docker-compose.yml` and server `.env` remain present (`.env` mode 600) for the documented recovery route. No secret contents were read or recorded.
- `docker exec 8f4221d4d059 alembic current` reported production revision `20261210_0001 (head)`. The candidate checkout's sole migration declares `revision = "20261210_0001"`; `git diff --name-only 4d0a3f48ce8f03bc57c27ceb0957b533da9dba7e HEAD -- migrations` returned no changed files. The schema is unchanged, so no migration or dev compatibility exception is needed for this cutover.
- No image pull, migration, Compose switch or smoke test was run in stage 2. The production container remains on the source-built image pending stage 3.
