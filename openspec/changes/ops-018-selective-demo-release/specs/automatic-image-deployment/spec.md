# Spec Delta

## MODIFIED Requirements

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
