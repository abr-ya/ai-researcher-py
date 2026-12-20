# movie-data Specification

## Purpose

Defines bounded internal access to TMDB movie facts for later Movie Research orchestration, with normalized results and safe failures that do not expose upstream payloads or credentials.

## Requirements

### Requirement: Movie lookup accepts validated inputs

The movie-data capability SHALL reject invalid tool inputs before contacting TMDB and SHALL keep search results separate so a later caller can resolve ambiguity.

#### Scenario: Search by title and optional year

- **WHEN** a caller supplies a nonblank movie title and an optional four-digit year
- **THEN** movie search uses that title and year and returns matching movie summaries in provider order

#### Scenario: Blank title or invalid year

- **WHEN** a caller supplies a blank title or a year outside 1000 through 9999
- **THEN** the operation rejects the input before an upstream request

#### Scenario: Invalid movie identifier

- **WHEN** a caller requests details or similar movies with a non-positive movie identifier
- **THEN** the operation rejects the input before an upstream request

### Requirement: Movie search returns bounded normalized summaries

The capability SHALL return at most ten summaries from one search page, each with a positive TMDB identifier and nonblank title; release date and overview SHALL be unknown when absent. It SHALL not silently select one film from ambiguous results.

#### Scenario: Several plausible films

- **WHEN** TMDB returns multiple valid matches for a title
- **THEN** the result preserves those candidates and their order without claiming one is the intended film

#### Scenario: No match

- **WHEN** TMDB returns an empty search result set
- **THEN** the operation returns an empty collection rather than an invented film

#### Scenario: Optional summary fields are absent

- **WHEN** a valid movie summary omits release date or overview
- **THEN** the missing fields remain unknown rather than being fabricated

### Requirement: Movie details expose available facts and directors

The capability SHALL return a movie's TMDB identifier, title, and available release date, runtime, genres, rating, vote count, overview, and director names. It SHALL leave unavailable facts unknown and SHALL not invent a director.

#### Scenario: Complete movie details

- **WHEN** TMDB returns valid details and credits for a movie identifier
- **THEN** the operation returns the supported facts and director names found in the credits

#### Scenario: Partial credits or details

- **WHEN** TMDB returns valid movie identity but omits an optional fact or director credit
- **THEN** the result keeps that fact unknown or the director list empty

#### Scenario: Film is missing

- **WHEN** TMDB reports that the requested movie identifier does not exist
- **THEN** the operation raises a safe not-found failure

### Requirement: Similar-film lookup preserves provider suggestions

The capability SHALL return at most ten normalized movie summaries from one similar-film page. These summaries SHALL remain suggestions, not claims of verified similarity or explanations.

#### Scenario: Similar candidates are available

- **WHEN** TMDB returns valid similar-film candidates for a movie identifier
- **THEN** the operation returns their identifiers and available metadata in provider order

#### Scenario: No similar candidates are available

- **WHEN** TMDB returns no candidates
- **THEN** the operation returns an empty collection

### Requirement: TMDB access is bounded and failures are safe

The capability SHALL use the fixed official HTTPS TMDB API origin with a server-held credential, a finite request deadline, and no automatic retry. It SHALL expose stable internal failure categories without raw upstream bodies, request URLs, or secrets.

#### Scenario: Movie data use is disabled

- **WHEN** TMDB use is disabled
- **THEN** no TMDB network request occurs and the existing application endpoints remain available

#### Scenario: Authentication, rate limit, or timeout

- **WHEN** TMDB rejects the credential, rate-limits a call, or fails to answer before the deadline
- **THEN** the operation returns the corresponding safe authentication, rate-limit, or timeout failure after at most one attempt

#### Scenario: Server or transport failure

- **WHEN** TMDB returns a server error or the transport fails
- **THEN** the operation returns a safe unavailable failure without exposing upstream details

#### Scenario: Malformed response

- **WHEN** TMDB returns malformed JSON, an invalid collection shape, or a movie item without a usable identifier or title
- **THEN** the operation returns a safe invalid-response failure rather than treating corrupt data as a valid empty result
