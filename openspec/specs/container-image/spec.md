# container-image Specification

## Purpose
Defines how the service is packaged and run as a container, so that the deployed process is
the one the lockfile describes, runs without privileges, carries no secret and starts and
stops cleanly against the external database.

## Requirements

### Requirement: The image is built from the locked dependencies

The image SHALL install the runtime dependencies with `uv sync --locked --no-dev`, so that
`uv.lock` — not a dependency resolution performed during the build — decides every installed
version, and the development tools stay out of the image.

#### Scenario: The image is built from a clean checkout

- **WHEN** the image is built from a checkout whose `uv.lock` matches `pyproject.toml`
- **THEN** the build succeeds and the installed runtime dependencies are the locked versions

#### Scenario: The lockfile is stale

- **WHEN** `pyproject.toml` declares a dependency that `uv.lock` does not contain
- **THEN** the build fails instead of resolving a version on the fly

### Requirement: The container runs as a non-privileged user

The image SHALL run the application as a user other than `root` and SHALL NOT need write
access to its own code to serve requests.

#### Scenario: The running process is inspected

- **WHEN** the container is started and its identity is read
- **THEN** the effective user is the dedicated application user, not `root`

### Requirement: The image carries no secret and no local state

The build SHALL NOT include a `.env` file, a connection string, an API key, the host virtual
environment or the Git history.

#### Scenario: A `.env` file exists in the checkout

- **WHEN** the image is built while a `.env` file sits in the repository root
- **THEN** the file is absent from the image and no value of it reaches the build

### Requirement: Configuration arrives at runtime

The container SHALL read its settings from environment variables when it starts and SHALL NOT
have a database address or an API key baked into the image.

#### Scenario: The service is started with its settings

- **WHEN** the container is started with `DATABASE_URL` and `API_KEY` in its environment
- **THEN** the service reaches the database those variables name and protects the versioned API
  with that key

#### Scenario: The database address is missing

- **WHEN** the container is started without `DATABASE_URL`
- **THEN** it stops with an error instead of serving requests against an unknown database

### Requirement: The schema is at head when the container starts

The container SHALL apply the Alembic migrations before it starts the server, using the same
migration chain as the development and test environments.

#### Scenario: The database is empty or behind

- **WHEN** the container starts against a database without a schema or at an older revision
- **THEN** the migrations reach the head before the first request is served

#### Scenario: The database is already at head

- **WHEN** the container starts against a database already at the head
- **THEN** the migration step succeeds without changing the schema and the server starts

### Requirement: The container stops gracefully

On `SIGTERM` the container SHALL stop accepting requests, finish the requests already being
served and exit within the stop grace period of the compose stack.

#### Scenario: The container is stopped

- **WHEN** the running container receives `SIGTERM`
- **THEN** the server shuts down in an orderly way, reports the shutdown and exits without
  being killed

### Requirement: Compose runs the service and keeps PostgreSQL external

The project SHALL provide a compose file that runs exactly one application service, takes
`DATABASE_URL` and `API_KEY` from the environment, publishes the API on the loopback
interface, restarts the container on failure and checks readiness. The file SHALL NOT define a
PostgreSQL service.

#### Scenario: The stack is started with its settings

- **WHEN** the compose stack is started with `DATABASE_URL` and `API_KEY` in the environment
- **THEN** the service builds from the Dockerfile, turns healthy through `/health/ready` and
  answers the API on `127.0.0.1:8000`

#### Scenario: A required setting is missing

- **WHEN** the compose file is evaluated without `DATABASE_URL` or without `API_KEY`
- **THEN** the command fails with a message that names the missing variable instead of starting
  an unconfigured service
