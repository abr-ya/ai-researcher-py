# Tasks

## 1. Capture live baseline and rollback evidence

- [ ] 1.1 Before changing the hosted demo, record the current served demo SHA, the previous published demo SHA, the running API container digest, the database revision, and `/health/ready`; verify these identities against the latest release evidence and published version directories.
- [ ] 1.2 Roll the demo back to the previous published full SHA through the documented restricted channel; verify `/demo/manifest.json` identifies the requested SHA, the demo page responds successfully, the API digest and database revision match the baseline, and `/health/ready` reports ready. Record redacted actual results and evidence.

## 2. Restore the current demo and close MT20

- [ ] 2.1 Restore the original current demo full SHA through the documented restricted channel; verify the served manifest and demo page identify/respond for that SHA, and recheck unchanged API digest, database revision, and ready health. Record redacted actual results and evidence.
- [ ] 2.2 Update the Math Tutor MT20 ledger and progress/backlog references with the completed live evidence and PASS only if both rollback and restore checks pass; verify `ops-028` still contains the deferred extended QA and no deferred item is represented as an `ops-022` gate.

## Workflow follow-up

- Archive after every tracked task is verified and the owner approves the archive-stage commit.
