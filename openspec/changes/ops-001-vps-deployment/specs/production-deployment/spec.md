# Spec Delta

## Purpose

Defines how the service is deployed and operated on the production VPS: the reverse proxy in
front of the container, public reachability, host access control, and the handling of
production secrets and logs.

## ADDED Requirements

### Requirement: The service is reachable through the reverse proxy

The production host SHALL run a reverse proxy that listens on port 80 and forwards requests
to the compose-published loopback port of the application container. The health, readiness
and versioned API endpoints SHALL behave through the proxy exactly as they do against the
container directly.

#### Scenario: Liveness through the proxy

- **WHEN** a client requests `GET http://<server-ip>/health`
- **THEN** the response is `200` with the liveness body of the service

#### Scenario: Readiness through the proxy

- **WHEN** the database is reachable and a client requests `GET http://<server-ip>/health/ready`
- **THEN** the response is `200` with the readiness body naming the database as connected

#### Scenario: Versioned API through the proxy

- **WHEN** a client sends `POST http://<server-ip>/api/v1/research` with a valid `X-API-Key`
- **THEN** the response is `201` and matches the published research contract

### Requirement: The public endpoint is plain HTTP until TLS lands

The deployment SHALL serve the public endpoint over plain HTTP by server IP address during
this change. The repository documentation SHALL state that this is a temporary state whose
closure (domain, certificate, HTTPS-only) is planned as a follow-up deployment change.

#### Scenario: Plain HTTP is the documented temporary state

- **WHEN** a reader checks the deployment documentation
- **THEN** it states that the endpoint is plain HTTP over the server IP for now and names
  the follow-up change that introduces HTTPS

### Requirement: Production secrets stay on the server

The deployment SHALL provide `DATABASE_URL` and `API_KEY` through an environment file on the
server, created and filled by the operator. The environment file SHALL NOT be committed to
the repository, baked into the image, or appear in logs.

#### Scenario: The environment file never enters the repository

- **WHEN** the deployment is complete and the repository history is inspected
- **THEN** it contains no value of `DATABASE_URL` or `API_KEY` from the server

#### Scenario: The service reads its secrets at runtime

- **WHEN** the container starts with the environment file applied
- **THEN** the service connects to the database and enforces the configured API key without
  either value being present in the image

### Requirement: The HTTP-period API key is disposable

Because the API key travels in cleartext while the endpoint is plain HTTP, the runbook SHALL
instruct the operator to use a key dedicated to this period and SHALL document its rotation
when TLS is introduced.

#### Scenario: The runbook covers key rotation

- **WHEN** the operator follows the runbook
- **THEN** it names a dedicated temporary key for the HTTP period and the steps to rotate it
  when the HTTPS follow-up change lands

### Requirement: Administrative access uses a dedicated SSH key

The deployment SHALL be administered over SSH from the developer workstation using a key pair
created for this server, and password authentication for SSH SHALL be disabled once key
login works.

#### Scenario: Key login works and password login is refused

- **WHEN** the operator connects with the dedicated key and then attempts a password login
- **THEN** the key connection succeeds and the password connection is refused

### Requirement: The host exposes only the ports the deployment needs

The server firewall SHALL allow inbound traffic only on the SSH port and the reverse proxy
port. The application port published by compose SHALL stay bound to the loopback interface
and unreachable from outside.

#### Scenario: The application port is not publicly reachable

- **WHEN** a client outside the server connects to the application port directly
- **THEN** the connection is refused

### Requirement: Deployment activity is observable in host logs

The deployment SHALL keep the application's container logs and the reverse proxy's access and
error logs available on the host for inspection, without a log aggregation service.

#### Scenario: A request leaves a trace

- **WHEN** a client calls the public health endpoint and the operator inspects the host logs
- **THEN** the request appears in the reverse proxy access log and the container logs are
  readable on the host
