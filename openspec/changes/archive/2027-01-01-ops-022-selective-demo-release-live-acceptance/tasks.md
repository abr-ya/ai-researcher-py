# Tasks

## 1. Capture live baseline and rollback evidence

- [x] 1.1 Before changing the hosted demo, record the current served demo SHA, the previous published demo SHA, the running API container digest, the database revision, and `/health/ready`; verify these identities against the latest release evidence and published version directories.
- [x] 1.2 Roll the demo back to the previous published full SHA through the documented restricted channel; verify `/demo/manifest.json` identifies the requested SHA, the demo page responds successfully, the API digest and database revision match the baseline, and `/health/ready` reports ready. Record redacted actual results and evidence.

## 2. Restore the current demo and close MT20

- [x] 2.1 Restore the original current demo full SHA through the documented restricted channel; verify the served manifest and demo page identify/respond for that SHA, and recheck unchanged API digest, database revision, and ready health. Record redacted actual results and evidence.
- [x] 2.2 Update the Math Tutor MT20 ledger and progress/backlog references with the completed live evidence and PASS only if both rollback and restore checks pass; verify `ops-028` still contains the deferred extended QA and no deferred item is represented as an `ops-022` gate.

## Workflow follow-up

- Archive after every tracked task is verified and the owner approves the archive-stage commit.

## Verification

- 2027-01-01, task 1.1, owner-provided read-only VPS preflight: current symlink and served manifest both identify demo SHA `12513212192bde4ec432620dd7a433c681fe6f96` (`published_at=2026-12-31T17:17:11Z`). The immediately previous published version is `fa9e549b235e1e4492a4d00a44b74923f3bc218d` (`published_at=2026-12-29T08:28:25Z`); the version listing also confirmed its directory exists. API image digest and image ID are `sha256:571545455d64856d931b43d3cad16008eddb4ebd11ca35981315b31e65ef936e`, restart count `0`; Alembic reports `20261226_0001 (head)`; `/health/ready` returned `{"status":"ready","database":"connected"}` and `/demo/login/` returned `200`. The older feature-033 record names the same API digest/revision and demo SHA `fa9e549...`; the current VPS listing supersedes that demo SHA with `125132...`. No secrets or tester data were recorded.
- 2027-01-01, task 1.2, owner-run restricted-channel rollback of `12513212192bde4ec432620dd7a433c681fe6f96` to `fa9e549b235e1e4492a4d00a44b74923f3bc218d` succeeded; the trigger reported `current -> fa9e549...`. HTTPS manifest served the requested `fa9e549...` SHA and published time `2026-12-29T08:28:25Z`; `/demo/login/` returned `200`; `/health/ready` returned `{"status":"ready","database":"connected"}`. VPS `readlink current` resolved to `versions/fa9e549...`; API image ID remained `sha256:571545455d64856d931b43d3cad16008eddb4ebd11ca35981315b31e65ef936e`, restart count `0`, and Alembic remained `20261226_0001 (head)`. No secrets or tester data were recorded.
- 2027-01-01, task 2.1, owner-run restricted-channel restore of `12513212192bde4ec432620dd7a433c681fe6f96` succeeded; the trigger reported `current -> 1251321...`. HTTPS manifest served `1251321...` with `published_at=2026-12-31T17:17:11Z`; `/demo/login/` returned `200`; `/health/ready` returned `{"status":"ready","database":"connected"}`. VPS `readlink current` resolved to `versions/1251321...`; API image ID remained `sha256:571545455d64856d931b43d3cad16008eddb4ebd11ca35981315b31e65ef936e`, restart count `0`, and Alembic remained `20261226_0001 (head)`. No secrets or tester data were recorded.
- 2027-01-01, task 2.2, verified the MT20 summary and current product references report the later `ops-022` PASS while the archived `feature-033` NOT_RUN-at-handoff evidence remains historical. `ops-028` still owns frontend-only/docs-only selective release evidence, failure/recovery drills, staging cleanup, retention and operational-readiness sign-off; none is listed as an `ops-022` gate. The separate `ops-025` post-release QA remains a prerequisite of `feature-038` under the existing product release plan.
