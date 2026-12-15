# Spec Delta

## MODIFIED Requirements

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
