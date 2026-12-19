# Automatic Deployment — Roadmap

Version 0.2 · planned 2026-12-16 · completed 2026-12-19 · language: English (per `AGENTS.md` §10)

**Status:** All seven stages are complete. See the
[completion report](../reports/automatic-deployment-completion-2026-12-19.md) for release
measurements, recovery checks and remaining limits; use [deployment.md](deployment.md) for
current operating commands. Section 5 preserves the 2026-12-16 pre-implementation inventory.

## 1. Goal

Deliver a verified build of the backend to production automatically after a merge to the main
branch. GitHub Actions builds the Docker image, publishes it to GHCR, and GitHub triggers the
VPS update over SSH. The server does not build the application.

The approach applies to FastAPI, NestJS and other containerised services; branch names, test
commands, migrations and health endpoints are adapted per project.

## 2. Architecture

```mermaid
flowchart TD
  A[Merge to main branch] --> B[CI checks]
  B --> C[Build Docker image]
  C --> D[Publish to GHCR]
  D --> E[SSH deploy trigger]
  E --> F[VPS: pull exact digest]
  F --> G[Controlled migrations and Compose up]
  G --> H{Smoke test}
  H -->|Pass| I[Record successful release]
  H -->|Fail| J[Rollback if DB compatible]
```

GitHub passes the image identifier, not the archive itself. The VPS pulls the image from the
registry. CI receives no application secrets; CD receives only the credentials it needs. The
production `.env` stays on the server.

## 3. Universal stages

| Stage | Result | Typical work |
|---|---|---|
| 1. Preparation | Agreed release contract | Audit of CI, Docker, resources, secrets, migrations, health checks |
| 2. Build & Registry | Audited publishing workflow | Build of the verified SHA, publish, digest, local image check |
| 3. Server Deployment | First GHCR image and manual deployment | First publish check, Compose image, deploy script, lock, smoke, rollback, retention |
| 4. First Live Release | Verified manual cutover | Exact digest, preflight, HTTPS smoke and pull baseline |
| 5. CD Automation | Automatic release path ready before merge | SSH, host key, restricted rights, GitHub environment, workflow and disposable checks |
| 6. First Automatic Release | Verified live automatic cutover | Exact SHA/digest, HTTPS smoke and automatic timing baseline |
| 7. Verification | Verified operational process | Repeated release, recovery scenarios and documentation |

## 4. Rules

- CI on a pull request never deploys; a release is allowed only for a verified commit of the
  main branch. With a separate workflow, tie a successful CI run to the exact SHA explicitly
  (`workflow_run` with `event = push`, `branch = master`, `conclusion = success`, checkout of
  `head_sha`). Never deploy code from an unverified pull request.
- **Agreed rule for this repository (2026-12-15):** the check pipeline (`.github/workflows/ci.yml`)
  stays secret-free and read-only; a separate release/CD workflow may run automatically after a
  successful build of a verified `master` commit, using only credentials scoped to a protected
  GitHub Environment and the deploy account — never application secrets. Pull requests and the
  build job never receive the deploy credential. The normative `continuous-integration` spec,
  `tests/test_ci_workflow.py` and `AGENTS.md` are updated in the preparation change to distinguish
  CI from CD.
- The image is tagged with the SHA; deployment runs an immutable digest. `latest` is never the
  source of truth.
- Public GHCR allows anonymous pulls; private GHCR requires a separate read-only credential on
  the VPS. Image visibility is agreed separately, and a public image contains no private data.
- Use minimal `GITHUB_TOKEN` permissions, a protected main branch, a verified SSH host key, a
  dedicated key and a restricted server entrypoint. The Docker group is equivalent to root
  access: do not treat it as a security boundary.
- Serialise releases on GitHub and on the VPS; reject stale automatic releases and do not
  interrupt an active deployment. Manual rollback is a separate operation.
- Check free disk space before pulling; keep the current and the previous working digest; never
  remove images of other services.
- Run migrations once in a controlled way; prefer a backward-compatible schema (expand/contract).
  Never downgrade the database automatically; on incompatibility stop and recover manually.
- A smoke test must be time-bounded and check readiness and the external HTTPS API. Never write
  secrets to logs, and never call a release successful before it passes.
- Store release state atomically on disk; support recovery after an interrupted SSH session or a
  reboot. A failed new release remains a failed workflow even if rollback succeeds.
- Time each real release: GitHub image build and registry publication, VPS image pull, and the
  interval from the triggering `master` push CI run's GitHub `created_at` to completion of the
  external HTTPS smoke gate. Report seconds, UTC timestamps, SHA, digest, result and cache reuse
  in the release run summary. The CI run timestamp is a proxy for the push time, not the exact
  Git ref-update instant. Record the first successful release as the baseline, compare later
  releases, and investigate sustained regressions. Choose alert thresholds from observed runs.
  These measurements track release delivery; an external uptime check would be a separate
  measure of API health between releases.

## 5. This repository — planning baseline (2026-12-16)

The following inventory was verified on 2026-12-16 before implementation; it is a dated
baseline, not a description of the current production release:

- the repository is public and uses `master`; CI (`.github/workflows/ci.yml`) runs Ruff and
  pytest against a `postgres:17-alpine` service container on every pull request and every push
  to `master`; `tests/test_ci_workflow.py` asserts that it carries no secret and does not deploy;
- at that time, the release was manual: `git pull --ff-only` → `docker compose up -d --build` →
  `docker builder prune -f` → `ops/smoke-test.sh` (see `docs/ci-cd/deployment.md`);
- the VPS runs Ubuntu 24.04.5 with 1 vCPU, 961 MiB RAM, a 2 GB swap file and a 9.4 GB disk
  (3.7 GB free; `df -h /`: 5.3 GB used, 60%), Docker Compose v5.8.1, host Nginx with a Let's Encrypt
  certificate for `31.187.73.201.sslip.io` (valid until 2027-03-13), the production `.env` on
  the host, and a checkout of `master` at `/opt/ai-researcher` through a read-only deploy key;
  the healthy `ai-researcher:0.1.0` container publishes port 8000 on loopback only;
- `docker system df` reports one active image (299.2 MB), one active container, no volumes,
  and 299.2 MB of build cache; `ss -tlnp` still shows Nginx on 80/443, SSH on 22,
  this service on `127.0.0.1:8000`, and another project's Node service on `*:8800`;
  `sshd -T` still reports `PermitRootLogin yes`, `PasswordAuthentication yes`, and no
  `AllowUsers` restriction, so `debt-003` remains open;
- at that time, the image was built on the VPS in about 61 s, and the build cache was pruned after
  each release;
- the public endpoint is `https://31.187.73.201.sslip.io`; the release gate is
  `ops/smoke-test.sh` (15 checks; `--full` adds a restart check and the certificate renewal dry
  run);
- `debt-001` (bounded database calls: `SET LOCAL statement_timeout` and pool timeout) is Done
  and archived on 2026-12-15; `ops-003` (environment separation) is Done: development uses
  the Neon `dev` branch with a separate password and migrations are verified there before
  production; `debt-003` (shared-host SSH and firewall policy) is open.

| Stage | Tasks | Estimate |
|---|---:|---:|
| Preparation | 3 | 1–1.5 h |
| Build & Registry | 4 | 1.5–2 h |
| Server Deployment | 6 | 2.5–3.5 h |
| First Live Release | 3 | 1–2 h plus operator window |
| CD Automation | 4 | 4–6 h |
| First Automatic Release | 2 | 1–2 h plus operator window |
| Verification | 3 | 2–3.5 h |
| Total | 25 | 13–20.5 h plus operator windows |

The estimate is approximate and excludes waiting on external services and complex database
recovery. Extra effort is likely when configuring SSH rights or changing the current migrations.

Agreed direction for this project: public GHCR after checking the image contents; short
downtime accepted; a separate `release.yml` while `ci.yml` stays secret-free; one VPS with no
new services. `ops-003` has separated the dev/prod Neon databases, the test suite uses isolated
PostgreSQL, and `debt-001` has bounded database calls. The CI/CD rule was recorded in the preparation change. `ops-008` instrumented GitHub
build and publication timing; `ops-009` verified the first GHCR publish; `ops-010`
performed the first manual digest release and measured the VPS pull; `ops-011` added
automatic push-to-smoke timing and tested the restricted path before merge; `ops-012`
verified the first live automatic release; `ops-013` checked repeatability and recovery.
The completed results are linked from the report above.

## 6. Working with OpenSpec

The roadmap and the backlog are long-lived documents outside OpenSpec changes. Each change has
`proposal.md`, `design.md`, `tasks.md` and the required delta specs. After implementation come
verification, validation and archiving according to the repository's OpenSpec process. Each
change builds on the completed result of the previous one.

Placement: `docs/ci-cd/auto-deploy-roadmap.md` and `docs/ci-cd/auto-deploy-backlog.md`; links
are in `README.md` and `AGENTS.md` without duplicating their content.

## 7. Boundaries

Out of scope: Kubernetes, blue-green, zero-downtime, a separate registry server, automatic
database downgrade, Watchtower, full monitoring. They can be added as separate changes.
