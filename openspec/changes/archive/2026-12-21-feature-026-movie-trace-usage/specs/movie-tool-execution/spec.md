# Spec Delta

## ADDED Requirements

### Requirement: Execution records bounded safe observations

Each accepted Movie Research execution SHALL record a request-start event, one event for each started model generation and approved movie-tool call, and a completion or failure event. Events SHALL have a one-based sequence in observation order, a kind, an outcome, and nonnegative elapsed milliseconds when an operation has ended. A tool event SHALL identify only an approved tool name.

#### Scenario: Direct final answer
- **WHEN** the first generation returns final text without a tool call
- **THEN** the observations contain request start, one completed model generation, and completion in that order

#### Scenario: Multiple tool rounds
- **WHEN** the model selects valid tools in successive generations and then answers
- **THEN** each started generation and executed tool appears once in execution order with its outcome and measured duration

#### Scenario: Failed operation
- **WHEN** a provider, movie-data, validation, or execution-limit failure stops an execution
- **THEN** the observations made up to that point remain available to server-side diagnostics, followed by a safe failure event without untrusted payloads

### Requirement: Execution observations exclude untrusted content

Execution observations SHALL NOT contain prompts, model output, raw arguments, tool results, movie facts, upstream bodies or URLs, provider call IDs, credentials, or chain-of-thought. A failure SHALL be represented by a fixed safe outcome rather than exception text.

#### Scenario: Model selects a malformed tool call
- **WHEN** the model selects an unsupported tool name or malformed arguments
- **THEN** the recorded observations contain no selected name, argument text, or provider call ID

#### Scenario: Upstream failure
- **WHEN** the model or movie-data provider fails with an upstream payload
- **THEN** the recorded observations contain only safe event kinds, outcomes, counts, timing, and approved tool names

### Requirement: Execution usage reflects observed attempts

The execution SHALL report total elapsed milliseconds, the number of started model generations, the number of started approved tool calls, and aggregate input and output tokens from completed model results. Each token total SHALL be `null` when any completed generation omits or invalidates that count; an observed zero SHALL remain zero. Failed calls with no result SHALL NOT be assigned invented token counts. The existing no-retry execution policy remains in force.

#### Scenario: Complete provider usage
- **WHEN** all completed generations report both token counts
- **THEN** the input and output totals equal the sums of those reported counts, and call counters equal the observed started attempts

#### Scenario: Omitted usage in one generation
- **WHEN** any completed generation omits an input or output count
- **THEN** that aggregate count is `null` while a separately complete count is still summed

#### Scenario: Invalid reported token count
- **WHEN** a provider result supplies a negative or otherwise invalid token count
- **THEN** that count is treated as unknown and the corresponding aggregate is `null`

#### Scenario: Failure after partial work
- **WHEN** a later model or movie-tool call fails after earlier operations completed
- **THEN** the server retains the observed counts, known token values, unknown markers, and elapsed time for diagnostics without implying that the whole execution succeeded
