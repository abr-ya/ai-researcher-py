# CLAUDE.md

Project instructions for Claude Code. **The single source of truth is `AGENTS.md`**, which is imported below with an `@`-import and is therefore always pulled into the context in full.

@AGENTS.md

## Rules for working with the documentation

- **Do not duplicate the contents of `AGENTS.md` in this file.** Everything an agent needs to know about the project lives in `AGENTS.md`; this file only holds what is specific to Claude Code.
- When `AGENTS.md` changes, edit it — not this file. This file only needs updating when Claude Code-specific rules appear.
- `README.md` is user documentation (for humans), `AGENTS.md` is a technical memo (for agents). Do not mix them: an API change usually requires touching both, but the files have different purposes.
- Everything in this repository is written in English: the product documents under `docs/` (`ROADMAP.md`, `MVP_0.1.md`), the OpenSpec artifacts under `openspec/`, and these instructions.

## Claude Code specifics in this project

- **CLI version.** Claude Code `2.1.335` is installed. `AGENTS.md` support starts at `v2.1.277`, so the file is picked up automatically in every session; the import above pulls it in in full regardless.
- **The `@AGENTS.md` import is relative** to the directory of `CLAUDE.md`, i.e. the project root. There is no need to change the path.
- **No duplication.** With an `@`-import the contents of `AGENTS.md` are substituted once, not read both by the import and separately.
- **A missing import is skipped silently** — if `AGENTS.md` is renamed or deleted, the file simply stops being loaded with no explicit error. Check that it is still there if the instructions "disappear".
- **The OpenSpec skills are installed.** `/openspec`, `/openspec-propose`, `/openspec-apply-change`, `/openspec-archive-change`, `/openspec-explore`, `/openspec-update-change` and `/openspec-sync-specs` are available. `docs/openspec-workflow.md` is the project-specific operating loop and takes precedence over the generic skill when the two differ — in particular, it requires explicit user approval before every commit.
- **The project is greenfield.** There is no application code yet. Do not assume an `app/` package, a `pyproject.toml` or a test suite exists — check `openspec/backlog.md` for what is planned and what has actually landed.
- **Project memory.** `AGENTS.md`, `README.md`, `openspec/backlog.md` and this file are tracked by git. Before pushing changes, make sure `git status` shows the expected set of files — otherwise new documentation never reaches the repository.
- **The remote is configured.** `origin` points to `git@github.com:abr-ya/ai-researcher-py.git`.
  Start every change from an up-to-date `master` (`git pull --ff-only`); `git push`, pull
  requests and merges happen only on explicit request.
