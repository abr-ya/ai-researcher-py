# Tasks

## 1. Budgeted live model smoke

- [x] 1.1 Run the one budgeted live question smoke with an owner-approved development key (never CI): create a direct Math Tutor session with `LLM_ENABLED=true`, send one concept question, and confirm the provider makes an actual model-selected `analyze_equation` call followed by a valid reviewed intent in the final `session.last_feedback` (MT09/MT18 live part; a fabricated trace is insufficient).
- [x] 1.2 Run one degraded case (forced provider timeout or `LLM_ENABLED=false`) and confirm `200` with `code="fallback"`, `degraded=true`, one turn and revision consumed, and that a following step or hint still works.
- [x] 1.3 Record redacted evidence in this change's verification section: date, commit SHA, provider base URL, model, request/tool counts, duration, provider-reported usage (or `null`), cost (`null`), outcome and no question text, prompt, completion, root, equation, token, cookie, secret, tester id or session id. Keep the change open and open a separate fix if the live check fails.

## 2. Close-out

- [x] 2.1 Update the related manual-testing backlog row and `feature-030`/product references after the checks above have verified evidence.

Archive the change after all verified tasks are checked.

## 3. Token-cap correction requested after live diagnosis

- [x] 3.1 Raise only the Math Tutor question path output cap from 128 to 512 tokens per provider request; preserve the two-request limit, deadlines and strict final-intent parser.
- [x] 3.2 Update the focused offline bound checks and run the relevant Math Tutor question tests, Ruff and strict OpenSpec validation.
- [x] 3.3 Record the price calculation as an estimate, with actual provider charges unknown; leave the live acceptance task open until a valid reviewed intent is observed.

## 4. Final JSON-format correction

- [x] 4.1 Add an optional provider-neutral JSON-object response format and transport it only when requested; leave existing text-only and tool request shapes unchanged.
- [x] 4.2 Request JSON-object format on the Math Tutor tool continuation, preserving strict intent validation and the first request's tool selection.
- [x] 4.3 Run focused offline contract, adapter and Math Tutor question tests, Ruff and strict OpenSpec validation; then run one bounded live acceptance question and record redacted evidence.

## Verification — 2026-12-29

Base SHA: `164dad3f0f485d1e00dfe63794a59afebd9f83ae`. Environment: local FastAPI `TestClient`, direct Math Tutor API, one process, no database access or production activation. A temporary SSH SOCKS tunnel provided network access through the VPS; the provider credential stayed local. Provider: `polza`, base URL `https://polza.ai/api/v1`, model `deepseek/deepseek-v4.1-flash-1214`. The owner approved one budgeted live question with a ceiling of 20 ₽. No automatic retry was made.

| Check | Redacted actual result | Status |
|---|---|---|
| Degraded case, `LLM_ENABLED=false` | 2026-12-29 05:51:31 UTC; create `201`, question `200`; `fallback`, `degraded=true`; revision +1, remaining messages -1; 0 model requests, 0 tool calls, 0 ms; usage `null`, cost `null`; next hint `200`/`hint`. | PASS (task 1.2) |
| One live concept question, `LLM_ENABLED=true` | 2026-12-29 05:51:50 UTC; create `201`, question `200`; `fallback`, `degraded=true`; revision +1, remaining messages -1; 1 model request, 0 tool calls, 2037 ms; provider usage `null`, cost `null`. No model-selected `analyze_equation` or reviewed final intent was observed. | FAIL (task 1.1 remains open) |
| Free connectivity checks after the failed question | Authenticated model-list GET `200`; configured model present; SDK transport model-list GET `200` through the same tunnel. These checks do not identify the generation failure category. | PASS for connectivity only |

The original one-attempt authorization was exhausted at this point; the later owner authorization and its results are below. Actual provider charge is unknown because usage was not reported; `cost=null` is not a zero-cost claim. No question text, prompt, completion, root, equation, token, cookie, secret, tester id or session id is recorded. The fallback was initially proposed as a separate fix and later resolved in this change by owner direction.

### Follow-up diagnosis — 2026-12-29

The owner subsequently authorized additional Math Tutor test questions within a total 20 ₽ limit. The local key, model-list endpoint and OpenAI SDK model-list call succeeded through the tunnel. Provider metadata lists `tools`, `max_tokens` and `response_format` among supported parameters. Temporary instrumentation in `/tmp` recorded only response shape, safe error category and token counts; it did not alter repository code or retain model text. The tunnel was local and the credential never entered the VPS.

| UTC time | Diagnostic request | Redacted observation | Result |
|---|---|---|---|
| 06:00:27 | Current 128-token cap | One model request, zero tools, 2106 ms, `invalid_response`; API `200` safe `fallback`; usage/cost `null`. | Fails live gate |
| 06:01:29 | Current 128-token cap with HTTP shape capture | Provider HTTP `200`, one choice, empty text, no tool calls, usage object present; adapter `invalid_response`, API safe `fallback` after one request, 2517 ms. | Fails live gate; empty provider message confirmed |
| 06:02:22 | Temporary 512-token cap | First provider answer selected one allowlisted `analyze_equation` call (189 output tokens, 165 reasoning tokens). Continuation returned text that failed the strict intent parser; two model requests, one tool, 7664 ms, reported totals 1070 input / 595 output tokens, cost `null`; API safe `fallback`. | Tool selection confirmed; final intent gate fails |
| 06:03:17 | Temporary 512-token cap with final-format classification | First answer again selected `analyze_equation` (259 output, 235 reasoning tokens). The final answer ended with a JSON object and mentioned `intent`, but did not begin as one JSON object and was not parseable as a whole; two model requests, one tool, 5920 ms, totals 1140 input / 642 output tokens, cost `null`; API safe `fallback`. No model text was retained. | Confirms strict final-format mismatch |

The model's observed reasoning before a tool call exceeded 128 output tokens, so the current cap can produce an empty answer. Raising the cap temporarily enabled real tool selection, but did not yield a strict final JSON intent. These observations identify two separate compatibility gaps; they do not justify weakening the parser or displaying raw model text. Task 1.1 remains unchecked. Actual provider charge for the attempts with missing usage remains unknown; stop exploratory calls and revise the change plan before any product-code fix or acceptance rerun.

### Token-cap correction — 2026-12-29

The owner asked for a higher limit while aiming to keep a learner question around 0.10 ₽. The published Polza tariff for `deepseek/deepseek-v4.1-flash-1214` on this date was 12.41 ₽ per million input tokens and 49.65 ₽ per million output tokens (`https://polza.ai/models/deepseek/deepseek-v4.1-flash-1214`). At those rates, the two observed 512-cap diagnostics calculate to about 0.042820 ₽ (1070 input / 595 output) and 0.046023 ₽ (1140 input / 642 output). A hypothetical two-request question using the full 512 output tokens each and 2000 input tokens total would calculate to 0.075662 ₽. This is a tariff estimate, not a hard billing ceiling: input usage, provider pricing and actual charges can vary, and no account billing was inspected.

The Math Tutor question constant and its two focused offline assertions now use 512; the generic LLM setting and separate demo-model smoke remain unchanged. `UV_CACHE_DIR=/tmp/feature037-uv-cache uv run --offline python -m unittest tests.test_math_tutor_questions -q`: 27 passed. Focused `ruff check`: passed. `openspec validate feature-037-math-tutor-question-qa --strict`: passed. No provider request was made for this code change. The final JSON-format incompatibility remains; live task 1.1 stays open.

### JSON-mode diagnostic — 2026-12-29

With the owner's existing 20 ₽ test ceiling, one local TestClient question sent a normal first request at 512 tokens and requested JSON-object format on the continuation through temporary instrumentation only. It returned `200` `explanation`, `degraded=false`, one real `analyze_equation` tool call, two model requests, one revision/turn consumed and 4,531 ms. Provider-reported totals were 1,062 input and 353 output tokens, estimated at about 0.0307 ₽ at the published tariff; actual charge remains unknown. The final content was one parseable JSON object with one `intent` key; no model text, question, root, equation, secret, token, cookie or identifier is recorded here. This confirms the compatibility approach but does not yet verify the unmodified production adapter path.

### Final implementation and acceptance — 2026-12-29

Candidate: uncommitted changes on `feature-037-math-tutor-question-qa` after base commit `a73ef7e`; local TestClient and development key through a temporary VPS SOCKS tunnel, with no database access or production activation. The unchanged product path (no temporary JSON instrumentation) returned `200` `explanation`, `degraded=false`, one model-selected allowlisted `analyze_equation` call and one valid strict JSON intent after two model requests. One turn/revision was consumed; duration was 5,029 ms, provider-reported usage was 1,049 input / 447 output tokens, and application cost remained `null`. At the published tariff this is an estimated 0.0352 ₽, not a verified charge. No provider text or private values were recorded in the change. The previously recorded disabled-LLM degraded case remains PASS with a following hint.

Offline verification: `uv run --offline pytest --noconftest tests/test_llm_contract.py tests/test_llm_adapter.py -q` with explicit fake/disabled LLM environment: 137 passed. `uv run --offline python -m unittest tests.test_math_tutor_questions -q`: 27 passed. `uv run --offline python -m unittest tests.test_math_tutor_question_api -q`: 8 passed with scripted providers. Focused Ruff and strict OpenSpec validation passed. The first adapter run without an explicit environment inherited the local enabled setting and failed an environment-dependent disabled-provider assertion; the corrected run passed. No test contacted a provider or database.
