# Proposal

## Why

`ops-017-automatic-demo-deployment` builds a verified sealed demo artifact, delivers it
through the restricted `react-production` server channel into a verified staging
directory, and adapts `ops/publish-demo.sh` to publish from that staging directory under
the host release lock. The manual `workflow_dispatch` workflow currently only packages
and verifies the artifact; one button does not yet deliver, publish, verify the live
result, or report the released identity. This change supplies the remaining manual
release wiring, its dedicated GitHub Environment, post-switch HTTPS verification,
reporting, operator documentation and authorized real-release evidence, so `ops-017` can
close as the artifact/staging/publication foundation and `ops-019` can later build
selective automatic orchestration on a verified manual path.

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
- Document the manual release procedure, GitHub Environment configuration, staging
  cleanup and retention, and the existing `--rollback <sha>` recovery path in
  `docs/ci-cd/`; record a real authorized release and rollback evidence showing the API
  and database are untouched.

Out of scope: artifact packaging, restricted upload/staging and staged-publication
mechanics already delivered by `ops-017`; automatic `master` push triggering and
per-component target selection (`ops-019-selective-demo-release`); selective API release
semantics; application code changes; any automatic database migration reversal.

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
  narrow publish operation for a verified staged SHA; the root-owned publisher copy and
  Nginx manifest route are installed/updated on the host.
- GitHub: new `react-production` Environment restricted to `master`, holding only the
  dedicated delivery key, verified `known_hosts`, host and user metadata and base URL.
- Planning source: `docs/ci-cd/automatic-demo-deployment-backlog.md` and the split of the
  original `ops-017` manual release remainder.
