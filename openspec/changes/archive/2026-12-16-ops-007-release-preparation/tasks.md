# Tasks

Nothing here touches production: the VPS is audited with read-only commands only.
The ADR decisions in `design.md` were ratified by the owner on 2026-12-15; the
remaining work is the audit and the CI/CD contract.

## 1. Infrastructure audit (repository + VPS)

- [x] 1.1 Repository: confirm and record in the conversation (the design Context
      already states them): `ci.yml` triggers, permissions, concurrency and pinned
      actions; `docker/Dockerfile` multi-stage non-root runtime; `.dockerignore`
      keeps `.env` out of the build context; `docker-compose.yml` publishes
      `127.0.0.1:8000` only with a readiness check; `ops/smoke-test.sh` exists and is
      the documented release gate; `tests/test_ci_workflow.py` still passes against
      the current `ci.yml`. Acceptance: no blocker found, or the blocker recorded.
- [x] 1.2 VPS (operator, read-only commands over SSH): `df -h /` and
      `docker system df` (free disk), `docker compose version`, the running image
      and container health, `ss -tlnp` unchanged, SSH posture still as recorded on
      `debt-003`. Acceptance: numbers recorded; anything that changed since
      2026-12-15 is written down.
- [x] 1.3 Correct the stale facts in `docs/ci-cd/auto-deploy-roadmap.md` §5:
      `ops-003` is Done (dev branch, separate password, dev-first migrations), and
      the audit numbers from task 1.2. Acceptance: §5 reads true as of today.

## 2. Release design (ADR)

- [x] 2.1 The decisions in `design.md` (D1–D8) match what the owner ratified on
      2026-12-15 — public GHCR, short downtime, forced command — and the roadmap's
      already-fixed rules (SHA/digest identity, expand/contract, conditional rollback,
      atomic release state). Acceptance: the owner confirms the ADR; no production
      change happens in this task.

## 3. CI/CD contract

- [x] 3.1 Spec delta: `continuous-integration`'s "The pipeline does not deploy"
      now distinguishes CI from CD and states the gate (success of the exact
      `master` push, its head SHA, never a pull request). Acceptance:
      `openspec validate ops-007-release-preparation --strict` passes.
- [x] 3.2 Tests: extend `tests/test_ci_workflow.py` so that every workflow beside
      `ci.yml` must (a) trigger on `workflow_run` and not on `pull_request`,
      (b) gate on the completed check run being a successful push to `master`,
      (c) check out that run's head SHA, (d) carry no application secrets
      (`DATABASE_URL`, `API_KEY`), and (e) use `secrets.` only inside a job that
      declares a GitHub `environment`. The tests hold vacuously today and bind
      `ops-008`'s `release.yml`. Acceptance: `uv run pytest` green locally against
      the disposable test database (or the CI run when local Docker is unavailable).
- [x] 3.3 `AGENTS.md`: the CI paragraph states that the check pipeline stays
      secret-free, read-only and non-deploying, that a future release workflow may
      deploy only a verified `master` commit through an Environment-scoped
      credential with no application secrets, and that the automation plan lives in
      `docs/ci-cd/auto-deploy-roadmap.md` and `docs/ci-cd/auto-deploy-backlog.md`.
      Acceptance: the paragraph contradicts neither the spec nor the roadmap.

## 4. Integration check

- [x] 4.1 `uv run ruff check .` is clean and the full suite passes (on the
      workstation against the disposable test PostgreSQL, or via the CI run of this
      change's pull request when local Docker is unavailable — record which).
      `git status` lists only this change's files.

## Workflow follow-up

- Per-stage commit approval from the user; the archive happens on this branch and
  precedes any merge (`docs/openspec-workflow.md` §6).
- After archiving, set the `ops-007-release-preparation` backlog row to `Done`.

## Verification (2026-12-16)

- Repository audit: `ci.yml` triggers push and pull request checks on `master`, uses
  `contents: read`, cancels superseded runs and pins both actions; the Dockerfile
  has separate builder/runtime stages and `USER app`; `.dockerignore` excludes `.env`;
  Compose binds `127.0.0.1:8000` and probes `/health/ready`; the deployment runbook
  names `ops/smoke-test.sh` as the release gate. The original CI contract tests passed
  (11 tests). No repository blocker was found.
- VPS audit (read-only SSH): `df -h /` showed 3.7 GB available on 9.4 GB (60% used);
  `docker system df` showed one 299.2 MB active image and 299.2 MB build cache;
  Compose was v5.8.1; `ai-researcher:0.1.0` was healthy on `127.0.0.1:8000`.
  `ss -tlnp` still showed 22, 80, 443, this service on loopback, and the other
  Node service on `*:8800`. `sshd -T` still showed root and password login enabled
  and no `AllowUsers` restriction. No change from the recorded `debt-003` posture.
- The owner-ratified D1–D8 decisions were compared with the roadmap; no additional
  decision or production change was needed.
- `openspec validate ops-007-release-preparation --strict`: valid.
- `uv run ruff check .`: passed.
- `TEST_DATABASE_URL=... uv run pytest -q`: 179 passed on disposable local PostgreSQL
  (one third-party Starlette deprecation warning). The future-workflow checks are
  intentionally vacuous until `ops-008` adds `release.yml`.
- `git diff --check`: passed. `git status --short` listed only `AGENTS.md`,
  `docs/ci-cd/auto-deploy-roadmap.md`, this tasks file, and
  `tests/test_ci_workflow.py`.
