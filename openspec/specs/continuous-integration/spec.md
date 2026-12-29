# continuous-integration Specification

## Purpose
Defines the pipeline that checks every change to the service, so that a broken dependency, a
lint error or a failing test is caught by the repository itself rather than by a developer or
a client, and so that the check never depends on — nor reaches — the production database.

## Requirements

### Requirement: The pipeline checks every change that can reach master

The repository SHALL run the pipeline on a push to `master` and on a pull request whose target
is `master`.

#### Scenario: A pull request is opened

- **WHEN** a developer opens or updates a pull request against `master`
- **THEN** the pipeline runs for the head commit of that pull request

#### Scenario: A change lands on master

- **WHEN** a commit reaches `master`
- **THEN** the pipeline runs for that commit

### Requirement: Dependencies come from the lockfile

The pipeline SHALL install the dependencies with `uv sync --locked`, so that the versions it
tests are the versions `uv.lock` records and a stale lockfile fails the run instead of being
resolved on the fly.

#### Scenario: The lockfile matches the project

- **WHEN** the pipeline runs on a commit whose `uv.lock` matches `pyproject.toml`
- **THEN** the install succeeds and the checks run against the locked versions

#### Scenario: The lockfile is stale

- **WHEN** the pipeline runs on a commit whose `pyproject.toml` needs a version missing from
  `uv.lock`
- **THEN** the install step fails and the run stops before the checks

### Requirement: The pipeline runs the code checks

The pipeline SHALL run `uv run ruff check .` as a step of its own, so that a style or error
finding fails the run with the linter output attached.

#### Scenario: The code carries a lint error

- **WHEN** a commit introduces a finding that Ruff reports
- **THEN** the run fails at the lint step and reports the finding

### Requirement: The suite runs against a disposable PostgreSQL

The pipeline SHALL run `uv run pytest` with `TEST_DATABASE_URL` pointing at a PostgreSQL
service container it starts for the run, and SHALL NOT provide `DATABASE_URL` or any
production connection string to the suite.

#### Scenario: The suite runs in the pipeline

- **WHEN** the pipeline reaches the test step
- **THEN** a PostgreSQL service is healthy, the suite migrates it through the Alembic chain
  and every test passes against it

#### Scenario: No test database is configured

- **WHEN** the test step runs without `TEST_DATABASE_URL`
- **THEN** the suite refuses to start, exactly as it does on a developer machine

### Requirement: The pipeline needs no secret and no write access

The pipeline SHALL run with a read-only token and SHALL NOT require a repository secret, an
API key or a database credential to pass.

#### Scenario: The pipeline runs on a fork pull request

- **WHEN** the pipeline runs for a pull request whose secrets are unavailable
- **THEN** every step still runs and the result reflects the code, not a missing secret

### Requirement: The pipeline does not deploy

The check pipeline SHALL NOT deploy the service or change any environment. Deployment
SHALL be a separate workflow, and that workflow SHALL start only after the check
pipeline has reported success for the exact commit being deployed. A workflow run for
a pull request SHALL NOT deploy anything.

#### Scenario: A commit reaches master

- **WHEN** the check pipeline runs for a commit on `master`
- **THEN** it checks the commit and stops, leaving every environment untouched

#### Scenario: A deployment workflow is added to the repository

- **WHEN** a workflow that deploys exists beside the check pipeline
- **THEN** it starts only from a completed check run whose event was a push to
  `master` and whose conclusion was success, and it deploys exactly the commit that
  run checked — the run's head SHA, nothing newer

#### Scenario: A pull request is checked

- **WHEN** the check pipeline runs for a pull request
- **THEN** no deployment workflow starts for that run

### Requirement: CI database provisioning tolerates an image registry failure

The check pipeline SHALL try a second public source for the same PostgreSQL variant when its preferred image source cannot be pulled. Image attempts SHALL be bounded. The test step SHALL run only after the disposable database is healthy, and provisioning SHALL fail if no source or healthy database is available.

#### Scenario: Preferred registry is unavailable

- **WHEN** the preferred PostgreSQL image pull fails and the alternate public source succeeds
- **THEN** the pipeline starts the disposable PostgreSQL from the alternate source and runs the test step after it becomes healthy

#### Scenario: Neither registry can supply the image

- **WHEN** all bounded image attempts fail
- **THEN** the check job fails before running the test step and reports the provisioning failure

#### Scenario: The database does not become healthy

- **WHEN** an image is pulled but the disposable PostgreSQL does not become healthy within the bounded readiness period
- **THEN** the check job fails before running the test step
