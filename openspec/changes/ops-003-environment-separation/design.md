# Design

## Context

One Neon project hosts one PostgreSQL database today. That single database — the
project's main branch — serves both the public deployment (via `/opt/ai-researcher/.env`
on the VPS) and local development (via `.env` on the workstation), with the same role and
password. The application has no code to change: `DATABASE_URL` already selects the
database (`database-access`), the test suite is already isolated (`test-environment`), and
secrets already arrive only through environment files. See `proposal.md` for the
motivation.

Neon relevant mechanics (per Neon's docs, December 2026):

- A **branch** is a copy-on-write clone of a database at a point in time, with its own
  compute endpoint and its own connection string. Writes on either side never propagate to
  the other.
- Roles belong to a branch: a new branch duplicates the parent's roles **including their
  passwords**, but a password reset is **branch-scoped**. So a reset on the dev branch
  breaks the credential overlap in both directions.
- Branch computes sleep after ~5 minutes of inactivity; a first connection pays a
  wake-up of well under a second to a few seconds. Free tier: 10 branches per project,
  100 CU-hours per project per month, 1 GB storage per project.

## Goals / Non-Goals

**Goals:**

- Two isolated long-lived databases with distinct credentials, at zero cost, with one
  console to manage.
- A written, repeatable procedure: create the branch, reset the password, point the
  local `.env` at it, and verify isolation both ways.
- A release procedure that applies migrations to development first.

**Non-Goals (design-level):**

- No application code, no new settings, no CI change (the pipeline keeps using its
  disposable PostgreSQL and receives no Neon URL).
- No second Neon **project**: the branch-in-same-project decision is deliberate (see
  Decisions).
- No refresh/sync policy for the dev branch's copy of production data — the initial
  snapshot is a few MVP 0.1 records and stays stale until the branch is recreated, which
  is acceptable and documented.
- No automation of branch creation (no Terraform/CLI script): a console procedure in the
  runbook is the right size for a solo project; automation can come with the auto-deploy
  roadmap if ever needed.

## Decisions

### D1: Branch in the same Neon project, not a second project

**Choice:** development lives on a `dev` branch of the existing project.

**Why:** one console; copy-on-write makes the branch instant and nearly free of storage;
the free tier allows up to 10 branches per project, so there is no cost or plan change.

**Alternatives considered:**

- *Separate Neon project* — stronger isolation (independent credentials from day one,
  independent compute-hour budget, no inherited production snapshot, prod not one
  console click away). Rejected for now: for a solo project with a handful of
  non-sensitive MVP 0.1 rows, the extra isolation buys little at the cost of a second
  place to manage. **Fallback recorded:** if data grows sensitive or the shared
  compute-hour budget ever bites, move dev to a separate (also free) project and swap the
  local `DATABASE_URL`; the application needs no change either way.
- *A second database inside the same branch* — rejected: same credential, same endpoint;
  it separates tables, not environments, and does not stop a migration or a write from
  hitting production.

### D2: Credential separation by a branch-scoped password reset

**Choice:** after creating the `dev` branch, reset the role password *on the dev branch*
and put the resulting connection string into the local `.env`.

**Why:** the branch copies the production role with the production password, so without
the reset the two environments would share a secret. Because resets are branch-scoped,
the reset yields exactly the spec's property: the dev password fails on the production
endpoint, and the production password fails on the dev endpoint.

**Alternative considered:** a brand-new role on the dev branch — same effect, more
moving parts; the reset is the smaller step.

### D3: The dev branch keeps the initial production snapshot

**Choice:** accept that `dev` starts as a copy of the current production rows; do not
truncate them automatically.

**Why:** copy-on-write shares storage with the parent, so the snapshot costs nothing; a
handful of old research tasks in the dev database is harmless and even useful for manual
experiments. The rule that matters — new writes never cross — holds regardless. Truncating
is a one-off manual option, noted in the runbook, not a step of the procedure.

### D4: Migration order is a runbook rule, not tooling

**Choice:** document "apply and verify on dev first; production gets migrations only
during the release (where `alembic upgrade head` already runs in the container
entrypoint)" in `docs/ci-cd/deployment.md`, and reflect it in the AGENTS.md note.

**Why:** at this project's size, an enforced pipeline gate is machinery without a
problem. The existing release flow already applies migrations on the VPS at container
start, so the only new thing is the documented discipline of exercising the migration on
dev during the change that introduces it — which the migration task in tasks.md of the
introducing change already does (`uv run alembic upgrade head` against `DATABASE_URL`).

### D5: No new automated tests

**Choice:** verification is manual, per the tasks; the pytest suite is unchanged.

**Why:** the change touches no code path the suite can reach — the guarantees live in
Neon's branching model and in operator procedure. The isolation scenarios are verified
once, hands-on, and recorded in the runbook; pretending a unit test could hold this
border would give false confidence. `test-environment` (tests never touch production)
already covers the suite's side of isolation.

## Risks / Trade-offs

- **[Shared compute-hour budget]** dev activity consumes the project's 100 CU-hours/month,
  which production also draws from → Mitigation: dev use is manual and rare; if the budget
  ever becomes a constraint, that is the trigger for the D1 fallback (separate project).
- **[Console mistakes]** dev and prod sit in one console; branch operations such as
  "reset from parent" or delete could hit the wrong branch → Mitigation: the runbook
  names the branches explicitly (`main` = production, `dev` = development) and marks
  production as such; dev is the disposable side.
- **[Cold starts]** the dev branch's compute sleeps after ~5 idle minutes, so the first
  local request can pay a short wake-up delay → Mitigation: acceptable for manual
  development; noted in the runbook so it is not mistaken for a regression.
- **[Stale schema drift]** the dev branch's schema only advances when someone migrates it
  → Mitigation: the runbook's dev procedure ends with `alembic upgrade head`; a release
  that introduces a migration names the dev run explicitly (D4).
- **[Old production rows in dev]** the snapshot copies real user-submitted task texts into
  the dev database → Mitigation: accepted for MVP 0.1's non-sensitive content; if a future
  task text is sensitive, that is the trigger to recreate the branch empty (one-off
  truncation, documented) or to move to the D1 fallback.

## Migration Plan

All steps are operator actions in the Neon console plus local edits; nothing to deploy.

1. In the Neon console, create a branch named `dev` from the current `main` (production).
2. Reset the password of the application role **on the `dev` branch**; copy the branch's
   connection string (with `?sslmode=require`).
3. Put that string into the local `.env` as `DATABASE_URL`; run `uv run alembic upgrade
   head` and the dev server against it; verify CRUD locally.
4. Verify isolation both ways (create a record locally, confirm it is absent in
   production via the public API; confirm the old production password fails on the dev
   endpoint).
5. Update the docs and `.env.example` per the tasks.

**Rollback:** delete the `dev` branch and restore the previous local `.env`. Production
was never touched; no rollback exists for it because nothing changed there.
