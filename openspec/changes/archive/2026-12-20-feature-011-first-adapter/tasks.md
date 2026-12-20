# Tasks

## 1. Provider qualification and configuration

- [x] 1.1 Re-check ADR 0001's primary model availability, gateway error vocabulary, published prices, and a realistic request timeout without exposing credentials; record dated evidence or amend the ADR and this plan before adapter work. Verify the record names the checked model, endpoint, price date, and any `NOT_RUN` live probes.
- [x] 1.2 Add the declared LLM settings and validation to `app/core/config.py`, including disabled startup and masked key; verify focused `tests/test_config.py` cases cover defaults, valid and invalid enabled configurations, empty `.env.example` defaults, and secret masking.
- [x] 1.3 Update `.env.example` with all LLM variables and their meanings; verify every declared setting appears there without a real credential and `uv run ruff check .` passes.

## 2. Real provider adapter

- [x] 2.1 Add the `openai` runtime dependency to `pyproject.toml` and `uv.lock`; verify `uv sync --locked` succeeds and the existing SDK-free `app/core/llm.py` imports without provider-specific types.
- [x] 2.2 Implement `app/core/llm_polza.py` and its settings-based factory with a finite deadline, `max_retries=0`, disabled guard, and explicit `close()`; verify mocked-transport tests prove no network client is built when disabled and the client closes without a call.
- [x] 2.3 Map request messages and optional parameters, normalize one successful completion and reported metadata, and reject unusable responses; verify `tests/test_llm_adapter.py` through the real SDK with mocked HTTP covers the request body, provider/model, usage, missing metadata, duration, and malformed responses.

## 3. Safe failures and integration verification

- [x] 3.1 Map authentication, rate limiting, invalid request, timeout, connection/server, and unexpected failures to the existing safe categories; verify mocked-transport tests assert the category, absence of keys/raw body in messages, finite timeout, and exactly one upstream attempt.
- [x] 3.2 Run `uv run ruff check .`, the focused adapter/configuration/contract tests, and the full isolated PostgreSQL suite; verify existing Research, health, and error-contract tests pass and record any environment-limited check as `NOT_RUN`.
- [x] 3.3 With a development-only provider credential and a pre-set small spend budget, run one short manual generation through the adapter and record redacted result, actual model, usage if reported, duration, and outcome; verify no key or raw response enters the record. Do not mark this task complete if the live check is `NOT_RUN`.

## Workflow follow-up

- Submit planning and implementation stages for the repository's per-stage commit approval.
- Archive the change only after all tracked tasks and required review gates are complete; then mark its backlog row `Done`.

## Verification

| Check | Result |
|---|---|
| 1.1 dated re-verification (2026-12-20, before the adapter) | Through a SOCKS tunnel on the VPS, development key kept on the host: `GET /api/v1/models` answered `200` with 381 models and `deepseek/deepseek-v4.1-flash-1214` present (1M context, 944K output); the model page published 2,43 ₽ input / 12,15 ₽ output per 1M (was 12,15 / 48,59 on 2026-12-14); errors unchanged — `AuthenticationError` 401 `UNAUTHORIZED`, `BadRequestError` 400 `BAD_REQUEST`, `APITimeoutError`; one 2,06 s call answered `Paris`, usage 40→18. Recorded in ADR 0001 §Re-verification |
| 1.2–1.3 settings and `.env.example` | `uv run pytest tests/test_config.py -q` — `36 passed`: defaults, disabled without a credential, blank example values, valid and invalid enabled configurations, temperature bounds, masking (repr and validation error), every LLM variable present in `.env.example` |
| dependency (2.1) | `uv add openai` pinned `openai 3.74.1` (and pulled `httpx2`); `uv add --dev httpx2`; `uv sync --locked` — `Checked 50 packages`; `app/core/llm.py` still imports without SDK types |
| adapter tests (2.2–3.1) | `uv run pytest tests/test_llm_adapter.py -q` — `31 passed` through the real SDK and `httpx2.MockTransport`: body (model preserved, messages, `max_tokens`, optional temperature), provider/model/usage/duration, first usable choice, missing metadata unknown, unusable bodies and invalid JSON → `INVALID_RESPONSE`, statuses 401/403/400/422/429/500/503 mapped safely with no raw body or key and no `__cause__`, timeout/connect/unexpected transport mapped safely, one upstream attempt per call, disabled factory builds no client, configured client options (`timeout`, `max_retries=0`), close without a call, context manager |
| contract tests | `uv run pytest tests/test_llm_contract.py -q` — `28 passed`; combined adapter/config/contract run: `95 passed` |
| 3.2 full suite | `uv run pytest -q` against the `postgres:17-alpine` test container — `384 passed in 26.85s` |
| 3.2 lint | `uv run ruff check .` — `All checks passed!` |
| 3.3 live adapter call (2026-12-20) | One short generation through `create_llm_provider` over the SOCKS tunnel: outcome success, `provider=polza`, `actual_model=deepseek/deepseek-v4.1-flash-1214`, `finish_reason=stop`, `usage` 43 input / 26 output tokens, `duration_ms=2269`, content `The capital of France is Paris.`, ≈0,00042 ₽ at the 2026-12-20 price. The development key stayed in the local `.env`, was never printed or sent to the VPS, and direct access to polza.ai from the build host timed out |
| OpenSpec | `openspec validate feature-011-first-adapter --strict` — valid |
