# Proposal

## Why

`ops-017-automatic-demo-deployment` builds a verified sealed demo artifact, delivers it
through the restricted `react-production` server channel into a verified staging
directory, and adapts `ops/publish-demo.sh` to publish from that staging directory under
the host release lock. The manual `workflow_dispatch` workflow currently only packages
and verifies the artifact; one button does not yet deliver, publish, verify the live
result, or report the released identity. This change supplies the remaining manual
release wiring, its dedicated GitHub Environment contract, post-switch HTTPS
verification, reporting and operator documentation. The live host activation and the
authorized real-release evidence follow in `ops-020-react-demo-live-release` (scope
decision of 2026-12-25), and `ops-019-selective-demo-release` later builds selective
automatic orchestration on the verified path. Execution order:
`ops-018` → `ops-020` → `ops-019`.

## What Changes

- Extend the dedicated `workflow_dispatch` React workflow (`react-release.yml`) with
  delivery and publication jobs using the `react-production` GitHub Environment and its
  dedicated restricted SSH credential, separate from the API `production` Environment
  and API deploy key:
  - upload the sealed archive to the restricted trigger for the exact tested SHA,
    checksum and byte size;
  - trigger the narrow staged-publication operation for that SHA;
  - fail closed on missing credentials, malformed identity or non-zero host result.
- Add bounded post-switch HTTPS verification: the login page is reachable, the served
  `/demo/manifest.json` source SHA equals the requested SHA, referenced assets resolve,
  and an unauthorized call to the protected `/api/demo/` gateway is rejected.
- Report requested and served SHA, completed stages and their timings, and the final
  outcome in an `always()` run summary; failures remain visible and never claim success.
- Extend the forced-command trigger with the narrow `publish <40-hex sha>` operation:
  any other text, extra argument or path is refused, the staged manifest must belong to
  the requested SHA, and the root-owned publisher copy executes in `--staged` mode under
  the existing host release lock.
- Document the manual release procedure, GitHub Environment configuration, staging
  cleanup and retention, and the existing `--rollback <sha>` recovery path in
  `docs/ci-cd/react-demo-release.md`.

Out of scope: artifact packaging, restricted upload/staging and staged-publication
mechanics already delivered by `ops-017`; the live host activation, Environment live
verification, the authorized real release and rollback evidence
(`ops-020-react-demo-live-release`, which also proves the documented commands run as
written); automatic `master` push triggering and per-component target selection
(`ops-019-selective-demo-release`); selective API release semantics; application code
changes; any automatic database migration reversal.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `demo-artifact-delivery`: adds the requirement that the manual release verifies the
  published result over HTTPS and reports the requested/served SHA, stages and timings,
  with failures visible and rollback available (moved from `ops-017` when the manual
  release wiring was separated).

## Impact

- Layer: `ci`, `deploy`, `docs`. No application code (`app/`) changes.
- `.github/workflows/react-release.yml`: package/verify jobs from `ops-017` are extended
  with deliver/publish and verification/reporting stages; the existing CI and API release
  workflows remain untouched.
- `ops/react-production-trigger.sh` and `ops/publish-demo.sh`: the trigger gains the
  narrow publish operation for a verified staged SHA; the tracked Nginx site gains the
  public `/demo/manifest.json` version identity. Installing the updated root-owned
  wrapper, renamed helper and publisher copy on the host is `ops-020`.
- GitHub: the `react-production` Environment contract (restricted to `master`, holding
  only the dedicated delivery key, verified `known_hosts`, host/user metadata and base
  URL) is documented and consumed by the `deliver` job; creating it in repository
  settings is `ops-020`.
- Planning source: `docs/ci-cd/automatic-demo-deployment-backlog.md` and the split of the
  original `ops-017` manual release remainder.
