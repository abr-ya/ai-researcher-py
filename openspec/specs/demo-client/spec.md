# Demo Client Specification

## Purpose

The demo client gives invited users a separate browser interface for product capabilities while keeping the API service independent and server credentials out of browser assets.

## Requirements

### Requirement: Independent demo client build
The demo client SHALL produce a browser artifact independently of the Python API image and SHALL start locally without requiring a live API or provider credential.

#### Scenario: Offline local startup
- **WHEN** a developer installs the locked client dependencies and starts the documented local development command without API credentials
- **THEN** the Math Tutor technical page loads locally with fixture-driven content and no live request is required

#### Scenario: Independent production build
- **WHEN** a developer runs the documented client build command
- **THEN** the build produces static browser assets without rebuilding or modifying the Python API image

### Requirement: Math Tutor technical page states
The demo client SHALL provide a Math Tutor page with a visible technical-sprint label and distinct idle, pending, result, and failure presentations. Until the protected gateway and model smoke exist, the page SHALL NOT claim that a real tutoring response was produced.

#### Scenario: Offline response preview
- **WHEN** the developer selects the local fixture preview
- **THEN** the page shows the fixed-question example, a clearly labeled sample response, and available or unknown sample usage without contacting a model

#### Scenario: Offline failure preview
- **WHEN** the developer selects the local failure fixture
- **THEN** the page shows a safe failure state and offers a way back to idle

### Requirement: Browser credential boundary
The demo client SHALL use same-origin relative paths for future API calls and SHALL NOT contain an API key, provider credential, or tester credential in its source, built assets, or runtime configuration.

#### Scenario: Built artifact inspection
- **WHEN** the client is built for review
- **THEN** its assets and configuration contain no backend or provider credential and do not require a browser-supplied `X-API-Key`
