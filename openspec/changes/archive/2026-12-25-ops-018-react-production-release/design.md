# Design

## Context

`ops-017` provides the sealed artifact (internal manifest, SHA-256 sidecar and exact
tested SHA), the restricted upload trigger (`github-react-production` /
`/usr/local/sbin/ai-researcher-react-production-trigger`), the root-owned artifact helper
and staged publication in `ops/publish-demo.sh --staged`. This change wires those pieces
into the manual `workflow_dispatch` release, adds post-switch verification and reporting,
and records operator activation and real-release evidence. The API pipeline
(`release.yml`), its `production` Environment and its deploy key are out of bounds.

## Goals / Non-Goals

**Goals:**

- One manually triggered GitHub Actions run publishes the exact tested `master` SHA of
  the demo artifact with provenance from checked-out SHA to served manifest.
- The `react-production` Environment scopes the delivery credential; no API application
  secrets enter GitHub and the API deploy key remains unchanged.
- Post-switch HTTPS checks catch a wrong/missing demo version, broken asset or open
  gateway; failures are reported visibly without success claims.
- Operator documentation closes the wired manual path; the live activation and the
  authorized real-release/rollback evidence follow in `ops-020` before `ops-019`
  builds selective automation on the verified path.

**Non-Goals:**

- Rebuilding packaging/upload/staging/publication mechanics delivered by `ops-017`.
- The live host activation (channel updates, demo hosting per runbook §7a), creating
  the `react-production` Environment in repository settings, and the authorized
  real release with rollback evidence — all moved to `ops-020-react-demo-live-release`
  by the scope decision of 2026-12-25.
- Automatic `master` push selection or selective API release (`ops-019`).
- Automatic rollback of a published demo (manual `--rollback <sha>` remains the recovery
  path); automatic reversal of database migrations.

## Decisions

1. **Extend `react-release.yml` with a single Environment-scoped delivery job.** The
   existing `package` and `verify` jobs remain secret-free. A `deliver` job with
   `needs: [package, verify]`, `environment: react-production`, read-only permissions and
   a bounded timeout downloads the verified artifact, writes the Environment key and
   known_hosts to `600` runner-temp files with cleanup, verifies the artifact again, and
   invokes two fixed forced-command operations over strict SSH:
   - upload: `<sha> <sha256> <bytes>` with the archive on stdin;
   - publish: `publish <sha>`.
   The job runs with a non-cancelling production concurrency group and never receives
   repository application secrets.

2. **Extend the forced-command trigger with one narrow publish operation.** The root
   wrapper keeps the upload grammar and adds exactly `publish <40-hex sha>`; any other
   text, extra argument or path is refused. After dropping to `deploy`, publish verifies
   that `/opt/ai-researcher-demo/.staging/<sha>/manifest.json` belongs to `<sha>` and
   executes the root-owned `publish-demo.sh` copy in `--staged` mode under the existing
   host release lock. The client never chooses a path, user, script or flag. The API
   deploy key/account/wrapper remain unchanged.

3. **Serve `/demo/manifest.json` as the public version identity.** The tracked Nginx site
   exposes the immutable version's manifest with `Cache-Control: no-store`; the login page
   and referenced assets are fetched over HTTPS. The protected `/api/demo/v1/session`
   probe must answer `401` with the session error (not a `200` and not an API-key
   passthrough), proving the gateway is in front and rejects unauthorized requests.

4. **Verification is bounded, reported and never hides failure.** The `deliver` job records
   per-stage timings and an `always()` report step writes requested SHA, served SHA (from
   the verified manifest), completed stages/timings and final outcome. HTTP checks use
   bounded `curl`/Python timeouts; a failed verification fails the job, reports the last
   completed stage, and leaves recovery to the documented `--rollback <sha>` path without
   touching the API or database. The report step receives no secrets.

5. **`react-production` Environment and operator activation.** The Environment is limited
   to `master` and holds only `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS`, `DEPLOY_HOST`,
   `DEPLOY_USER=github-react-production` and `DEPLOY_BASE_URL`; the private key is
   `~/.ssh/ai-researcher-react-production`, never in the repository. Before real release
   evidence, the operator activates demo hosting on the VPS per runbook §7a (current
   Nginx site file, host-only key snippet, `DEMO_SESSION_SECRET`, testers) and installs
   the updated root-owned trigger, artifact helper and publisher copies. Staging cleanup
   and retention are documented and exercised in the evidence run.

## Risks / Trade-offs

- [A manual workflow can publish any tested master commit] — the workflow re-verifies
  master ancestry and a successful push-event CI run for the exact input SHA; deploy is
  limited to the Environment's key and fixed forced command.
- [A failed HTTPS check after switch can leave the new demo active] — this is visible as
  a failed run with requested/served identities and explicit rollback instructions; no
  false success is reported, matching the spec's manual recovery rule.
- [Staging directories accumulate] — the runbook defines cleanup of already-published
  staging entries while retaining immutable versions and the previous version for open
  browser sessions.
- [Demo hosting activation is separate operator work] — the audit records the current
  unactivated state; the activation and evidence steps belong to
  `ops-020-react-demo-live-release`.

## Migration Plan

This change ships code, contract/disposable tests and the operator runbook
(`docs/ci-cd/react-demo-release.md`). The operator execution of that runbook —
installing the updated root-owned trigger, renamed helper and publish-demo copy on the
VPS, creating the `react-production` GitHub Environment with the dedicated
key/known_hosts/host/user/base URL, activating demo hosting per runbook §7a, running the
one authorized `workflow_dispatch` release for a tested `master` SHA, exercising the
documented rollback and confirming the API container, database revision and API
deployment state are unchanged — is `ops-020-react-demo-live-release`.

## Open Questions

- Whether the real rollback evidence uses a previous real release or a second authorized
  test version — decided by the operator in `ops-020`; both exercise the same
  `--rollback <sha>` path.
