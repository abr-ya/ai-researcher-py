# Tasks

Operator actions in the Neon console and on the workstation come first; the repository
work is documentation only — no application code changes (see `design.md`, D5 for why
there are no new automated tests).

## 1. Development database (operator, nothing committed)

- [ ] 1.1 In the Neon console, create a branch named `dev` from the current `main`
      branch; verify by copying the branch's connection string (with `?sslmode=require`)
      and confirming it reaches PostgreSQL (e.g. `uv run alembic current` answers with
      the current revision).
- [ ] 1.2 Reset the application role's password **on the `dev` branch**, put the new
      connection string into the local `.env` as `DATABASE_URL`, and run
      `uv run alembic upgrade head`; verify the command reports the branch at the latest
      revision.
- [ ] 1.3 Start the service locally (`uv run fastapi dev`) and run the AGENTS.md smoke
      (create, list, get, delete one research record); verify the created record appears
      in the local responses.
- [ ] 1.4 Verify isolation both ways: check that the record from 1.3 is absent from
      production (`GET https://31.187.73.201.sslip.io/api/v1/research` with the
      production key), and that the production password fails to authenticate against
      the `dev` endpoint while the dev password fails against the production endpoint;
      verify both refusals are authentication errors and nothing is returned.
- [ ] 1.5 Re-check the deployment's firewall/SSH posture from `docs/ci-cd/deployment.md`
      §4 (key login works; `ss -tlnp` shows Nginx on 80/443 and the container on
      127.0.0.1:8000 only; `Test-NetConnection` confirms 443 open, 8000 closed);
      verify each check passes and note the results for task 2.4.

## 2. Documentation (one commit stage)

- [ ] 2.1 Add a "Database environments" section to `docs/ci-cd/deployment.md`: `main` is
      production, `dev` is development; the branch-creation and password-reset procedure
      from tasks 1.1–1.2; the cold-start caveat; the dev-first migration rule; and the
      fallback of moving `dev` to a separate free Neon project; verify by walking the
      section's steps against a freshly reset local `.env` and confirming they run as
      written.
- [ ] 2.2 Update the AGENTS.md development-database note (currently "The development
      database stays in Neon (`docs/MVP_0.1.md` §11)") to state that development runs on
      the `dev` branch, that production is `main`, and that migrations are applied to
      development first; verify by reading the corrected section and checking it matches
      the `database-environments` spec.
- [ ] 2.3 Extend the `DATABASE_URL` comment in `.env.example` to say that a local value
      points at the development branch; verify the file still holds every setting with no
      real value and that `git diff` shows a comment change only.
- [ ] 2.4 Record the task 1.5 firewall/SSH findings on the
      `debt-003-shared-host-ssh-hardening` row in `openspec/backlog.md` (keep the status
      `Proposed`); verify by reading the row and confirming it names what was checked and
      when, without closing the item.

## 3. Integration check (no new behavior, everything green)

- [ ] 3.1 Run the full local verification: `uv run ruff check .` and the test suite
      against the disposable test PostgreSQL (`docker compose -f docker/compose.test.yml
      up -d`, `TEST_DATABASE_URL=...`, `uv run pytest`, then `down`); verify lint is clean
      and the suite passes unchanged, and that `git status` lists only the documentation
      files of this change.

## Workflow follow-up

- Review the diffs, get explicit user approval for the commit, and commit the
  documentation stage.
- Archive the change (`/openspec-archive-change`) after all tasks are checked, then set
  the `ops-003-environment-separation` row in `openspec/backlog.md` to `Done` in the
  same commit.
