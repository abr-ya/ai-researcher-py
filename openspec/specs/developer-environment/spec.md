# developer-environment Specification

## Purpose
Defines the reproducible project skeleton a developer or CI job relies on: the pinned
toolchain, the committed lockfile, the importable application package, the declared
configuration contract and the single lint configuration of the stage.

## Requirements

### Requirement: Reproducible installation from the lockfile

The project SHALL provide the lockfile-based install path and SHALL keep that lockfile
under version control, so that the same dependency versions are installed on every machine
and in CI.

#### Scenario: Fresh checkout is installed

- **WHEN** a developer checks out the repository and runs the lockfile-based install
- **THEN** the installation completes without changing the lockfile and the installed dependency versions match the committed ones

#### Scenario: The pinned interpreter is missing

- **WHEN** the machine has no Python of the pinned minor version installed
- **THEN** the install provisions the pinned interpreter itself and does not fall back to the system interpreter

### Requirement: Single supported Python minor version

The project SHALL declare exactly one supported Python minor version and SHALL use it for
the lockfile resolution, so that a different system interpreter cannot silently change the
resolved dependencies.

#### Scenario: Resolution on an unsupported interpreter

- **WHEN** dependency resolution runs on a machine whose default interpreter is a different Python minor version
- **THEN** the resolution uses the declared supported minor version and the resulting lockfile is the one committed to the repository

### Requirement: Importable application package

The project SHALL expose an importable `app` package that contains the layer packages of
the stage structure, so that application code can be imported by name.

#### Scenario: Layer package is imported

- **WHEN** a module imports a layer package of the application
- **THEN** the import succeeds from an installed project without path manipulation or source-directory working directory

#### Scenario: Layer packages exist

- **WHEN** the application package is inspected
- **THEN** it contains the API, core, models, schemas, repositories and services layer packages

### Requirement: Declared configuration contract

The project SHALL ship an example environment file that lists every setting of the
configuration contract with empty values, and SHALL keep real environment files out of
version control.

#### Scenario: The example file is inspected

- **WHEN** the example environment file is read
- **THEN** it lists every setting of the configuration contract — application environment, application name, API version prefix, database URL, API key and log level — with no real value

#### Scenario: A real environment file is created

- **WHEN** a developer creates a real environment file in the working tree
- **THEN** the file is ignored by version control and is never committed

### Requirement: No secret in version control

The repository SHALL contain no real database connection string, API key or other secret
value, in any tracked file.

#### Scenario: The repository is scanned for secrets

- **WHEN** every tracked file is scanned for a connection string or key value
- **THEN** no real credential value is found, and placeholders remain empty

### Requirement: Single lint configuration

The project SHALL define one Ruff configuration, and the same configuration SHALL be the
one used by local development and by the CI pipeline.

#### Scenario: The lint check runs

- **WHEN** the lint command is executed against the repository
- **THEN** the repository is checked with the configured rule set and the target Python version of the project

#### Scenario: The rule set is extended

- **WHEN** a lint rule is added to the project configuration
- **THEN** the same rule applies to the local run and to the CI run without a second configuration
