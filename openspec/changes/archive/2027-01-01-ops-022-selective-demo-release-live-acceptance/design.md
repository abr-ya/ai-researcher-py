# Design

## Context

The rollback operation and selective state artifacts are already installed and seeded, and prior live acceptance recorded the current API and demo identities. The React release runbook documents the restricted `rollback <sha>` channel, HTTPS manifest/page checks, and component isolation. This change only captures the bounded remaining live evidence; no code or system requirement changes are needed.

## Goals / Non-Goals

**Goals:** Execute one rollback to the recorded previous published demo SHA, verify demo and API/database invariants, restore the current demo SHA, and transfer the resulting evidence to the MT20 acceptance row.

**Non-Goals:** Exercise every selective-release combination or failure path, change deployment configuration, or alter the product release state.

## Decisions

- Use the existing restricted rollback command and runbook checks. This tests the production channel actually used by operators; a local simulation would not satisfy the live acceptance gate.
- Capture baseline identities before rollback: current served demo manifest SHA, prior published demo SHA, and running API container digest. Abort if the expected identities cannot be established or if the target is not the previously published demo.
- After rollback, verify the served manifest matches the prior SHA, the demo page responds successfully, the API digest is unchanged, and `/health/ready` reports ready. Then restore the original current demo SHA and repeat the same checks against it.
- Treat a failed verification as a failed task, preserve the observed state, and follow the documented recovery path before claiming success. Do not retry by changing API/database state.
- Record only redacted operational evidence in this change and link it from the Math Tutor MT20 row; do not duplicate secrets, credentials, cookies, tester identifiers, or private interaction data.
- Keep unrelated failure/recovery, component-selection, cleanup, retention, and readiness sign-off checks in `ops-028`.

## Risks / Trade-offs

- [The hosted demo may change between baseline capture and rollback] → Use exact full SHAs, capture immediately before the operation, and stop if the manifest no longer matches the captured current SHA.
- [Rollback or restore verification may fail] → Do not claim MT20 PASS; use the documented restricted channel and runbook recovery path, then record the actual outcome.
- [The API invariant may be measured incorrectly] → Capture the running container image digest before and after each switch and check readiness independently.
