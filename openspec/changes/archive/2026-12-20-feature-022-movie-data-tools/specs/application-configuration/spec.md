# Spec Delta

## MODIFIED Requirements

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
provider key, and the TMDB read access token as secret values, so that a settings
object printed for diagnostics does not reveal them.

#### Scenario: The settings are printed for diagnostics

- **WHEN** the settings object is written to a log or printed
- **THEN** the API key, the database connection string, the LLM provider key, and the
  TMDB read access token appear masked and not in clear text

## ADDED Requirements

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
