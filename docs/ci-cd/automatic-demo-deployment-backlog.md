# Automatic Demo Deployment — Platform Backlog

Status: Proposed | Track: Platform / CI-CD | Baseline: 2026-12-23

## Objective
Automatically publish the existing React/Vite demo to the existing VPS when a master update affects the frontend. Preserve the API-only FastAPI image, host Nginx, protected same-origin gateway, existing GHCR digest release and independent rollback. No Node.js runtime on the VPS.

## Baseline and scope
Based on the 2026-12-23 architecture note (`api-demo-build-deploy-architecture-2026-12-23.md`, not committed to this repository): CI already tests/builds `demo/`; API release uses verified SHA/digest, restricted SSH and a host release lock. `ops/publish-demo.sh` publishes immutable SHA directories and atomically switches `current`, but delivery is manual. The note's claims about scripts and workflows were recorded without inspecting them; the DEP-001 audit is the authoritative correction of this baseline. Keep tester provisioning, host secrets and initial Nginx configuration as operator tasks.

## Release selection
Run required CI on every master update. Determine deployment targets using changes since each component's last successfully deployed revision (not merely HEAD~1 or the latest push); include all relevant build inputs and shared dependencies. A failed or skipped release must not hide pending changes. On unknown ancestry or missing state, fail closed and require reconciliation or a reviewed full release. Serialize production releases and reject stale releases; do not cancel an in-progress host transaction.

| Change | API | Demo |
|---|---|---|
| demo/ source, lockfile, frontend build inputs | No | Yes |
| Python/API runtime inputs | Yes | No, if compatible |
| Both components | Yes | Yes, API first |
| Shared contract or release infrastructure | Evaluate affected components; both if required | Evaluate affected components; both if required |
| Documentation only | No | No |

Selective API release is a proposed extension to current behavior; verify existing workflow semantics before changing it. Preserve mandatory CI and required status checks. Provide a reviewed manual redeploy option for either component. Contract-breaking changes require an explicit compatibility/migration plan; path filters alone cannot guarantee compatibility.

## Delivery design
Build once on GitHub Actions using locked dependencies and exact tested SHA. Package the production `demo/dist` as an immutable archive with manifest (SHA, build metadata, SHA-256). Transfer the exact artifact through a separate restricted SSH credential/forced command; never broaden the existing API deploy key. Validate provenance through the authenticated workflow and channel, expected SHA and checksum; checksum alone is not authentication. Stage outside the live tree, enforce size/file-count limits, reject traversal, symlinks, hardlinks and special files, and extract without privileged ownership. No arbitrary commands or paths from the client. Use the existing host lock and adapt `ops/publish-demo.sh` to accept a verified staging directory without relying on checkout HEAD. Publish to `/opt/ai-researcher-demo/versions/<full-sha>/`, then atomically switch `current`. Identical already-published artifacts may be reused after verification; conflicting content must fail. Preserve previous version and avoid deleting assets still needed by open browser sessions (retain compatible hashed assets or use versioned asset URLs). No secrets in bundle, archive or logs.

For combined releases, deploy and verify API first, then verify demo compatibility and publish. If API fails, do not switch demo. If demo fails, restore previous demo pointer; keep API only if compatible with restored demo, otherwise follow reviewed coordinated recovery. Do not automatically reverse database migrations. Smoke checks: HTTPS login page, expected revision, referenced JS/CSS assets, protected gateway rejecting unauthorized requests, authenticated non-paid check where available. Paid smoke requires explicit budget/authorization. Record both component revisions and outcomes separately.

## Backlog
| ID | Task | Acceptance | Estimate |
|---|---|---|---|
| DEP-001 | Audit workflow and define affected paths | Document actual build inputs, release state, compatibility rules and selection matrix; test multi-commit pushes, failed prior releases, docs-only and manual redeploy. | 1–2 h |
| DEP-002 | Build and package demo artifact | Exact CI-tested SHA, locked build, manifest/checksum, no secrets; artifact consumed without rebuilding. | 0.5–1 h |
| DEP-003 | Restricted artifact delivery | Separate key and forced command; reject arbitrary commands, malformed archives, wrong SHA/checksum, oversized uploads; API key unchanged. | 1–2 h |
| DEP-004 | Adapt host publication | Staged verified input, lock, immutable versions, atomic switch, idempotent retry, previous version retained; no Node on VPS. | 1–2 h |
| DEP-005 | Integrate selective release orchestration | Frontend-only skips API build/deploy; backend-only skips demo when compatible; combined API first; docs-only no deploy; failed/stale releases cannot overwrite newer state. | 1–2 h |
| DEP-006 | Smoke tests and rollback | Verify HTTPS revision/assets/gateway; simulated failure restores prior frontend; API/DB untouched for frontend-only rollback; combined recovery documented. | 1–2 h |
| DEP-007 | Acceptance and operations docs | CI tests offline, reviewed VPS setup, release summary with both SHAs, staging cleanup and retention policy; authorized real release evidence. | 1–2 h |

Estimated total: 6.5–13 hours, roughly 1–2 focused working days, excluding access/setup blockers and any additional contract migration work.

## OpenSpec plan
Split into sequential changes, one active at a time:

- `ops-017-automatic-demo-deployment` - DEP-001-DEP-004 foundation: audit the actual workflow and host semantics, build and package the verified artifact, deliver it through a restricted forced-command channel, and publish from a verified staging directory under the host lock with the atomic switch. Manual `workflow_dispatch` delivery/publish wiring, live HTTPS verification and operator evidence were split out to keep this change closeable on the staging/publication foundation.
- `ops-018-react-production-release` - remainder of the manual release path, shipped as code, contract tests and the operator runbook: the narrow publish operation, `react-production` GitHub Environment contract, `workflow_dispatch` delivery/publish, post-switch HTTPS verification and reporting, operator documentation/staging cleanup/retention (scope decision 2026-12-25: the live activation and evidence moved to `ops-020`). After this change a demo release is one button and requires neither a local build nor an API redeploy.
- `ops-020-react-demo-live-release` - bring the manual release live: install the updated channel pieces on the VPS, activate demo hosting per runbook §7a, create the `react-production` Environment, run the authorized first release with post-switch verification, exercise the documented rollback, and record the requested/served SHA, timings and untouched API/database evidence — proving the runbook commands run as written. Runs after `ops-018` archives.
- `ops-019-selective-demo-release` - DEP-005–DEP-007 implementation: per-component target
  selection from last-deployed state, selective API release semantics, combined-release
  ordering, automatic demo smoke/per-component rollback wiring, reporting, staging cleanup
  and retention policy, proved with offline unit and workflow-contract tests. Implementation
  starts only after `ops-020` records the live evidence (execution order: `ops-018` →
  `ops-020` → `ops-019`); live selective-release acceptance is deferred to `ops-022`.
- `ops-022-selective-demo-release-live-acceptance` - deferred live acceptance for DEP-006–DEP-007:
  authorized real selective releases (frontend-only, docs-only, combined), live HTTPS
  smoke/rollback and restore evidence, staging cleanup/retention evidence, disposable
  failure/recovery checks and operational-readiness sign-off.

Each change carries proposal, design and spec deltas; tasks stay at DEP granularity until its apply phase details them against the DEP-001 audit. Archive only after tests and authorized deployment verification.

## Definition of done
A frontend-only master update automatically deploys the tested demo without building or redeploying the API. Backend-only compatible updates leave demo untouched; combined updates deploy in safe order; documentation-only updates do not deploy either. Failed uploads, invalid archives, stale releases and smoke failures cannot leave an unverified demo active. Existing API release, authentication and database behavior remain intact. Record actual SHA, digest where applicable, timings and rollback outcomes. No production changes are performed by this planning document.
