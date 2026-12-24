# Spec Delta

## ADDED Requirements

### Requirement: Publication accepts a verified delivered artifact

The versioned publication path SHALL accept, as an alternative to the operator's local
clean-checkout build, a staging directory produced by the restricted delivery channel and
verified by the host against the requested SHA. Both input paths SHALL produce the same
versioned layout, manifest and atomic `current` switch, and SHALL keep the documented
rollback behavior unchanged.

#### Scenario: A delivered artifact publishes like a local build

- **WHEN** the host publishes from a staging directory delivered and verified through the
  restricted channel
- **THEN** the result is indistinguishable from a publication built locally: the same
  immutable versioned directory named by the full source SHA, the same manifest, and the
  same atomic switch of `current`

#### Scenario: An unverified staging directory is not published

- **WHEN** the staging input fails the host's verification against the requested SHA
- **THEN** no version is published and `current` keeps pointing at the previously served
  version
