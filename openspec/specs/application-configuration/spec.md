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
  prefix, the database URL, the API key, the log level, the LLM enabled flag, provider,
  base URL, API key, model, timeout, maximum output tokens, and optional temperature,
  and the TMDB enabled flag, fixed base URL, read access token, and timeout

### Requirement: Secret values are not printed

The application SHALL treat the API key, the database connection string, the LLM
provider key, and the TMDB read access token as secret values, so that a settings object
printed for diagnostics does not reveal them.

#### Scenario: The settings are printed for diagnostics

- **WHEN** the settings object is written to a log or printed
- **THEN** the API key, the database connection string, the LLM provider key, and the
  TMDB read access token appear masked and not in clear text

### Requirement: LLM settings have safe defaults and validation

The application SHALL default LLM calls to disabled and SHALL reject invalid enabled LLM
configuration before a provider call is possible.

#### Scenario: LLM configuration is absent

- **WHEN** no LLM settings are supplied
- **THEN** LLM calls are disabled, the provider is `polza`, the base URL is
  `https://polza.ai/api/v1`, the model is `deepseek/deepseek-v4.1-flash-1214`, the timeout
  is 30 seconds, the maximum output is 2000 tokens, and temperature is unspecified

#### Scenario: Enabled configuration is valid

- **WHEN** LLM calls are enabled with a supported provider, a nonempty key, an HTTPS base
  URL, a nonempty model, a positive finite timeout, a positive integer output limit, and
  an optional temperature between 0 and 2 inclusive
- **THEN** the application accepts the configuration for later LLM calls

#### Scenario: Enabled configuration is invalid

- **WHEN** LLM calls are enabled with a missing key, unsupported provider, non-HTTPS base
  URL, empty model, non-positive or non-finite timeout, non-positive output limit, or
  temperature outside 0 through 2
- **THEN** configuration validation fails before any provider call

#### Scenario: LLM is disabled without a credential

- **WHEN** LLM calls are disabled and no LLM provider key is supplied
- **THEN** the application starts and its existing Research and health endpoints remain
  available

### Requirement: TMDB settings have safe defaults and validation

The application SHALL default TMDB access to disabled and SHALL reject invalid enabled TMDB configuration before a client can make a request.

#### Scenario: TMDB configuration is absent

- **WHEN** no TMDB settings are supplied
- **THEN** TMDB access is disabled, the base URL is the official HTTPS TMDB API v3 origin, the token is empty, and a finite positive timeout is set

#### Scenario: Enabled configuration is valid

- **WHEN** TMDB access is enabled with a nonempty read access token, the fixed official HTTPS base URL, and a positive finite timeout
- **THEN** the application accepts the configuration for later movie-data calls

#### Scenario: Enabled configuration is invalid

- **WHEN** TMDB access is enabled with an empty token, a different base URL, or a non-positive or non-finite timeout
- **THEN** configuration validation fails before any TMDB request

#### Scenario: TMDB is disabled without a credential

- **WHEN** TMDB access is disabled and no read access token is supplied
- **THEN** the application starts and its existing Research and health endpoints remain available
