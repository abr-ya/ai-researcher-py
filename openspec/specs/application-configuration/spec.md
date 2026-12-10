# application-configuration Specification

## Purpose

Defines the runtime configuration contract of the service: which settings the application
knows, where their values come from, how a connection string is brought to the driver of
the project, and how a secret value is kept out of anything that gets printed.

## Requirements

### Requirement: Settings are loaded from the environment

The application SHALL read every configuration value from the environment through a single
settings object, and SHALL apply a documented default when a setting has no value.

#### Scenario: A setting is present in the environment

- **WHEN** the process starts with a setting present in the environment
- **THEN** the application uses the value from the environment

#### Scenario: A local environment file exists

- **WHEN** the process starts in a working tree that holds a local environment file with
  values for the settings
- **THEN** the application uses those values for local development

#### Scenario: A setting has no value

- **WHEN** the process starts with a setting that has no value in the environment and no
  value in the local environment file
- **THEN** the application starts and uses the documented default of that setting

#### Scenario: The connection string names the plain PostgreSQL scheme

- **WHEN** the process starts with a database connection string that names the plain
  PostgreSQL scheme, the form the provider of the database hands out
- **THEN** the application uses that connection string with the driver of the project

### Requirement: One settings object owns the configuration

The application SHALL expose the configuration through exactly one settings object, and no
other module of the application SHALL read an environment variable directly.

#### Scenario: The configuration is inspected

- **WHEN** the modules of the application are inspected for the place where a configuration
  value is obtained
- **THEN** every value is obtained from the single settings object

#### Scenario: The declared settings are inspected

- **WHEN** the settings object is inspected
- **THEN** it declares the application environment, the application name, the API version
  prefix, the database URL, the API key and the log level

### Requirement: Secret values are not printed

The application SHALL treat the API key and the database connection string as secret
values, so that a settings object printed for diagnostics does not reveal them.

#### Scenario: The settings are printed for diagnostics

- **WHEN** the settings object is written to a log or printed
- **THEN** the API key and the database connection string appear masked and not in clear
  text
