# Tasks

## 1. Project metadata and dependency lock

- [x] 1.1 Create `pyproject.toml` with the project metadata, `requires-python = ">=3.13,<3.14"`, the MVP 0.1 runtime dependencies, the `dev` dependency group and the hatchling build backend targeting the `app` package — verify with `uv sync` that the project installs and `uv run python -c "import app"` succeeds
- [x] 1.2 Generate `uv.lock` with `uv lock` and commit it — verify with `uv lock --check` that the lockfile is up to date and with `uv sync --frozen` that the install reproduces the locked versions without touching the lockfile
- [x] 1.3 Add the Ruff configuration to `pyproject.toml` (`target-version = "py313"`, `line-length = 100`, rules `E`, `F`, `I`, `UP`, `B`, per-file ignore for `__init__.py`) — verify with `uv run ruff check .` that the configuration is loaded and the tree is clean

## 2. Toolchain pin and ignore rules

- [x] 2.1 Add a `.python-version` file pinning the interpreter to 3.13 — verify with `uv run python -V` that the reported version is 3.13.x and not the system interpreter
- [x] 2.2 Extend `.gitignore` with the Python, uv and editor artifacts of the new project, keeping `.env.example` tracked — verify with `git check-ignore -v .env` that a real environment file is ignored and with `git check-ignore .env.example` that the example file is not ignored

## 3. Application package layout

- [x] 3.1 Create the `app` package with the layer packages `app/api/v1`, `app/core`, `app/models`, `app/schemas`, `app/repositories` and `app/services`, each with an `__init__.py` and no placeholder modules — verify with `uv run python -c "import app.api.v1, app.core, app.models, app.schemas, app.repositories, app.services"` that every layer package imports from an installed project

## 4. Configuration contract and user documentation

- [x] 4.1 Add `.env.example` listing `APP_ENV`, `APP_NAME`, `API_V1_PREFIX`, `DATABASE_URL`, `API_KEY` and `LOG_LEVEL`, with empty values for the secrets — verify by reading the file that all six settings are present and that `DATABASE_URL` and `API_KEY` carry no value
- [x] 4.2 Update the "Getting started" section of `README.md` to the real state — the project installs with `uv sync`, the application code arrives with `feature-002` — verify by running the documented commands as written and confirming the described state matches the repository

## 5. Final verification

- [x] 5.1 Run the full check sequence from a clean state — `uv sync --frozen`, `uv run ruff check .` and the layer-package import — and confirm it passes with an unchanged `uv.lock`
- [x] 5.2 Record the commands and their results in the verification section below, and confirm `git status` shows only the intended files

## Verification

Run on 2026-12-09 on Linux (Mint 21.3) with uv 0.13.13, starting from a virtual
environment recreated from scratch — `uv venv --clear --python 3.13` — so the results
below come from an empty environment rather than from an incremental update.

| Command | Result |
|---|---|
| `uv venv --clear --python 3.13` | `Creating virtual environment at: .venv` — CPython 3.13.18 |
| `uv sync --frozen` | 39 packages installed from `uv.lock`, lockfile untouched |
| `uv lock --check` | `Resolved 39 packages` — lockfile up to date |
| `git status --short uv.lock` | empty — the install did not change the locked versions |
| `uv run python -V` | `Python 3.13.18` — not the system interpreter |
| `uv run ruff check .` | `All checks passed!` |
| `uv run python -c "import app.api.v1, app.core, app.models, app.schemas, app.repositories, app.services"` | `all layer packages import` |
| `git status --short` | empty — the change contains exactly the intended files |

## Workflow follow-up

- Archive the change after every task is checked and the verification section is filled in.
- Verify the archived result with `openspec list` and mark the backlog row `Done`.
