# Design

## Context

See `proposal.md` for the motivation and the delta spec for the verification contract. `ops-012` recorded the first automatic release at SHA `c5ed814a3588a0a7d80e8dbdcd8a1c750babc415`, digest `sha256:a9e816e75891b21517a94d9844b698e9baebdebbc45f55379740a76305dcba27`, with 8 s build, 4 s push, 9.7 s VPS pull and 145 s from CI creation to HTTPS smoke. The repository already has a short Docker gate (`ops/tests/deploy-check.sh --core`), an extended matrix in the same script, and focused workflow/trigger tests. `manual-008` remains pending. The extended harness uses fixed local ports 8000, 5433 and 55000 and replaces only its named Compose projects; it must run on a non-production Linux Docker host after a port/project preflight.

## Goals / Non-Goals

**Goals:**

- Confirm a later real automatic release against the baseline using the exact CI, publish, digest, host state and HTTPS evidence.
- Exercise the existing guarded path's rerun and failure behavior with disposable services, then record a compact pass/fail matrix and remaining limits.
- Make the recovery and credential-rotation instructions actionable from the observed failure states.

**Non-Goals:**

- Synthesize a `master` push or cause a production failure just to obtain evidence.
- Rebuild the deployment workflow, change the public API or alter database schema.

## Decisions

### Use an already completed second release if it can be proved

Inspect the first eligible `master` run after the `ops-012` baseline, beginning with the merge of `ops-012`. Match CI head SHA, successful publication, digest, deploy summary and current or historical host release record. Confirm public HTTPS smoke and, when possible, the running digest. If the host has since moved to a newer release, use its durable deploy log and verify the current release separately. A run without enough identity or host evidence does not satisfy this gate; wait for the next authorized normal release. This uses actual release behavior without a synthetic production change.

### Use the existing disposable harness and focused tests

Run the short core gate first to close `manual-008`, then the full `ops/tests/deploy-check.sh` matrix. Its Docker registry, PostgreSQL and TLS proxy exercise the real `ops/deploy.sh`; it already covers idempotency, pull failure, schema gate, smoke failure, rollback failure, interruption, state reconciliation and retention. Use `tests/test_release_trigger.py` for stale SHA and unreachable remote checks and `tests/test_release_workflow.py` for unavailable SSH and failure reporting. Extend a focused test or the harness only if an acceptance case is truly missing; do not duplicate checks. Record separate results because the Docker harness does not exercise GitHub's real SSH Environment.

### Keep production checks read-only

Read GitHub run evidence, inspect the VPS release state/log and run the existing maintenance smoke. Do not execute the disposable harness on the shared VPS. The release comparison records absolute times and differences from the baseline; differences are descriptive, not an alert threshold based on two samples. Distinguish cached and downloaded pulls and note that code changes and GitHub cache state affect comparisons.

## Risks / Trade-offs

- [The local Docker daemon or fixed harness ports are occupied] → Preflight access, ports and Compose project names; run the matrix only in a disposable host context and record any environmental blocker.
- [A later release exists but its private GitHub summary or VPS log is inaccessible] → Use available public workflow timestamps for partial evidence, leave the live verification gate open and seek operator evidence; do not infer success from a green job alone.
- [The full matrix exposes a release-path defect] → Fix within this change only if isolated and bounded, add a focused regression check, rerun the affected gate; track broader redesign separately.
- [Two releases have different code/build cache conditions] → Report raw metrics and conditions without treating a single difference as a regression trend.

## Migration Plan

No migration or rollout is required for verification and documentation. Any bounded fix to tracked release code follows the normal CI, proposal-approved commit and verified `master` release path. The guarded manual digest route and current production image remain available during this work.
