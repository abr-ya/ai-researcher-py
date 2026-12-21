# Spec Delta

## MODIFIED Requirements

### Requirement: Production secrets stay on the server

The deployment SHALL provide `DATABASE_URL`, `API_KEY`, `LLM_API_KEY`, and `TMDB_READ_ACCESS_TOKEN` through an environment file on the server, created and filled by the operator. The environment file SHALL NOT be committed to the repository, baked into the image, exposed to CI, or appear in logs. The Compose services SHALL pass only explicitly declared provider settings to the application container.

#### Scenario: The environment file never enters the repository

- **WHEN** the deployment is complete and the repository history is inspected
- **THEN** it contains no value of `DATABASE_URL`, `API_KEY`, `LLM_API_KEY`, or `TMDB_READ_ACCESS_TOKEN` from the server

#### Scenario: The service reads its secrets at runtime

- **WHEN** the container starts with the environment file applied
- **THEN** the service connects to the database and enforces the configured API key without either value being present in the image

#### Scenario: Provider credentials reach the application only at runtime

- **WHEN** the operator enables TMDB and LLM with valid credentials in the protected server environment file and recreates the container
- **THEN** both providers can be configured by the application without their credentials entering the image, CI, or repository

## ADDED Requirements

### Requirement: Production provider access is explicitly controlled

The production and emergency Compose deployments SHALL pass the documented TMDB and LLM settings to the application. Both providers SHALL remain disabled when their enable flags are absent or false. An operator SHALL be able to disable either provider through its server-side flag without changing the image.

#### Scenario: Provider settings are absent

- **WHEN** the server environment file has no TMDB or LLM enable flags or credentials
- **THEN** the container receives disabled provider settings and the existing Research and health endpoints remain available

#### Scenario: Emergency disable

- **WHEN** the operator changes a provider's enable flag to false and recreates the service through the documented guarded procedure
- **THEN** that provider stops accepting new work while existing Research and health behavior remains available

### Requirement: Movie Q&A has a bounded production timeout chain

The production proxy and container shutdown settings SHALL allow the application's 45-second Movie Q&A execution budget to finish or fail safely before the proxy gives up or Docker forces a stop. The documented client timeout SHALL exceed the proxy timeout. The proxy SHALL continue to enforce a finite timeout.

#### Scenario: Q&A runs within its budget

- **WHEN** an authorized Movie Q&A request completes within the application's execution budget
- **THEN** the reverse proxy can return its response without its read timeout ending the request first

#### Scenario: Request exceeds the application budget

- **WHEN** Movie Q&A exceeds its application execution budget
- **THEN** the service returns its safe failure while proxy and client deadlines remain finite
