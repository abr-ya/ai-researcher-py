# Design

## Context

See [proposal.md](proposal.md). The existing `release.yml` is triggered by a completed `CI` run, gates publication on a successful push to `master`, and exposes the built image's SHA and digest as job outputs. `ops/deploy.sh` already validates a project digest, serializes host releases, checks migration compatibility, performs bounded readiness and HTTPS smoke checks, and records rollback and pull timing. The VPS checkout at `/opt/ai-researcher` is owned by `deploy`; that account has Docker access and the repository's read-only GitHub key. The host is shared, so this change cannot tighten global SSH or firewall policy.

## Goals / Non-Goals

**Goals:** Make the published SHA/digest the only inputs to a narrow release trigger, preserve the current guarded release behavior, prevent a stale run from taking over production, and make the GitHub result and timings auditable. Complete all `ops-011` checks before archive and merge; the Linux/Docker `ops/tests/deploy-check.sh --core` manual-release regression gate is explicitly deferred to High-priority `manual-008-deploy-check-core-ops-011` in `docs/manual-testing-backlog.md` because the implementation workstation has no Docker runtime.

**Non-Goals:** A separate release service, a general remote shell, database credentials in GitHub, automatic approval of schema-changing migrations, or a production fault drill. The first merged-workflow release is `ops-012`.

## Decisions

### Extend the existing release workflow

Add a `deploy` job with `needs: publish` to `.github/workflows/release.yml`. The job repeats the full successful-`master`-push gate, requires `needs.publish.result == 'success'` and a valid digest, and uses `environment: production`. Publication retains only its current token permissions; the deploy job gets only the permissions needed to read the triggering run and execute SSH. Its `concurrency` group is repository-wide for production, with `cancel-in-progress: false` and a bounded job timeout. A per-SHA publication group remains separate. This keeps one CI-to-image-to-deploy run and preserves the existing CI tests. A second workflow triggered by a publication event would need a new cross-workflow identity handoff and is unnecessary here.

The production Environment is limited to `master` and holds only the dedicated private key, verified host-key entry and connection metadata. The host key is obtained and checked against the VPS from an independent operator connection before registration; an unauthenticated `ssh-keyscan` result alone is insufficient. Neither `.env` nor the operator's SSH key enters GitHub. If Environment configuration cannot be completed, the workflow must fail closed instead of falling back to an unrestricted credential.

### Use a forced command and fixed privilege boundary

Create a dedicated `github-deploy` account without Docker, sudo generally, repository write access or an interactive release role. Its `authorized_keys` entry uses `restrict` and a forced command; the only allowed sudo rule invokes a root-owned, non-writable wrapper at a fixed absolute path. That wrapper accepts `SSH_ORIGINAL_COMMAND` as untrusted text, parses exactly a full SHA and project digest as data, and rejects shell metacharacters, extra arguments and options. It drops to `deploy` for fixed repository and release commands. No arbitrary command, port forwarding or agent forwarding is available through this key. Root ownership is needed because an attacker with the dedicated key must not be able to edit the parser or privileged entrypoint; giving the account Docker access would effectively grant host root.

The wrapper is tracked in `ops/` and installed outside the deploy-owned checkout with root ownership. It never evaluates command text. It uses a fixed working directory and clean environment, so request data cannot select a script, user, path, Compose project, registry or release flags. The operator's existing `deploy` login remains available for manual recovery.

### Verify identity before migration or service switch

The trigger obtains the current `refs/heads/master` from the repository remote, requires it to equal the requested SHA, and fast-forwards the VPS checkout to that exact commit. The candidate must be a syntactically valid digest in `ghcr.io/abr-ya/ai-researcher-py`. After pulling that digest, inspect the candidate image's OCI revision label and require the requested SHA before any migration or Compose switch. A tag alone is insufficient evidence; the SHA tag is mutable outside this workflow, while the digest and embedded revision are tied to the selected image. Unknown remote state, a dirty checkout, a non-fast-forward update or a revision mismatch stops the release.

The trigger and manual `ops/deploy.sh` coordinate on the existing host lock across checkout update and deployment. Implement a narrow inherited-lock handoff so the guarded script can run under the trigger's held lock while manual invocations still acquire it themselves. Test the handoff and manual/automatic contention in a disposable checkout. A separate lock around only the Git fetch would leave a race with manual releases; skipping checkout updates would eventually run stale release code.

The automated path invokes `ops/deploy.sh` without `--rollback-compatible`. If a migration needs that proof, it fails and waits for operator review; automation must never manufacture compatibility evidence. An operator can then use the documented manual digest route once the dev-branch proof exists. The existing conditional rollback and nonzero failure exit remain authoritative.

### Report a release outcome, not just an SSH exit code

The deploy job captures bounded SSH output and the host's structured release result, including digest, pull seconds and cache status, without printing private values. It writes a GitHub run summary in an `always()` step containing SHA, digest, UTC times, completed build/push/pull stages and final result. On success it computes elapsed seconds from `github.event.workflow_run.created_at` to the external HTTPS smoke completion time. A failed stage or a successful rollback remains a failed job and has no successful end-to-end duration. Publisher metrics are passed as job outputs rather than scraped from logs. The first real automatic timing baseline is recorded in `ops-012`.

## Risks / Trade-offs

- [The dedicated key can trigger a real release] → Force a single validated command, verify the host key, keep the key in the `production` Environment and test rejections before uploading it.
- [A newer master commit arrives during an older release] → Check the remote head under the host release lock immediately before the guarded release; a run already switching may finish, while the later queued run follows it.
- [A checkout update can race a manual release] → Share the existing host lock through the checkout and deployment sequence; leave the operator route intact and test contention.
- [The release image introduces a schema change] → The automatic path fails at the existing compatibility gate and requires the documented dev proof and manual operator action.
- [GitHub configuration is external to the repository] → Record Environment name, variable names and verification evidence without recording key material; complete the access setup before archiving.

## Migration Plan

1. Implement and test the forced-command wrapper, lock handoff, identity gate and workflow in a disposable setup. Confirm arbitrary SSH requests, stale SHA and mismatched digest cannot switch or migrate.
2. Install the root-owned wrapper and dedicated account/key on the VPS. Verify ownership, forced command, rejected shell/forwarding and unchanged host-wide SSH policy before putting the private key in GitHub.
3. Configure the `production` Environment with verified host key and the dedicated key; verify a read-only, authorized handshake and that CI/publish jobs have no deploy secret. The live service remains on its current digest during `ops-011`.
4. Validate and archive this change on its branch. After the approved merge, `ops-012` checks the first automatic `master` release and records its baseline; a failed release follows the existing manual recovery runbook. Key revocation and the manual digest path remain available for rollback of the automation itself.
