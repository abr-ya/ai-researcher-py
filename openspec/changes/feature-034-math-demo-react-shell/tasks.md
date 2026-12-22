# Tasks

## 1. Reproducible client module

- [x] 1.1 Create `demo/` with React, TypeScript, Vite, minimal scripts, and a committed npm lockfile; verify `npm ci` and `npm run build` succeed from `demo/` without API or LLM credentials.
- [ ] 1.2 Document the exact local install, development, check, and build commands in `demo/README.md`; verify each documented command runs as written on the build host.

## 2. Math Tutor technical page

- [ ] 2.1 Implement the labeled page and fixture-driven idle, pending, result, and failure states; verify focused offline client tests cover transitions, sample labeling, unknown usage, and recovery to idle.
- [ ] 2.2 Keep the future API boundary same-origin and the client secret-free; verify a production build and inspection find no API key, provider credential, tester credential, or browser `X-API-Key` handling.

## 3. Continuous check and integration

- [ ] 3.1 Add a secret-free frontend CI check using the lockfile while preserving existing Python checks; verify the workflow configuration and the client check/build commands locally.
- [ ] 3.2 Run the focused client checks, production build, and existing CI workflow contract test; record exact commands and results in this file's verification section and confirm the Python API image has no new frontend dependency.

## Workflow follow-up

- After implementation, review and archive this change under the repository OpenSpec workflow, then update TUI-001 and the backlog with verified evidence.

## Verification

- 2026-12-22 — From `demo/`, `npm ci && npm run build` — PASS. User-provided production build output: Vite 8.4.4, 14 modules transformed, `dist/index.html` and JS asset generated, build completed in 131 ms.
