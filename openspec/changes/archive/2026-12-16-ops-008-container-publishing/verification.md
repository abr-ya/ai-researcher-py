# Verification notes

## Local candidate audit — 2026-12-16

- Target VPS CPU: `x86_64` from read-only `uname -m`; local Docker CPU: `x86_64`.
- Built with `docker build --platform linux/amd64 -f docker/Dockerfile -t ai-researcher:ops008-audit .`. The runtime image reports `linux/amd64`, user `app`, and 70,852,473 uncompressed bytes. This is a local audit size, not the first GitHub release measurement.
- Runtime history copies only the locked virtual environment, `app/`, `alembic.ini`, `migrations/` and `docker/entrypoint.sh` after the Python base. It contains no application secret build argument or environment value. The builder is not part of the published runtime image.
- `.dockerignore` excludes `.env`, `.env.*`, `.git`, local virtual environments, tests, docs and OpenSpec. `.env.example` is the only tracked file matching the secret-name search and is not copied into the runtime image. A runtime filesystem scan found no `.env`, PEM/key files or SSH keys under `/app`, and no `/app/.git`, `/app/tests`, `/app/docs` or `/app/openspec`.
- The workflow repeats architecture, non-root, revision-label and excluded-directory checks before push. An existing SHA tag, or an ambiguous registry lookup error, blocks push.

## Local checks

- Focused workflow tests: 22 passed, including negative gate cases.
- Full test suite against disposable PostgreSQL: 187 passed, one pre-existing Starlette deprecation warning.
- Strict OpenSpec validation: passed.
- Ruff: passed. `git diff --check`: passed for the implementation commit. The follow-up
  planning edit transfers live checks to `ops-009`; validation is repeated before archive.

## Handoff: first GHCR run in ops-009

The workflow must exist on `master` for GitHub's `workflow_run` trigger. The owner moved
live verification to the first gate of `ops-009`: inspect the first job and package,
verify the full SHA tag, source/revision labels and digest, verify successful and failed
summary behavior, then make the package public after inspection. Pull the digest
read-only and record GitHub build seconds, registry push seconds, total job seconds,
uncompressed image bytes, SHA, digest and cache count in the `ops-009` verification
notes. Do not change the production container until this gate passes.
