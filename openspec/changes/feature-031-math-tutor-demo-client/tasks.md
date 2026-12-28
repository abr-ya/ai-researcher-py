# Tasks

## 1. Math demo client contract

- [ ] 1.1 Add a typed client for create, read, and message on the relative demo Math routes, with bounded response parsing and safe status classification; verify targeted offline client tests cover successful snapshots, malformed bodies, 401/suspended, 404, 409, 429, and 503.
- [ ] 1.2 Verify request tests assert same-origin credentials, exact `X-Math-Session-Token` use after creation, current `expected_revision`, and absence of browser `X-API-Key`, token URLs, and persistence calls.

## 2. Exercise screen

- [ ] 2.1 Add the signed-in exercise view for level selection, creation, current/initial equation, step, hint, question fallback, feedback, remaining turns, solved state, and new exercise; verify offline interaction tests for create, wrong/accepted/solved steps, two hints, fallback label, and disabled/limit states.
- [ ] 2.2 Add accessible pending, status, and error presentations with labelled keyboard-operable controls and escaped text rendering; verify client tests for duplicate-submit blocking, markup-like response text, and no fabricated answer.
- [ ] 2.3 Update `demo/README.md` with the local Math exercise flow, memory-only token, and development commands; verify `npm test` and `npm run build` in `demo/`.

## 3. Recovery and access changes

- [ ] 3.1 Reconcile 409 and ambiguous message failures with one GET and no automatic replay; clear unavailable sessions and offer a new exercise; verify offline tests for stale revision, uncertain success, expiry/restart, and deliberate retry.
- [ ] 3.2 Clear Math state on sign-out, suspension, revocation, and reload, ignoring late responses; verify offline tests for each access transition and no cross-tester display leak.
- [ ] 3.3 Verify the existing fixed smoke and tester login behavior still passes `npm test`, and inspect the production build for browser credentials and Math token persistence.

## 4. Local pilot gate

- [ ] 4.1 Run a protected local/dev browser exercise through the existing gateway with an active tester: create, incorrect/equivalent step, hint, fixed question fallback, solved/new exercise, conflict or expiry recovery; record environment, command or steps, and redacted results in this file. No model or hosted release is required.
- [ ] 4.2 Run `openspec validate feature-031-math-tutor-demo-client --strict`, record the final client test/build and browser-pilot evidence, and update the MATH-008 product todo only after its verified outcome.

## Workflow follow-up

- Archive after all tasks and the repository's review gates are complete; update the backlog row to Done then.
