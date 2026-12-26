# automatic-image-deployment Specification

## Purpose

Defines when a verified image may be deployed to production automatically and the access, identity, safety and reporting guarantees of that release.

## Requirements

### Requirement: Only a successful publication of a verified master commit can trigger deployment

The automatic release SHALL run only after successful CI and publication for a push to
`master` whose changes affect the API's runtime inputs. It SHALL use the published
immutable digest and the exact head SHA verified by that CI run, and SHALL NOT deploy from
a pull request, a failed run, or an update that leaves the API unchanged. A reviewed
manual redeploy of the API SHALL remain available.

#### Scenario: Eligible publication completes

- **WHEN** a `master` push that affects the API's runtime inputs passes CI and its image
  publication succeeds
- **THEN** the deployment stage receives that publication's exact SHA and immutable
  digest

#### Scenario: A run is ineligible or publication fails

- **WHEN** CI was triggered by a pull request, CI failed, or publication failed or
  produced no valid digest
- **THEN** production is not changed by that run and no deployment credential is exposed
  to its build job

#### Scenario: An update that leaves the API unchanged does not deploy it

- **WHEN** a verified `master` push changes only the demo client, documentation, or other
  inputs that do not affect the API's runtime
- **THEN** the API is not deployed by that run and its last deployed revision remains the
  recorded state

#### Scenario: A reviewed manual API redeploy remains available

- **WHEN** the operator decides to redeploy the API regardless of the automatic selection
- **THEN** the documented reviewed manual path deploys the verified digest of a chosen
  `master` revision
### Requirement: Automatic deployment has restricted production access

The GitHub deployment credential SHALL be scoped to the production deployment stage and SHALL authorize only the project's narrow release operation on a dedicated server account. The connection SHALL verify the host key. Application secrets SHALL remain on the VPS and SHALL NOT appear in GitHub jobs or logs.

#### Scenario: Authorized release request

- **WHEN** the deployment stage connects with its production credential to the verified host
- **THEN** the server accepts only a valid request for this project's release operation

#### Scenario: Unauthorized command or unsafe connection

- **WHEN** the credential is used for an arbitrary command, forwarding, another project's operation, or an unverified host
- **THEN** the operation is rejected without changing production

### Requirement: Automatic release rejects stale or mismatched identities

Before changing production, the server SHALL validate the digest's repository and syntax, confirm the requested SHA is the current `master` head, and confirm the digest belongs to the image published for that SHA. An unknown, stale or mismatched identity SHALL fail closed.

#### Scenario: Current verified image is selected

- **WHEN** the request carries the current `master` SHA and its published project digest
- **THEN** the guarded release may start for that exact digest

#### Scenario: Requested SHA is superseded

- **WHEN** `master` has advanced beyond the requested SHA before the release begins
- **THEN** the request fails before switching the service or migrating the database

#### Scenario: Digest and SHA do not match

- **WHEN** the digest cannot be proven to be the image published for the requested SHA
- **THEN** the request fails before switching the service or migrating the database

### Requirement: Automatic releases are serialized and use the guarded production path

The automatic release SHALL wait for earlier GitHub release runs without cancelling them and SHALL use the existing host release lock and guarded digest deployment path. It SHALL retain that path's migration compatibility gate, bounded readiness and HTTPS smoke checks, conditional rollback and failure result.

#### Scenario: Two eligible publications overlap

- **WHEN** a newer publication completes while an older release run is active
- **THEN** GitHub does not interrupt the active run, and the server never runs two release operations concurrently

#### Scenario: A release needs an unproven schema change

- **WHEN** the automatic release would require a migration whose rollback compatibility has not been established
- **THEN** the release stops for operator review without forcing the migration or reporting success

#### Scenario: Release verification fails

- **WHEN** readiness or external HTTPS smoke fails within its bound
- **THEN** the deployment stage fails and preserves the guarded path's rollback or manual-recovery result

### Requirement: The release run reports identity, outcome and completed timings

The release workflow SHALL report the selected SHA and digest, UTC completion time, VPS pull duration and cache status, and final verification outcome. On success it SHALL report elapsed seconds from the triggering `master` CI run's `created_at` to successful external HTTPS smoke. On failure it SHALL report completed stages without claiming production success.

#### Scenario: Automatic release succeeds

- **WHEN** the exact digest is running and external HTTPS smoke passes
- **THEN** the run reports success, the final smoke time, the pull measurement and the CI-created-to-verified-production duration

#### Scenario: Automatic release fails

- **WHEN** connection, identity, pull, migration or verification fails
- **THEN** the run fails visibly and reports the last completed stage and any rollback result without a successful end-to-end duration

### Requirement: Automatic release reliability is verified with live and isolated evidence

Before the automatic release path is declared operationally verified, the operator SHALL record a second eligible production release with its verified SHA, digest, external HTTPS result and stage timings compared with the first automatic baseline. The operator SHALL also record isolated checks of rerun and failure recovery without intentionally disrupting production.

#### Scenario: A later eligible release succeeds

- **WHEN** a later verified `master` publication deploys automatically
- **THEN** its running digest and external HTTPS result are checked and its completed stage timings are compared with the first automatic release baseline

#### Scenario: Recovery behavior is checked

- **WHEN** the guarded release path is exercised with reruns and injected failures on disposable infrastructure
- **THEN** the results show whether the prior working image, release state and failure evidence are preserved, and any unverified case or limit is recorded
