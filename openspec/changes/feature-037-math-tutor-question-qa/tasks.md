# Tasks

## 1. Budgeted live model smoke

- [ ] 1.1 Run the one budgeted live question smoke with an owner-approved development key (never CI): create a direct Math Tutor session with `LLM_ENABLED=true`, send one concept question, and confirm the provider makes an actual model-selected `analyze_equation` call followed by a valid reviewed intent in the final `session.last_feedback` (MT09/MT18 live part; a fabricated trace is insufficient).
- [ ] 1.2 Run one degraded case (forced provider timeout or `LLM_ENABLED=false`) and confirm `200` with `code="fallback"`, `degraded=true`, one turn and revision consumed, and that a following step or hint still works.
- [ ] 1.3 Record redacted evidence in this change's verification section: date, commit SHA, provider base URL, model, request/tool counts, duration, provider-reported usage (or `null`), cost (`null`), outcome and no question text, prompt, completion, root, equation, token, cookie, secret, tester id or session id. Keep the change open and open a separate fix if the live check fails.

## 2. Close-out

- [ ] 2.1 Update the related manual-testing backlog row and `feature-030`/product references only after the checks above have verified evidence; archive this change with all tasks checked.
