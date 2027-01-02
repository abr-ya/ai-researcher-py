# Tasks

Every step marked **owner-run** is executed by the owner on the VPS or against production
Neon; the owner pastes the redacted result back and it is recorded below (working
agreement, 2027-01-02). No step makes a provider/LLM call or enables the smoke flag.
Repo-local checks (git, openspec CLI, Ruff) are agent-run.

## 1. Baseline and logging proof

- [x] 1.1 **Owner-run, read-only baseline.** On the VPS, record the running API image digest with OCI revision label (`docker inspect ai-researcher-api-1 --format '{{.Image}} {{index .Config.Labels "org.opencontainers.image.revision"}}'`), `docker compose ps` health, `/health/ready` via `curl -s https://31.187.73.201.sslip.io/health/ready`, `uv run alembic current` from the checkout, `cat .deploy/release-state.json`, the served demo SHA via `curl -s https://31.187.73.201.sslip.io/demo/manifest.json`, and confirm `DEMO_MODEL_SMOKE_ENABLED` is off from the container settings without printing the environment. Record everything redacted (no secret, no key, no tester data). Verification: the pasted baseline is recorded under `## Verification` below, and the recorded OCI revision includes the logging fix — checked agent-run with `git merge-base --is-ancestor 77e58ee <revision>` answering yes.
- [x] 1.2 **Owner-run, handler proof without a provider call.** Send one HTTPS demo sign-in attempt with a deliberately nonexistent username and any junk secret: `curl -s -o /dev/null -w '%{http_code}\n' -X POST https://31.187.73.201.sslip.io/api/demo/v1/session -H 'Content-Type: application/json' -d '{"username":"ops025-logproof","secret":"not-a-real-key"}'` (expect `401`), then immediately `docker logs --since 2m ai-researcher-api-1 2>&1 | grep demo_sign_in | tail -3`. Verification: the pasted output shows an `event=demo_sign_in username=ops025-logproof outcome=failed ...` line with no secret, proving the root logging handler of `77e58ee` works end to end in production; the redacted line is recorded below.
- [x] 1.3 Transfer the smoke-line capture to the manual backlog. Add a `manual-014-demo-model-smoke-log-line` row to `docs/manual-testing-backlog.md` (check: at the next smoke enablement — expected `ops-024` — `docker logs` shows `event=demo_model_smoke` lines carrying metadata only) and extend the `manual-012` note to say its smoke-line portion moved to `manual-014`. Verification: the file diff touches only those rows and `uv run ruff check .` stays clean.

## 2. Read-only production aggregate

- [x] 2.1 **Owner-run, counts-only SQL against production Neon `main`.** With the connection string pointing at the production `main` branch (never `dev`), join `demo_model_interactions.tester_id` to `demo_testers.id` and select only `demo_testers.username`, `demo_model_interactions.outcome`, aggregate counts, token sums and unknown-usage count; also run `SELECT COUNT(*) FROM demo_model_interactions;`. Never select a text column, secret, or cookie. Verification: the pasted counts match the `ops-023` evidence (4 succeeded attempts across two testers, `unknown_usage = 0`, input `240`, output `268`); any mismatch is recorded as a finding instead of a pass, and redacted counts plus UTC time go below.

## 3. API digest rollback and restore drill

- [ ] 3.1 **Owner-run, drill prerequisites.** From the task-1.1 release state, identify the retained `previous` API digest and verify the image is present (`docker image inspect <previous-digest> --format '{{.Id}}'`); confirm `DEMO_MODEL_SMOKE_ENABLED=false` still holds and the Alembic head is unchanged (`20261226_0001`). Verification: recorded prerequisites show the previous digest exists (or is pulled by digest during the release), the flag is off, and the `ops-023` task 1.2 dev-branch compatibility proof still covers the rollback target on the current schema.
- [ ] 3.2 **Owner-run, guarded rollback.** In a chosen low-traffic window, release the previous digest through the guarded path: `ops/deploy.sh --rollback-compatible 'ghcr.io/abr-ya/ai-researcher-py@sha256:<previous-digest>'`. After the switch verify: `/health/ready` ready/connected, `GET /api/v1/research` answers `401` without a key, `/demo/login/` answers `200`, `/demo/manifest.json` serves the same demo SHA as the baseline, `docker compose ps` healthy, and the aggregate count of `demo_model_interactions` (task-2.1 SQL) is unchanged. Verification: all pasted results pass and are recorded redacted with UTC times; any failed step follows the `docs/ci-cd/deployment.md` §8 recovery instead of being retried blindly.
- [ ] 3.3 **Owner-run, guarded restore.** Release the current digest back through the same guarded path (`ops/deploy.sh --rollback-compatible 'ghcr.io/abr-ya/ai-researcher-py@sha256:<current-digest>'`) and re-verify the same checks plus `uv run alembic current` reporting `20261226_0001 (head)` and unchanged interaction counts. Verification: pasted results show the production state equals the baseline (image, revision, schema, demo SHA) and the aggregate counts are identical to task 2.1; recorded redacted below.
- [ ] 3.4 Record the drill evidence and reconcile the runbook: compare the observed behavior with `docs/ci-cd/deployment.md` §8 and `ops/deploy.sh` output stages. Verification: either the runbook matched the drill (recorded as a one-line confirmation) or every discrepancy is written down as a finding with a proposed follow-up — never silently passed.

## 4. Documentation and closure

- [ ] 4.1 Update the Math Tutor product docs with the completed evidence: mark `manual-012` `Passed` (aggregate, handler proof and API rollback/restore portions, with the smoke-line pointer to `manual-014`), add the dated progress record to `docs/capabilities/math-tutor/mvp-0.1-todo.md`, and note in `docs/capabilities/math-tutor/technical-ui-sprint.md` that the `ops-023` deferred QA is closed with the demo drill covered by archived `ops-022`. Verification: every doc statement matches the recorded evidence above, and no doc claims an unrun check.
- [ ] 4.2 Validate the change: `uv run openspec validate ops-025-math-demo-post-release-qa --strict` passes and no unchecked task remains. Verification: the command output is pasted in the conversation and the strict validation exits clean.

## Verification

- **2027-01-02, owner-run production baseline (UTC time not supplied):** API image digest and container image ID `sha256:9cacdcd7c76a76d22f4c1aaac84683a09b11b0615c396a2944ac48c6364560ec`; OCI revision `c739504b4f813f359ebc677144c8f9173489f69f`. The container was `Up 11 minutes (healthy)` and `/health/ready` returned `{"status":"ready","database":"connected"}`. `alembic current` returned `20261226_0001 (head)`. Release state `current` matched the running digest; `previous` was `ghcr.io/abr-ya/ai-researcher-py@sha256:571545455d64856d931b43d3cad16008eddb4ebd11ca35981315b31e65ef936e`. `DEMO_MODEL_SMOKE_ENABLED=false`. The served demo manifest reported source SHA `12513212192bde4ec432620dd7a433c681fe6f96`. Agent-run `git merge-base --is-ancestor 77e58ee c739504` passed. No secret or tester data recorded.
- **2027-01-02, owner-run handler proof (UTC time from log):** the deliberately invalid demo sign-in returned `401`; production logged `event=demo_sign_in username=ops025-logproof outcome=failed`. The log line contained no secret. No provider call was made.
- **2027-01-02 11:10 UTC, owner-provided production Neon `main` aggregate results (evidence receipt time; query execution time not supplied):** tester A — `succeeded`, 1 attempt, 60 input tokens, 69 output tokens, 0 unknown usage; tester B — `succeeded`, 3 attempts, 180 input tokens, 199 output tokens, 0 unknown usage. Total rows: 4. No text columns, secrets or cookies were selected or recorded.

## Workflow follow-up

- Archive the change (`openspec archive ops-025-math-demo-post-release-qa`), set the
  `ops-025` backlog row to `Done`, and propose the archive commit for approval.
- `feature-038-math-tutor-demo-release` (`MATH-010`) becomes promotable once this change
  is archived.
