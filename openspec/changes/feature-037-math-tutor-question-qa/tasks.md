# Tasks

## 1. Budgeted live model smoke

- [ ] 1.1 Run the one budgeted live question smoke with an owner-approved development key (never CI): create a direct Math Tutor session with `LLM_ENABLED=true`, send one concept question, and confirm the provider makes an actual model-selected `analyze_equation` call followed by a valid reviewed intent in the final `session.last_feedback` (MT09/MT18 live part; a fabricated trace is insufficient).
- [x] 1.2 Run one degraded case (forced provider timeout or `LLM_ENABLED=false`) and confirm `200` with `code="fallback"`, `degraded=true`, one turn and revision consumed, and that a following step or hint still works.
- [x] 1.3 Record redacted evidence in this change's verification section: date, commit SHA, provider base URL, model, request/tool counts, duration, provider-reported usage (or `null`), cost (`null`), outcome and no question text, prompt, completion, root, equation, token, cookie, secret, tester id or session id. Keep the change open and open a separate fix if the live check fails.

## 2. Close-out

- [ ] 2.1 Update the related manual-testing backlog row and `feature-030`/product references only after the checks above have verified evidence; archive this change with all tasks checked.

## Verification — 2026-12-29

Base SHA: `164dad3f0f485d1e00dfe63794a59afebd9f83ae`. Environment: local FastAPI `TestClient`, direct Math Tutor API, one process, no database access or production activation. A temporary SSH SOCKS tunnel provided network access through the VPS; the provider credential stayed local. Provider: `polza`, base URL `https://polza.ai/api/v1`, model `deepseek/deepseek-v4.1-flash-1214`. The owner approved one budgeted live question with a ceiling of 20 ₽. No automatic retry was made.

| Check | Redacted actual result | Status |
|---|---|---|
| Degraded case, `LLM_ENABLED=false` | 2026-12-29 05:51:31 UTC; create `201`, question `200`; `fallback`, `degraded=true`; revision +1, remaining messages -1; 0 model requests, 0 tool calls, 0 ms; usage `null`, cost `null`; next hint `200`/`hint`. | PASS (task 1.2) |
| One live concept question, `LLM_ENABLED=true` | 2026-12-29 05:51:50 UTC; create `201`, question `200`; `fallback`, `degraded=true`; revision +1, remaining messages -1; 1 model request, 0 tool calls, 2037 ms; provider usage `null`, cost `null`. No model-selected `analyze_equation` or reviewed final intent was observed. | FAIL (task 1.1 remains open) |
| Free connectivity checks after the failed question | Authenticated model-list GET `200`; configured model present; SDK transport model-list GET `200` through the same tunnel. These checks do not identify the generation failure category. | PASS for connectivity only |

The one permitted paid attempt is exhausted. Actual provider charge is unknown because usage was not reported; `cost=null` is not a zero-cost claim. No question text, prompt, completion, root, equation, token, cookie, secret, tester id or session id is recorded. Keep this change open; `bug-001-math-tutor-live-question-fallback` is the proposed separate diagnosis/fix. Do not retry the provider without another budget decision.
