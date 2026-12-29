# Proposal

## Why

The `checks` job fails before its first step when GitHub Actions cannot pull its PostgreSQL service image from ECR Public (`toomanyrequests: Data limit exceeded`). Two short runner-managed retries have repeated the failure, leaving code checks unavailable even though the application and tests have not run.

## What Changes

- Start the disposable CI PostgreSQL container in a workflow step so the image pull can use a bounded fallback to the official Docker Hub image when ECR Public is unavailable.
- Keep the existing database version, credentials, local port, health gate and `TEST_DATABASE_URL` isolation; fail clearly if neither registry or the database is available.
- Add offline verification for registry fallback and the CI workflow contract.
- This change affects the `ci` layer only. Application behavior, production database and deployment workflows are out of scope.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `continuous-integration`: make the disposable PostgreSQL requirement resilient to a primary image-registry failure while retaining a secret-free, isolated test database.

## Impact

`.github/workflows/ci.yml`, a small CI PostgreSQL startup helper, focused offline tests, and `openspec/specs/continuous-integration/spec.md` after archive. No new dependency or credential is required.
