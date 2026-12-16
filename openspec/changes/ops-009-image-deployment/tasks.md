# Tasks

## 1. First GHCR image gate

- [x] 1.1 Verify the first `master` publish against its successful CI run, full SHA tag, OCI source/revision labels, architecture, non-root user, image contents and immutable top-level digest; record the commands and results in the change verification notes.
- [x] 1.2 Record available GitHub job-step build, push and job durations and inspected uncompressed bytes; mark inaccessible summary counters and cache count unavailable rather than infer them; verify failed or skipped stages cannot report a published result and record evidence in the change verification notes.
- [x] 1.3 Confirm anonymous GHCR access and pull the first image by digest on the VPS without starting it; verify the running container image ID and `/health/ready` are unchanged, and record disk space before/after. Time the first live VPS pull in `ops-010`.

## 2. Image startup and production Compose

- [x] 2.1 Add `compose.prod.yml` with a required digest image and the existing runtime settings, loopback port, healthcheck, restart policy and external database; verify `docker compose config` resolves correctly and contains no `build` service.
- [x] 2.2 Move Alembic out of `docker/entrypoint.sh` and provide a one-off migration command from the new image; verify with disposable PostgreSQL that startup/restart does not rerun migrations and a controlled migration reaches head once.
- [x] 2.3 Update `docs/ci-cd/deployment.md` and `AGENTS.md` for the local build path, production digest path, dev-first migration check and first-release fallback; verify the documented Compose and migration commands against a disposable environment.

## 3. Guarded manual deploy

- [x] 3.1 Implement `ops/deploy.sh` digest validation, exclusive host lock and disk preflight; verify focused tests reject tags, other repositories, malformed digests, concurrent calls and insufficient space before any service change.
- [x] 3.2 Implement atomic release state, current-container reconciliation, interrupted-run handling and an idempotent same-digest result; verify focused tests cover state mismatch, interruption and retry without an unnecessary restart.
- [x] 3.3 Add the measured GHCR pull and controlled one-off migration before `compose up --no-build`; verify focused tests distinguish cached/downloaded pulls, report digest/seconds/result, skip `upgrade head` when already at head, leave the old service running on pull failure, and do not pull or migrate when resuming an already-switched release. Verify migration failure against disposable PostgreSQL in the core gate.
- [x] 3.4 Document operator invocation, state location, lock behavior, pull report and recovery steps in `docs/ci-cd/deployment.md`; verify the examples match script usage and expose no secrets.

## 4. Verification, rollback and retention

- [x] 4.1 Add bounded readiness and external HTTPS smoke checks to the deploy path; verify the disposable core gate records success only after both pass and a failed result on readiness or HTTPS failure; cover the other failure mode with focused tests.
- [x] 4.2 Implement conditional rollback to the previous compatible image, including the first transition from `ai-researcher:0.1.0`; verify the disposable core gate restores it after a same-schema failure and preserves the attempted release failure. Verify refusal without compatibility proof and separate rollback-failure reporting with focused tests.
- [x] 4.3 Retain current and previous working images and clean only unused images owned by this project; verify the disposable core gate keeps rollback images and unrelated service images.
- [x] 4.4 Document bounded smoke, rollback compatibility evidence, no database downgrade, first-transition recovery and image retention in `docs/ci-cd/deployment.md`; verify the runbook against the disposable failure scenarios.
- [x] 4.5 Run the short disposable core gate to green: same-schema release, migration failure without replacing the old service, compatible rollback after readiness or HTTPS failure with the attempted release still marked failed, and safe image retention. Run focused Ruff, pytest and Compose checks; record each command and result here. Track the extended fault-injection and chained-release matrix in `ops-011-release-verification`.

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

### 1.2 Run timings and the failure-report contract (2026-12-16, closed by user decision)

- GitHub REST API (`/actions/runs/49741073141/jobs`): job `publish` succeeded in **39 s**
  (07:09:01→07:09:40 UTC); `Build candidate` step **27 s**; `Publish image` (push) step **4 s**.
- Uncompressed image size 70 854 248 bytes, measured with the same
  `docker image inspect --format '{{.Size}}'` the workflow reports.
- The step summary page requires sign-in, so its internally measured seconds and cached-step
  count are unavailable anonymously. **The API step timestamps above are the historical
  timing evidence** (user decision, 2026-12-16); they are not the summary's counters or a
  cache-count measurement. Per-release measurements begin with the first live release in `ops-010`.
- "Failed or skipped stages cannot report a published result" verified from
  `release.yml`: `Report publication` runs `if: always()` but prints `Result: published` only
  when `PUBLISH_OUTCOME = success` **and** the digest output is set; the digest output is set
  only after a successful push and a `^…@sha256:[0-9a-f]{64}$` check; when the job-level gate
  (`workflow_run` conclusion/event/branch) is false no report runs at all.

### 1.3 VPS digest pull, read-only (2026-12-16, SSH authorized by the user)

- Read-only SSH to `deploy@31.187.73.201`, nothing started, stopped or changed beyond the
  image download itself.
- Running service unchanged throughout: `ai-researcher-api-1` on `ai-researcher:0.1.0`,
  container image ID `sha256:df2bb18560526943903959eac8536b2b5fbe4a6d1c0e7beaed4e816a36366358`,
  `docker inspect` health `healthy`, `/health/ready` → `{"status":"ready","database":"connected"}`.
- Anonymous `docker pull ghcr.io/abr-ya/ai-researcher-py@sha256:4840803de120…44ed` on the VPS
  succeeded ("Downloaded newer image"); the pulled image ID equals the recorded top-level
  digest, and the running container still uses its own `sha256:df2bb…` image — the digest pull
  does not touch a running container.
- Disk: 3.7 GB free before → 3.6 GB free after (~100 MB for the ~70 MB image plus layers),
  `/dev/vda1` 60% → 61% used.
- The fresh-download pull seconds were not timed in this read-only pass; `ops/deploy.sh`
  measures and records them itself in `deploy-log.jsonl` at the first live release (`ops-010`).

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

### 2.3/3.4/4.4 Documentation verified against the implementation (2026-12-16)

- Every command and default quoted in `docs/ci-cd/deployment.md` §5/§8/§8a/§10/§11 was
  cross-checked against `ops/deploy.sh` and `compose.prod.yml`: the one-off migration
  command matches the script's `run --rm --no-deps -T api alembic upgrade head`
  (the earlier draft omitted `--no-deps -T` and was corrected), `DEPLOY_MIN_FREE_MB`
  default 800 matches, `--no-build` appears in every `up`, and no example names a
  secret — the release environment comes from the checkout's `.env`, never from an
  argument or the log.
- §12 "build cache is pruned on every release" was stale for a digest release (the
  script never builds and never prunes; the retention section forbids builder
  pruning) — reworded: releases add no build cache, only the emergency route builds.
- `README.md` fixed the same two stale spots: the entrypoint-migrates sentence
  (~"applies the Alembic migrations before the server starts") and the release
  snippet `docker compose up -d --build`, which now points at
  `ops/deploy.sh 'ghcr.io/…@sha256:<digest>'`; the deployment-shape sentence names
  the digest twin `compose.prod.yml`.
- `AGENTS.md` §8 (entrypoint does not migrate; `compose.prod.yml` twin) and §11
  (the release procedure paragraph and the `ops/deploy.sh` bullet) were re-read
  against the script and the runbook; no disagreement remained.

### Stage 1 focused verification (2026-12-16)

- `TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test' uv run pytest -q tests/test_deploy_behavior.py tests/test_deploy_script.py` — **19 passed**. The behavior tests replace Docker/Compose with local fakes and do not connect to Neon or PostgreSQL. They cover the first source-built transition, same-revision skip, proven schema change, migration failure and resume without pull or migration.
- `uv run ruff check tests/test_deploy_behavior.py tests/test_deploy_script.py` — passed; `bash -n ops/deploy.sh` — passed; `openspec validate ops-009-image-deployment --strict` — passed; `git diff --check` — passed.
- The disposable Docker integration matrix has not yet been rerun. Tasks 3.3 and 4.2 remain open until that check passes.

### Short core gate and final verification (2026-12-16)

- `ops/tests/deploy-check.sh --core` — **20 passed, 0 failed** after the
  release script and runbook corrections. Disposable Docker, PostgreSQL, local
  registry and TLS proxy exercised same-schema release without a second upgrade,
  migration failure leaving the old service and revision intact, readiness failure
  with compatible rollback and a preserved failed-release result, and retention
  of current, previous and unrelated images. The first attempt exposed two harness
  defects (nested state lookup and a timeout shared by failure and rollback); both
  were fixed before this green run. A later retry initially conflicted with the
  separate pytest database on port 5433; it passed after that disposable container
  was stopped.
- Focused behavioral tests cover invalid refs (including a repository-name lookalike),
  lock, disk, state mismatch, interruption resume, idempotency, pull failure and
  cached result, source-built rollback, compatibility refusal, external smoke failure
  and separate rollback-failure reporting. The extended multi-image fault matrix
  remains for `ops-011-release-verification`; it was not run to close `ops-009`.
- `TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test' uv run pytest -q --tb=short`
  — **225 passed**, one dependency deprecation warning, against the disposable
  PostgreSQL of `docker/compose.test.yml`.
- `uv run ruff check .`, `bash -n ops/deploy.sh ops/smoke-test.sh
  ops/tests/deploy-check.sh`, `docker compose -p ai-researcher -f
  compose.prod.yml config --quiet` with dummy required environment, and
  `openspec validate ops-009-image-deployment --strict` — passed.
- The runbook's production commands were compared with the core gate's real
  Compose migration and switch. Its manual rollback sequence was corrected so the
  script updates Compose and release state together. No production service or Neon
  branch was changed; the candidate introduces no new migration revision, so the
  next dev-branch migration proof is required when one is introduced.
