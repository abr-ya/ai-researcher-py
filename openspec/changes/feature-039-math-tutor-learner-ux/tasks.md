# Tasks

## 1. Preflight and learner UX foundation

- [x] 1.1 Record the read-only UX-001 preflight: inspect `demo/src` React/TypeScript client, `mathTutorClient.ts`, tester auth/session gateway, `demo-client`/`math-tutor-demo-access` specs, CI/release workflow and current v0.1 status; confirm MT20/`ops-022` and `feature-038` remain pending and split hosted UX-008–009 into a follow-up. Verification: preflight findings are recorded in `design.md` Context and D8, baseline `npm test` (`54` passed), `npm run build` and `uv run --offline ruff check .` passed on 2026-12-31.
- [ ] 1.2 Define the learner view model and presentational component boundaries in `demo/src/` (`LearnerHome`, `EquationDisplay`, `StepForm`, `SessionTimeline`, `TutorHelp`, `CompletionPanel`, `RecoveryState`, secondary technical view) while reusing `mathTutorClient.ts` and keeping API calls/verdicts server-owned. Verification: `npm run build` succeeds and the existing client/API tests still pass after import adaptation.
- [ ] 1.3 Update `MathTutorPage` and `MathExercise` composition for the explicit home/workspace/completion/recovery views, preserve session restore/sign-in/sign-out/suspension callbacks, and isolate technical model smoke behind a secondary technical control. Verification: existing auth and model-smoke tests pass (adapted to the new navigation), and learner default view contains no technical-smoke panel.

## 2. Learner home and exercise workspace

- [ ] 2.1 Implement the protected learner home with welcome copy, three supported difficulty choices, one clear start action, loading/disabled states and safe creation errors. Verification: Vitest/jsdom tests cover each supported level payload, duplicate-create prevention and unavailable/disabled/limit errors; `npm test` passes.
- [ ] 2.2 Implement the exercise workspace with escaped original/current equations, one focused step input, server-returned feedback, remaining-turn/status display and an in-memory chronological timeline for accepted, incorrect, unsupported and no-progress steps. Verification: component tests prove only accepted/solved snapshots change `current_equation`, rejected attempts remain distinct in the timeline and no client-side verdict is computed; `npm test` passes.
- [ ] 2.3 Implement the dedicated Hint and Ask Tutor actions with pending state, limit and degraded/fallback presentation, reviewed intent messages and no answer/raw-model leakage. Verification: tests cover hint level/limit, explanation/refusal/off-topic/fallback responses, pending duplicate protection and incorrect-step progress preservation; `npm test` passes.

## 3. Completion, next exercise and recovery

- [ ] 3.1 Implement the server-confirmed completion panel with success copy, solved equation, next-exercise action and an accessible in-page confirmation before discarding active work on restart/new exercise. Verification: tests cover solved-only completion, terminal session message lockout, next-exercise creation, cancel/confirm restart behavior and cleared previous token/timeline; `npm test` passes.
- [ ] 3.2 Implement clear recovery states for 409/stale revision, ambiguous mutation, expired/lost session, disabled/429/503 creation, suspension/sign-out and late prior-session responses while retaining read-before-deliberate-retry semantics. Verification: mocked-failure tests prove no automatic replay, no invented state, old-session responses are ignored and recovery actions lead back to a safe home/new-exercise state; `npm test` passes.

## 4. Responsive, accessibility and technical separation

- [ ] 4.1 Add plain responsive CSS and semantic/accessibility behavior for learner home, workspace, help, timeline and completion: 320/390/768 px and desktop layout, help before growing history on phones, readable wrapping equations with no horizontal overflow, visible focus and status/alert announcements. Verification: DOM/role tests cover labels, keyboard-operable controls and status/alert regions; local browser checks at 320/390/768 px and desktop are recorded in the change verification notes.
- [ ] 4.2 Preserve the technical fixed-model-smoke module in a clearly labeled secondary view, keep development fixtures development-only, and ensure learner-facing views contain no technical-sprint label, token count, cost or raw JSON. Verification: existing fixed-smoke tests plus a test that the default learner views hide technical labels/usage; production build passes.
- [ ] 4.3 Update `demo/README.md` for the learner journey, technical view, local checks and limitations (including that hosted v0.2 release waits for v0.1 closure). Verification: documented commands match `demo/package.json` and Markdown links/paths resolve.

## 5. Local UX acceptance

- [ ] 5.1 Run offline client regression and production build: `npm ci`, `npm test`, `npm run build`; inspect built assets for credentials and `localStorage`/`sessionStorage` use and confirm development-only fixtures are absent. Verification: all commands pass, asset scan is clean and results are recorded in the change verification notes.
- [ ] 5.2 Run local integration checks against the existing protected demo flow (disposable PostgreSQL and local backend, two-tester/session-isolation check) and record observed pass/fail without touching Neon or the VPS. Verification: local commands and redacted outcomes are recorded; Research/Movie/API behavior is unchanged and existing offline Python regressions remain green.
- [ ] 5.3 Finalize the local UX acceptance matrix/evidence (UX-001–007, UX-T01–T10) in the change verification notes, update v0.2 progress/backlog references and run `openspec validate feature-039-math-tutor-learner-ux --strict`. Verification: validation passes, every tracked task has verification evidence, and UX-008/UX-009/UX-T11/UX-T12 remain explicitly pending for the hosted follow-up.

## Workflow follow-up

- Archive this change only after all local UX tasks are complete, local evidence is recorded and the owner approves; do not claim hosted learner acceptance or v0.2 release here.
- After v0.1 release closure (`ops-022` including MT20 evidence, `ops-025`, `feature-038`) and separate owner approval, propose the follow-up hosted UX release change for UX-008–UX-009 (selective demo deployment, protected HTTPS learner journey, tester handoff, UX-T11/UX-T12 observation).
- Keep `feature-038-math-tutor-demo-release`, `ops-022`, `ops-025` and `ops-028` Proposed until their own approved changes run; keep the Math Tutor v0.1 acceptance ledger unchanged.
