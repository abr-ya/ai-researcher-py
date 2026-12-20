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
  prefix, the database URL, the API key, the log level, and the LLM enabled flag, provider,
  base URL, API key, model, timeout, maximum output tokens, and optional temperature

### Requirement: Secret values are not printed

The application SHALL treat the API key, the database connection string, and the LLM
provider key as secret values, so that a settings object printed for diagnostics does not
reveal them.

#### Scenario: The settings are printed for diagnostics

- **WHEN** the settings object is written to a log or printed
- **THEN** the API key, the database connection string, and the LLM provider key appear
  masked and not in clear text

## ADDED Requirements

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
