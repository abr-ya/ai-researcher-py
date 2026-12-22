# Tasks

## 1. Reproducible client module

- [x] 1.1 Create `demo/` with React, TypeScript, Vite, minimal scripts, and a committed npm lockfile; verify `npm ci` and `npm run build` succeed from `demo/` without API or LLM credentials.
- [x] 1.2 Document the exact local install, development, check, and build commands in `demo/README.md`; verify each documented command runs as written on the build host.

## 2. Math Tutor technical page

- [x] 2.1 Implement the labeled page and fixture-driven idle, pending, result, and failure states; verify focused offline client tests cover transitions, sample labeling, unknown usage, and recovery to idle.
- [x] 2.2 Keep the future API boundary same-origin and the client secret-free; verify a production build and inspection find no API key, provider credential, tester credential, or browser `X-API-Key` handling.

## 3. Continuous check and integration

- [x] 3.1 Add a secret-free frontend CI check using the lockfile while preserving existing Python checks; verify the workflow configuration and the client check/build commands locally.
- [x] 3.2 Run the focused client checks, production build, and existing CI workflow contract test; record exact commands and results in this file's verification section and confirm the Python API image has no new frontend dependency.

## Workflow follow-up

- After implementation, review and archive this change under the repository OpenSpec workflow, then update TUI-001 and the backlog with verified evidence.

## Verification

- 2026-12-22 — From `demo/`, `npm ci && npm run build` — PASS. User-provided production build output: Vite 8.4.4, 14 modules transformed, `dist/index.html` and JS asset generated, build completed in 131 ms.
- 2026-12-22 — Test runner versions matched to the scaffold: `vitest@5.1.2` (peer `vite ^8.0.0`), `@testing-library/react@16.3.3` (peer `react ^19.0.0`), `@testing-library/dom@10.4.2`, `jsdom@31.3.0`, all installed with `npm install --save-dev --save-exact` and recorded in `package-lock.json`. Local Node v24.19.0.
- 2026-12-22 — Every command documented in `demo/README.md` ran as written from `demo/`: `npm ci` — PASS (lockfile install, 0 vulnerabilities); `npm run dev` — PASS (Vite 8.4.4, ready in 146 ms, page served at http://127.0.0.1:5173 and fetched with curl); `npm test` — PASS (1 file, 5 tests, vitest 5.1.2); `npm run build` — PASS (`tsc -b` + Vite, 16 modules, `dist/` assets, built in ~113–136 ms).
- 2026-12-22 — `npm test` covers: technical label + fixed question without a model-answer claim, idle→pending transition, sample result with fixture usage (`prompt 214` / `completion 96`) and «примерные данные» labeling, unknown usage shown as «неизвестно», failure state with recovery back to idle — 5/5 PASS.
- 2026-12-22 — Production bundle inspection (`grep -ro` over `demo/dist/`): 0 matches for `X-API-Key`, `API_KEY`, `sk-`, `polza`, `DATABASE_URL`, `Bearer `, `apiKey`; 0 matches for the dev-only fixture selector («Предпросмотр состояний», «Выбор фикстуры» — stripped by `import.meta.env.DEV`); `grep -rn 'VITE_'` over source — 0 matches. The client is secret-free and the future API boundary stays same-origin-relative (no absolute origins anywhere in `demo/`).
- 2026-12-22 — CI: added the secret-free `demo-client` job to `.github/workflows/ci.yml` (`actions/checkout@v7.0.1`, `actions/setup-node@v7.2.0`, `node-version: "24"`, then `npm ci`, `npm test`, `npm run build` with `working-directory: demo`); the Python `checks` job is untouched. `tests/test_ci_workflow.py` extended with `test_the_demo_client_job_installs_from_the_lockfile_and_needs_no_service` and `test_the_demo_client_job_carries_no_secret`, and the pinning test now covers both jobs' actions.
- 2026-12-22 — Full Python verification from the repository root: `docker compose -f docker/compose.test.yml up -d`, `TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test' uv run ruff check .` — PASS ("All checks passed!"); same `uv run pytest -q` — **731 passed** in 27.85 s (includes the extended CI workflow contract); `docker compose -f docker/compose.test.yml down` — clean teardown.
- 2026-12-22 — Python boundary intact: `git status` shows no change to `docker/Dockerfile`, `pyproject.toml`, or `uv.lock` — the API image gains no frontend dependency. `demo/node_modules/` added to `.gitignore`.
