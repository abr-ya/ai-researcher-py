# Tasks

## 1. Atomic demo session admission

- [ ] 1.1 Add a three-session per-tester cap to the existing session store, preserving the direct and global limits; verify unit cases for two owners, expiry freeing a slot, and concurrent creation admitting at most three.
- [ ] 1.2 Give per-tester quota exhaustion a dedicated store outcome distinct from global capacity; verify focused unit assertions for both outcomes without relying on a router.

## 2. Protected demo operations

- [ ] 2.1 Add a thin demo router for create, read, and message with shared Math schemas, active tester ID/audience binding, the existing API-key dependency, and exact 200 suspended notices; map tester quota to the published 429 envelope and verify a focused create → read → step → hint → question fallback flow, suspension, and quota case.
- [ ] 2.2 Add the exact allowed-Origin setting and enforce it on both demo mutations, failing closed when unset; verify accepted configured localhost/HTTPS origin and missing/foreign origin with no state change.
- [ ] 2.3 Extend private-response handling to every demo Math success and error; verify no-store and safe bodies for token/owner/audience failures, missing key/cookie, revocation, invalid input, quota and disabled flag.
- [ ] 2.4 Document the demo routes, quota, Origin configuration, and local smoke request in the Math API guide, `.env.example`, and deployment guidance; verify those files agree with the spec and contain no real secret.

## 3. Focused integration gate

- [ ] 3.1 Run targeted store and demo API tests against the disposable test database, Ruff, and strict OpenSpec validation; record commands/results here. Do not run a provider, browser, Neon, or VPS check for this gateway-only gate.
- [ ] 3.2 Add a dated evidence/result entry for the gateway portion of MATH-008 to `mvp-0.1-todo.md`; leave its product checkbox open until `feature-031` supplies the React screen. Verify the backlog and todo agree on remaining work.

## Workflow follow-up

- Seek the project's separate approval before each commit stage.
- Sync and archive after implementation and verification, then mark the OpenSpec backlog row Done.
