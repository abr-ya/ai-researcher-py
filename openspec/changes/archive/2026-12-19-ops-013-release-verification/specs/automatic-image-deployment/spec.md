# Spec Delta

## ADDED Requirements

### Requirement: Automatic release reliability is verified with live and isolated evidence

Before the automatic release path is declared operationally verified, the operator SHALL record a second eligible production release with its verified SHA, digest, external HTTPS result and stage timings compared with the first automatic baseline. The operator SHALL also record isolated checks of rerun and failure recovery without intentionally disrupting production.

#### Scenario: A later eligible release succeeds

- **WHEN** a later verified `master` publication deploys automatically
- **THEN** its running digest and external HTTPS result are checked and its completed stage timings are compared with the first automatic release baseline

#### Scenario: Recovery behavior is checked

- **WHEN** the guarded release path is exercised with reruns and injected failures on disposable infrastructure
- **THEN** the results show whether the prior working image, release state and failure evidence are preserved, and any unverified case or limit is recorded
