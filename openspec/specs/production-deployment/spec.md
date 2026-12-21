# production-deployment Specification

## Purpose

Defines how the service is deployed and operated on the production VPS: the TLS-terminating
reverse proxy in front of the container, public reachability over HTTPS, host access control,
and the handling of production secrets, failures and logs.

## Requirements

### Requirement: The service is reachable through the reverse proxy

The production host SHALL run a reverse proxy that terminates TLS on port 443 for the
configured public name (`31.187.73.201.sslip.io` for this deployment) and forwards requests to
the compose-published loopback port of the application container. The health, readiness and
versioned API endpoints SHALL behave through the proxy exactly as they do against the
container directly.

#### Scenario: Liveness through the proxy

- **WHEN** a client requests `GET https://31.187.73.201.sslip.io/health`
- **THEN** the response is `200` with the liveness body of the service

#### Scenario: Readiness through the proxy

- **WHEN** the database is reachable and a client requests
  `GET https://31.187.73.201.sslip.io/health/ready`
- **THEN** the response is `200` with the readiness body naming the database as connected

#### Scenario: Versioned API through the proxy

- **WHEN** a client sends `POST https://31.187.73.201.sslip.io/api/v1/research` with a valid
  `X-API-Key`
- **THEN** the response is `201` and matches the published research contract

### Requirement: The public endpoint is HTTPS only

Port 80 SHALL NOT serve business traffic. Outside the certificate validation window it SHALL
answer only with a redirect to the same location over HTTPS, and the service SHALL accept the
API only over TLS.

#### Scenario: Plain HTTP redirects

- **WHEN** a client requests any endpoint over `http://31.187.73.201.sslip.io`
- **THEN** the response is a `301` redirect to the same location on `https`

### Requirement: The certificate is real and renews automatically

The public endpoint SHALL serve a Let's Encrypt certificate issued for the sslip.io name via
HTTP-01 validation, and an automatic renewal mechanism SHALL be in place before the
certificate's first expiry date.

#### Scenario: The certificate is issued by Let's Encrypt

- **WHEN** the served certificate is inspected
- **THEN** its issuer is Let's Encrypt, its subject carries the sslip.io name, and its
  validity dates are in the future

#### Scenario: Renewal runs unattended

- **WHEN** the renewal timer fires, or a renewal dry run is performed
- **THEN** the challenge and renewal path succeeds without operator intervention

### Requirement: The production API key serves only a verified HTTPS endpoint

Before the HTTPS endpoint is verified, the container SHALL hold a disposable temporary key.
The production API key SHALL enter the environment only after the certificate is served and the
redirect is active, and the runbook SHALL document the rotation steps for the case a production
key ever answered over plain HTTP.

#### Scenario: The temporary key protects provisioning

- **WHEN** the container first starts during provisioning
- **THEN** it holds a disposable temporary key, and the production key enters the environment only after HTTPS answers

#### Scenario: The key is rotated after an accidental exposure

- **WHEN** a production key is discovered to have answered over plain HTTP
- **THEN** the runbook's rotation steps replace it and the old value stops being accepted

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

### Requirement: Administrative access uses a dedicated SSH key

The deployment SHALL be administered over SSH with a key pair created for this server, so that
routine operation does not depend on a password. The host is shared with other projects, so its
authentication policy SHALL NOT be changed by this deployment.

#### Scenario: Key login works

- **WHEN** the operator connects with the dedicated key
- **THEN** the connection succeeds without a password

#### Scenario: The SSH policy of the host is unchanged

- **WHEN** the deployment is complete and the SSH configuration of the server is compared with its state before the deployment
- **THEN** the authentication policy is the same as it was, because other projects on the host depend on it

### Requirement: The deployment publishes nothing beyond the proxy

The application port SHALL stay bound to the loopback interface, so that the only ports this
deployment adds to the host are the proxy's 80 and 443. The host is shared with other projects,
so this change SHALL NOT install, enable or tighten a host-wide firewall.

#### Scenario: The application port is not publicly reachable

- **WHEN** a client outside the server connects to the application port directly
- **THEN** the connection is refused, while the proxy ports answer

### Requirement: The deployed service recovers from container failure

The deployed container SHALL be configured to restart when its process fails, so that a crash
outside the operator's control does not leave the public endpoint dark.

#### Scenario: A killed container comes back

- **WHEN** the running container process is killed outside Compose's control
- **THEN** the container is restarted and the public health endpoint answers `200` again

### Requirement: Deployment activity is observable in host logs

The deployment SHALL keep the application's container logs and the reverse proxy's access and
error logs available on the host for inspection, without a log aggregation service. No log
format SHALL record the `X-API-Key` header or any secret value.

#### Scenario: A request leaves a trace without the key

- **WHEN** a client calls a versioned endpoint with a valid key and the operator inspects
  the host logs
- **THEN** the request appears in the reverse proxy access log and the container logs are
  readable on the host, and neither log contains the key value

### Requirement: Production runs a verified immutable release image

After the first image cutover, the production application SHALL run the GHCR image by immutable digest from a successful publication of the selected `master` commit. The operator SHALL verify that the running image matches that digest and that the external HTTPS release smoke check passes before recording the cutover as successful.

#### Scenario: First digest cutover succeeds

- **WHEN** an operator releases the image published for a successful `master` CI run and the release smoke check passes
- **THEN** the running production container matches the selected immutable digest, the external HTTPS API is healthy, and the release is recorded as successful

#### Scenario: Image identity or external service cannot be verified

- **WHEN** the published SHA and digest cannot be linked to the selected `master` commit, the running image identity differs, or external HTTPS verification fails
- **THEN** the cutover is not recorded as successful and the existing guarded release failure rules apply

### Requirement: Releases of verified master commits are automatic

After the first verified automatic release, a successful publication of a verified `master` push SHALL be released to production through the restricted automatic trigger without operator action, under the guarantees of the `automatic-image-deployment` specification.

#### Scenario: A later master push is published

- **WHEN** a `master` push passes CI and its publication succeeds after the first verified automatic release
- **THEN** production is released to that publication's immutable digest without operator action

#### Scenario: An automatic release fails

- **WHEN** an automatic release fails at any guarded stage
- **THEN** the failure is visible in the release workflow, the guarded rollback or manual-recovery result is preserved, and the release is not reported as successful

### Requirement: The first automatic release is verified and recorded as the delivery baseline

The first automatic release SHALL be verified live before it is recorded as successful: the running production image SHALL match the published digest and the external HTTPS smoke SHALL pass. Its delivery baseline — stage durations and the CI-created-to-verified-production elapsed time — SHALL be recorded with SHA, digest and UTC timestamps.

#### Scenario: The first automatic release is confirmed

- **WHEN** the activating `master` push has been published and deployed automatically and the operator verifies the running image and the smoke result
- **THEN** the release outcome and timing baseline are recorded with the run's identity, and the release counts as successful only when both checks pass

### Requirement: The manual guarded deploy path remains the emergency route

The manual guarded digest deploy path SHALL remain available for releasing or recovering production outside the automatic path, and SHALL produce the same release records.

#### Scenario: The operator recovers production manually

- **WHEN** production must be released or recovered outside the automatic path
- **THEN** the existing manual guarded deploy path performs the release and records its result and timings like an automatic release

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
