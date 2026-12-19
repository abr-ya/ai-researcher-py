# Automatic deployment — Completion report

Status: **complete** on 2026-12-19. This report closes the `ops-007`–`ops-013` initiative.
It records the evidence available on that date; the behavior contract is in
[`openspec/specs/`](../../openspec/specs/), and the current operating procedure is in
[`docs/ci-cd/deployment.md`](../ci-cd/deployment.md).

## Outcome

A successful CI run for a push to `master` now triggers a separate GitHub Actions release
workflow. It builds the verified commit, publishes an image to GHCR, and deploys the immutable
digest to the VPS through a restricted SSH trigger. The VPS pulls the image and runs the guarded
release path; it does not build the application. The existing manual digest command remains the
operator recovery route.

| Stage | Delivered result |
|---|---|
| `ops-007` | Release design and the secret-free CI/CD boundary |
| `ops-008` | Verified SHA image publication to GHCR with an immutable digest and timing report |
| `ops-009` | Guarded digest deploy script, production Compose file, state, lock, smoke and rollback |
| `ops-010` | First live manual digest cutover and VPS pull measurement |
| `ops-011` | Restricted SSH trigger, production GitHub Environment and automatic deploy job |
| `ops-012` | First successful automatic production release and timing baseline |
| `ops-013` | Second release comparison, disposable recovery matrix and operations runbook closure |

The [change plan](../ci-cd/auto-deploy-backlog.md) has all seven stages and its Definition of
Done checked. The [OpenSpec backlog](../../openspec/backlog.md) has each change archived.

## Release path and safeguards

```text
master push → CI (Ruff and pytest) → Publish image → GHCR digest
            → restricted SSH trigger → VPS pull → migration gate
            → Compose switch → readiness and external HTTPS smoke → release record
```

[CI](../../.github/workflows/ci.yml) stays read-only and has no production credential.
[Publish image](../../.github/workflows/release.yml) accepts only a successful `master` push
CI result and binds the published digest to that exact SHA. Only its deployment job receives
the `production` Environment SSH credential; application secrets stay in the VPS `.env`.
The [host trigger](../../ops/release-trigger.sh) rejects stale or malformed requests, and
[`ops/deploy.sh`](../../ops/deploy.sh) serializes releases, checks image identity and disk
space, gates migrations on rollback compatibility, records state atomically and verifies the
public API. A failed release remains failed even when compatible rollback restores the old
image. Schema downgrades are never automatic.

## Production evidence

| Release | Verified identity | Result | CI creation to HTTPS smoke |
|---|---|---|---:|
| First automatic, 2026-12-18 | `c5ed814a3588a0a7d80e8dbdcd8a1c750babc415`, digest `sha256:a9e816e75891b21517a94d9844b698e9baebdebbc45f55379740a76305dcba27` | [CI](https://github.com/abr-ya/ai-researcher-py/actions/runs/50372380498) and [release](https://github.com/abr-ya/ai-researcher-py/actions/runs/50372563826) succeeded; running digest matched; maintenance smoke 14/14 | 145 s |
| Second automatic, 2026-12-18 | `946ccb08063aae5339c97fcb7880512c098edc70`, digest `sha256:08402a7f5450805079551b8f65174b3d602fa723bed76d40eb7078c931460b40` | [CI](https://github.com/abr-ya/ai-researcher-py/actions/runs/50377778413) and [release](https://github.com/abr-ya/ai-researcher-py/actions/runs/50377956841) succeeded; host state and digest matched; fresh maintenance smoke 14/14 | 139 s |

The second release took 6 s less end to end. Its GHCR build and push durations are approximate
public job-step timestamps (about 14 s and 4 s); the authenticated run summary was unavailable
for that comparison. VPS log values are 8.6 s for a downloaded pull, 5.8 s for readiness and
container health, and 4.5 s for external HTTPS smoke. Two documentation-only releases do not
establish a performance trend. The full identities, timestamps and host inspection evidence are
in the archived [`ops-012` tasks](../../openspec/changes/archive/2026-12-18-ops-012-first-automatic-release/tasks.md),
[`ops-013` tasks](../../openspec/changes/archive/2026-12-19-ops-013-release-verification/tasks.md)
and [runbook §8d](../ci-cd/deployment.md).

The later merge of `ops-013` into `master` (`04614e03bc5358534a046db1beb41f9fd6d6d321`)
also had a successful [CI run](https://github.com/abr-ya/ai-researcher-py/actions/runs/50487460331)
and [publish/deploy workflow](https://github.com/abr-ya/ai-researcher-py/actions/runs/50487529491)
on 2026-12-19. This was checked through GitHub's public run and job status; its VPS image
identity was not independently inspected for this report. Public `/health` and
`/health/ready` both returned HTTP 200 on 2026-12-19.

## Recovery evidence

| Check | Result | Environment |
|---|---|---|
| Short guarded deploy gate | 20 passed, 0 failed | Separate Linux Docker host |
| Full failure and recovery matrix | 61 passed, 0 failed after correcting two harness health-wait bounds | Separate Linux Docker host |
| Focused trigger, workflow and CI tests | 85 passed | Linux with disposable PostgreSQL |
| First and second production maintenance smoke | 14 passed, 0 failed each | VPS and public HTTPS |

The disposable matrix exercised safe reruns, pull and migration failures, readiness and HTTPS
smoke failures, interruption, state reconciliation, successful and failed rollback, and image
retention. The focused tests covered stale SHA, remote/SSH unavailability and failure reporting.
No failure was deliberately injected into production. The core Docker gate also closed
[`manual-008`](../manual-testing-backlog.md). Exact commands, outcomes and the corrected harness
limit are recorded in the archived [`ops-013` verification](../../openspec/changes/archive/2026-12-19-ops-013-release-verification/tasks.md).

## Operations and remaining limits

The [runbook](../ci-cd/deployment.md) now covers the normal automatic path, manual digest
release, emergency source-built recovery, key revocation and rotation, schema compatibility,
and reconciliation after a direct Compose switch. These procedures were reviewed against the
scripts and disposable results. A real production rollback drill, source-built emergency
recovery and GitHub Environment key rotation were intentionally not performed for this
initiative. When a migration changes the schema, the operator must first prove on Neon's `dev`
branch that the previous image can serve with the new schema; automation stops at this gate.

Optional later work includes a manual GitHub dispatch interface and external uptime monitoring.
Shared-host SSH/firewall hardening remains [`debt-003`](../../openspec/backlog.md), and a custom
domain is optional [`ops-006`](../../openspec/backlog.md). Neither blocks the completed automatic
release path. The next product stage is [MVP 0.2](../MVP_0.2_BACKLOG.md).
