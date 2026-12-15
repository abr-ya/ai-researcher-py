# Tasks

Nothing here touches production: the VPS is audited with read-only commands only.
The ADR decisions in `design.md` were ratified by the owner on 2026-12-15; the
remaining work is the audit and the CI/CD contract.

## 1. Infrastructure audit (repository + VPS)

- [ ] 1.1 Repository: confirm and record in the conversation (the design Context
      already states them): `ci.yml` triggers, permissions, concurrency and pinned
      actions; `docker/Dockerfile` multi-stage non-root runtime; `.dockerignore`
      keeps `.env` out of the build context; `docker-compose.yml` publishes
      `127.0.0.1:8000` only with a readiness check; `ops/smoke-test.sh` exists and is
      the documented release gate; `tests/test_ci_workflow.py` still passes against
      the current `ci.yml`. Acceptance: no blocker found, or the blocker recorded.
- [ ] 1.2 VPS (operator, read-only commands over SSH): `df -h /` and
      `docker system df` (free disk), `docker compose version`, the running image
      and container health, `ss -tlnp` unchanged, SSH posture still as recorded on
      `debt-003`. Acceptance: numbers recorded; anything that changed since
      2026-12-15 is written down.
- [ ] 1.3 Correct the stale facts in `docs/ci-cd/auto-deploy-roadmap.md` §5:
      `ops-003` is Done (dev branch, separate password, dev-first migrations), and
      the audit numbers from task 1.2. Acceptance: §5 reads true as of today.

## 2. Release design (ADR)

- [ ] 2.1 The decisions in `design.md` (D1–D8) match what the owner ratified on
      2026-12-15 — public GHCR, short downtime, forced command — and the roadmap's
      already-fixed rules (SHA/digest identity, expand/contract, conditional rollback,
      atomic release state). Acceptance: the owner confirms the ADR; no production
      change happens in this task.

## 3. CI/CD contract

- [ ] 3.1 Spec delta: `continuous-integration`'s "The pipeline does not deploy"
      now distinguishes CI from CD and states the gate (success of the exact
      `master` push, its head SHA, never a pull request). Acceptance:
      `openspec validate ops-007-release-preparation --strict` passes.
- [ ] 3.2 Tests: extend `tests/test_ci_workflow.py` so that every workflow beside
      `ci.yml` must (a) trigger on `workflow_run` and not on `pull_request`,
      (b) gate on the completed check run being a successful push to `master`,
      (c) check out that run's head SHA, (d) carry no application secrets
      (`DATABASE_URL`, `API_KEY`), and (e) use `secrets.` only inside a job that
      declares a GitHub `environment`. The tests hold vacuously today and bind
      `ops-008`'s `release.yml`. Acceptance: `uv run pytest` green locally against
      the disposable test database (or the CI run when local Docker is unavailable).
- [ ] 3.3 `AGENTS.md`: the CI paragraph states that the check pipeline stays
      secret-free, read-only and non-deploying, that a future release workflow may
      deploy only a verified `master` commit through an Environment-scoped
      credential with no application secrets, and that the automation plan lives in
      `docs/ci-cd/auto-deploy-roadmap.md` and `docs/ci-cd/auto-deploy-backlog.md`.
      Acceptance: the paragraph contradicts neither the spec nor the roadmap.

## 4. Integration check

- [ ] 4.1 `uv run ruff check .` is clean and the full suite passes (on the
      workstation against the disposable test PostgreSQL, or via the CI run of this
      change's pull request when local Docker is unavailable — record which).
      `git status` lists only this change's files.

## Workflow follow-up

- Per-stage commit approval from the user; the archive happens on this branch and
  precedes any merge (`docs/openspec-workflow.md` §6).
- After archiving, set the `ops-007-release-preparation` backlog row to `Done`.
