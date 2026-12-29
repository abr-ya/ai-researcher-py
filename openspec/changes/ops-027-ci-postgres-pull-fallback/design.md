# Design

## Context

The current `checks` job declares PostgreSQL in `jobs.checks.services`. GitHub Actions pulls this image before any workflow step, so a scripted delay or alternate source inside `steps` cannot recover a failed service-image pull. The test suite connects to loopback port 5433 and refuses to start without `TEST_DATABASE_URL`.

## Goals / Non-Goals

**Goals:** Keep the existing isolated PostgreSQL test contract while recovering automatically from a registry pull failure and making readiness a clear test prerequisite.

**Non-Goals:** Changing the local Docker Compose image, adding registry credentials, changing production deployment, or suppressing genuine test failures.

## Decisions

1. Replace the `services.postgres` declaration with a shell setup step before dependency install and tests. The step calls a small repository script so registry choice and readiness can be tested offline. Keeping `services` would leave the failure before the first script runs.
2. Try the current ECR Public image, then the official Docker Hub `postgres:17-alpine` image with a small bounded retry and backoff. The fallback covers the reported ECR data-limit failure. A private mirror would require new publication and access management, which is outside this hotfix.
3. Start one `--rm` container on `127.0.0.1:5433:5432` with the existing disposable credentials and Docker health check. Poll health for a bounded period, fail on an unhealthy or exited container, and remove it in an `always()` cleanup step. Retain the current `TEST_DATABASE_URL` only on the test step.

## Risks / Trade-offs

- Both public registries can be throttled simultaneously → bounded failure remains visible; a maintained project mirror can be considered separately if this recurs.
- A mutable `17-alpine` tag could differ briefly between registries → both sources use the official PostgreSQL variant already expected by the local suite; pinning an image digest is a separate version-management decision.
- Moving away from GitHub-managed services adds a startup script → focused offline tests cover ECR failure, fallback, total failure and readiness.

## Migration Plan

Merge the CI-only workflow change after its pull request checks pass. Roll back by restoring the prior service declaration if the new step fails unexpectedly; this changes no application or database state.
