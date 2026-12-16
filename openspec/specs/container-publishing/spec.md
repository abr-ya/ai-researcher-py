# container-publishing Specification

## Purpose

Defines which verified service image may be published to the registry and how operators
identify and time that build before it is eligible for deployment.

## Requirements

### Requirement: Only a verified master commit is published

The release workflow SHALL publish an image only for the exact `master` commit whose
completed check pipeline concluded successfully. It SHALL NOT publish an image for a
pull request or a failed check run.

#### Scenario: A successful master check completes

- **WHEN** the check pipeline succeeds for a push to `master`
- **THEN** the release workflow builds that run's head SHA and may publish its image

#### Scenario: A pull request or failed check completes

- **WHEN** the check pipeline completes for a pull request or with a non-success conclusion
- **THEN** no image is published for that run

### Requirement: Published images have a reproducible identity

Each published image SHALL carry the source commit SHA as a tag and revision label, and
the release run SHALL expose the immutable registry digest selected for later deployment.

#### Scenario: A publish succeeds

- **WHEN** the image for a verified commit is published
- **THEN** its SHA tag, revision label and reported digest identify that same commit

### Requirement: The public image contains no private data

The public image SHALL NOT contain application secrets, local environment files or
private build inputs.

#### Scenario: The image is inspected before public publication

- **WHEN** the candidate image and its layers are inspected before the first public publish
- **THEN** no private input or secret is found in the published image

### Requirement: Publishing reports its timing

Each successful release run SHALL report the image build duration, registry publication
duration, image size, commit SHA and digest so operators can compare runs. Failed runs
SHALL report completed stage timings without claiming publication success.

#### Scenario: A release image is published

- **WHEN** publication completes for a verified commit
- **THEN** the run reports build and publication durations with the commit and digest

#### Scenario: Publication fails

- **WHEN** the build or registry upload fails
- **THEN** the run fails and reports the completed stage timings without claiming a digest
