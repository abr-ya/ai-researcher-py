# OpenSpec Workflow

Operating loop for every OpenSpec change in this repository. Agents and
maintainers follow the same sequence; the user is the approval gate for commits.

Related documents: [`../AGENTS.md`](../AGENTS.md) (project rules and layer names),
[`../openspec/backlog.md`](../openspec/backlog.md) (the queue this loop draws from),
[`MVP_0.2_BACKLOG.md`](MVP_0.2_BACKLOG.md) (current Platform stage plan), and
[`MVP_0.1.md`](MVP_0.1.md) (completed stage requirements).

## Principles

- Plan before code: the change artifacts are written and reviewed before
  implementation starts.
- One change = one backlog ID = one git branch, and at most one `In Progress`
  backlog row at a time.
- No commit without explicit user approval. Propose a message, wait, then commit.
- Tasks are the source of truth during implementation; do not archive with
  unchecked tasks.
- Verification happens during implementation, not after archiving.
- Do not push, open a PR, merge, or delete the branch unless explicitly asked.

## 1. Start a change

1. Pick the next item from `openspec/backlog.md` and confirm the lowest unused ID
   for its prefix (`feature-`, `bug-`, `debt-`, `refactor-`, `research-`, `ops-`).
   Use `debt-` for known gaps without a published requirement; promote the row to
   `bug-` if a spec later makes the behavior a requirement violation.
2. Check that the working tree is clean and that nothing else is in flight:

   ```bash
   git status --short
   openspec list
   ```

   `openspec list` must show no other active change — one `In Progress` row at
   a time.

3. Start from an up-to-date `master` and create the branch using the same ID:

   ```bash
   git switch master
   git pull --ff-only     # origin is configured and in sync
   git switch -c <change-id>
   ```

4. Create the change directory and its planning artifacts — `proposal.md`,
   spec delta(s), `design.md`, `tasks.md`:

   ```bash
   openspec new change "<change-id>" --description "<one-line summary>"
   ```

   The CLI also writes `README.md` and `.openspec.yaml` into the directory.
   Those are metadata — do not hand-edit them.

5. Validate the plan:

   ```bash
   openspec validate "<change-id>" --strict
   openspec status --change "<change-id>"
   ```

6. Set the backlog row to `In Progress` and point its design reference at the
   change directory.
7. Propose a commit message for the planning artifacts and **wait for approval**:

   ```text
   docs(<area>): add <change-id> proposal
   ```

   Use the affected area as the scope, not the tool name: `api`, `db`, `auth`,
   `research`, `deploy`, `ci`, `docs`. `openspec` is not a scope; include the change
   ID in the subject when it helps traceability.

   If the user approves, commit only the change artifacts and backlog update. If
   not, edit the artifacts and propose again.

## 2. Development loop

- Load the change context and implement the tasks in dependency order:

  ```bash
  openspec instructions apply --change "<change-id>" --json
  ```

  One task may be marked `[x]` only after its verification step has actually
  been run.
- Split implementation into coherent stages (for example: schema, endpoint,
  integration). Do not wait until the whole feature is finished to commit, and do
  not commit after every tiny edit.
- At the end of each stage:
  1. run the checks relevant to that stage;
  2. update the checkboxes that are genuinely complete;
  3. propose a commit message and **wait for approval**.
- Commit message examples:

  ```text
  feat(api): add the Research list endpoint
  fix(db): keep updated_at fresh on every write
  ops(deploy): bring the container up behind the reverse proxy
  docs(ci): document the GitHub Actions pipeline
  ```

  The scope is the affected area (`api`, `db`, `auth`, `research`, `deploy`, `ci`,
  `docs`), not `openspec` and not necessarily the change ID. Put the change ID in
  the subject or body when it helps traceability.

- If the user rejects a message or the change is incomplete, edit and propose
  again. Never commit "temporarily" while approval is pending.

## 3. Minimal manual verification

When the implementation is complete:

1. Run the minimal acceptance checks from the change's spec and tasks.
2. Record the commands and their results in the change artifact — a short
   verification section in `tasks.md` — and in the conversation. The artifact
   copy is the durable one: a chat transcript is lost with the session.
3. Mark tasks `[x]` only when their check passed.
4. If a check is useful but not required for this change, do not leave an
   unchecked task behind. Move it to the manual testing backlog.

There must be **no unchecked tasks** in `tasks.md` before archiving. If something
cannot be completed, the change is not ready to archive: either finish it, or
remove it from the change scope and put it in the backlog.

## 4. Manual testing backlog

Create `docs/manual-testing-backlog.md` only when the first deferred check
appears. It is a separate, long-lived, git-tracked list, not an OpenSpec
artifact.

Suggested columns:

| ID | Change | Check | Expected result | Status |
|---|---|---|---|---|
| `manual-001-short-name` | `<change-id>` | Steps to perform | Observable success | `Pending` / `Passed` / `Failed` |

Rules:

- A deferred check leaves `tasks.md` and enters this file; it never stays as an
  open task in a change that is about to be archived.
- Link the check to the change that motivated it.
- Update the status after the check is performed; keep the history instead of
  deleting rows.

## 5. Sync and archive

When every task is complete and verified:

1. Re-run validation:

   ```bash
   openspec validate "<change-id>" --strict
   openspec instructions apply --change "<change-id>" --json
   ```

   Check that the apply output reports `progress.remaining: 0`. That is the
   mechanical form of the "no unchecked tasks" rule for the current change.
   `openspec validate --archived` is a CI/lint check for changes that are
   **already** archived; it does not inspect the change you are about to archive.

2. Archive the change. Normal changes update the main specs:

   ```bash
   openspec archive "<change-id>"
   ```

   Use `--skip-specs` only for a change that intentionally has no spec delta
   (pure tooling or documentation), and never to hide an unfinished spec update.
   If `openspec/specs/` is still empty — the first change in the repository —
   the archive creates the main spec tree from the delta.

3. Set the backlog row to `Done`.
4. Verify `openspec list` no longer shows the change as active and the archive
   directory contains it. Optionally run `openspec validate --archived` as a
   post-archive lint check.
5. Propose the final commit message and **wait for approval**:

   ```text
   docs(<area>): archive <change-id>
   ```

6. Commit after approval. Include the archived change, updated specs and backlog
   status in the same commit.

## 6. Final handoff

The archive precedes the merge. The canonical order of the closing steps is:

1. validation and `progress.remaining: 0` (§5);
2. the archive, the backlog row flip to `Done`, and the approved archive
   commit — all on the change branch, so the pull request already contains
   the archived change and the updated specs;
3. the merge of the pull request, on explicit request only. Never merge first
   and archive on `master` afterwards: the archive commit would then bypass
   the CI run and the review of the pull request.

After the final commit, report:

- the branch name;
- a 4–5 sentence description of the change **in English**, covering what was
  built, why, the main behavior/impact, and how it was verified.

Do not merge, push or open a pull request unless the user asks for it.

## Quick checklist

- [ ] Clean `master` checked out, no other change in flight
- [ ] Branch named after the backlog ID, change directory created
- [ ] Proposal, specs, design and tasks validated
- [ ] Planning commit approved and created
- [ ] Each implementation stage committed only after approval
- [ ] Minimal manual checks run and passing
- [ ] No unchecked tasks remain
- [ ] Deferred checks moved to `docs/manual-testing-backlog.md`
- [ ] Change archived and backlog row marked `Done`
- [ ] Archive commit approved and created
- [ ] Archive committed on the branch *before* any merge of its pull request
- [ ] Branch name and 4–5 sentence English summary reported
