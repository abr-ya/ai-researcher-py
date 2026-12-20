# Tasks

## 1. Provider qualification and configuration

- [ ] 1.1 Re-check ADR 0001's primary model availability, gateway error vocabulary, published prices, and a realistic request timeout without exposing credentials; record dated evidence or amend the ADR and this plan before adapter work. Verify the record names the checked model, endpoint, price date, and any `NOT_RUN` live probes.
- [ ] 1.2 Add the declared LLM settings and validation to `app/core/config.py`, including disabled startup and masked key; verify focused `tests/test_config.py` cases cover defaults, valid and invalid enabled configurations, empty `.env.example` defaults, and secret masking.
- [ ] 1.3 Update `.env.example` with all LLM variables and their meanings; verify every declared setting appears there without a real credential and `uv run ruff check .` passes.

## 2. Real provider adapter

- [ ] 2.1 Add the `openai` runtime dependency to `pyproject.toml` and `uv.lock`; verify `uv sync --locked` succeeds and the existing SDK-free `app/core/llm.py` imports without provider-specific types.
- [ ] 2.2 Implement `app/core/llm_polza.py` and its settings-based factory with a finite deadline, `max_retries=0`, disabled guard, and explicit `close()`; verify mocked-transport tests prove no network client is built when disabled and the client closes without a call.
- [ ] 2.3 Map request messages and optional parameters, normalize one successful completion and reported metadata, and reject unusable responses; verify `tests/test_llm_adapter.py` through the real SDK with mocked HTTP covers the request body, provider/model, usage, missing metadata, duration, and malformed responses.

## 3. Safe failures and integration verification

- [ ] 3.1 Map authentication, rate limiting, invalid request, timeout, connection/server, and unexpected failures to the existing safe categories; verify mocked-transport tests assert the category, absence of keys/raw body in messages, finite timeout, and exactly one upstream attempt.
- [ ] 3.2 Run `uv run ruff check .`, the focused adapter/configuration/contract tests, and the full isolated PostgreSQL suite; verify existing Research, health, and error-contract tests pass and record any environment-limited check as `NOT_RUN`.
- [ ] 3.3 With a development-only provider credential and a pre-set small spend budget, run one short manual generation through the adapter and record redacted result, actual model, usage if reported, duration, and outcome; verify no key or raw response enters the record. Do not mark this task complete if the live check is `NOT_RUN`.

## Workflow follow-up

- Submit planning and implementation stages for the repository's per-stage commit approval.
- Archive the change only after all tracked tasks and required review gates are complete; then mark its backlog row `Done`.
