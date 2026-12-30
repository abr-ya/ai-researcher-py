# Demo client

Browser demo shell for the Math Tutor technical sprint. This module is a
standalone React + TypeScript + Vite client; it is not part of the FastAPI
application, its Docker image, or `uv.lock`. No API, LLM, or tester
credential is needed to install, run, check, or build it.

The page offers a protected learner journey for Math Tutor v0.2: a welcoming
learner home with three supported levels, an exercise workspace showing the
original and current equation, a focused step input, contextual hint and
Ask Tutor actions, an in-memory chat-style dialogue with the learner request
(step, question text, or prompt to request a hint) paired with the tutor
response and newest exchanges first, server-confirmed completion with
next-exercise/home actions, and clear recovery states. The bounded dialogue
sits above the inputs, and equations and messages wrap safely. On a conflict or uncertain message result the client
reads the session before a deliberate retry; on expiry or restart it returns
to a safe new-exercise state. The Math token, conversation and timeline live
only in page memory, so a reload starts without an exercise.

The existing technical fixed-model-smoke view is retained behind the
secondary "Техническая проверка" control. An active tester reads the fixed
server question and only their own history through `GET /api/demo/v1/model-smoke`.
The real-action button sends only an empty JSON object to
`POST /api/demo/v1/model-smoke`; the server chooses the question, model and
record owner. The technical view labels a successful answer as a real technical
smoke, not as a tutoring result, and shows reported usage or "unknown" plus
recent records and totals. A disabled action (404), quota refusal (429), safe
service failure (503), or network error shows an unavailable/failure state
without inventing an answer. A suspended or revoked session hides private
records and follows the existing access flow. The fixture selector stays
available only in local development, is clearly labeled as sample data, and is
stripped from the production build.

This change is local UX only: hosted v0.2 deployment and hosted learner
acceptance wait for v0.1 release closure (`ops-022` including MT20 evidence,
`ops-025`, `feature-038`) and a separate approved change.

The production build uses the `/demo/` base, so its assets are referenced as
`/demo/assets/...`. There is no client-side router dependency: the login and
protected views are switched with the History API at `/demo/login/` and
`/demo/`.

All API calls use same-origin relative paths only. The client posts only the
tester's own `username` and `secret` to the session route, leaves the
HttpOnly session cookie to the browser, and never reads, stores, or sends its
contents. Nothing in this module may contain or request a backend or provider
credential, including a browser-supplied `X-API-Key` or `VITE_*` secret.

## Requirements

- Node.js and npm available on the build host.

## Commands

Run all commands from this `demo/` directory:

```bash
npm ci          # install the exact dependency set from package-lock.json
npm run dev     # local development server on http://127.0.0.1:5173
npm test        # offline client checks (vitest + jsdom)
npm run build   # type-check (tsc -b) and production build into dist/
```

`npm ci` requires the committed `package-lock.json`; it never mutates it.
`npm test` and `npm run build` are fully offline and secret-free. `npm run
dev` serves the learner flow and shows the development fixture selector inside
the secondary technical view; the production `dist/` build keeps the technical
view without development-only fixture controls. The real technical action
remains unavailable until the API's separate `DEMO_MODEL_SMOKE_ENABLED` flag,
exact `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN`, provider credentials and durable call
budget are configured by the operator. No live model call is made by build or
test.

For local sign-in against a backend, the Vite development server proxies
`/api/demo` to `DEMO_DEV_BACKEND` (default `http://127.0.0.1:8000`). When the
target is local, the proxy reads the local repository `.env` `API_KEY` on the
Node side and injects it as `X-API-Key`; the key never enters the client
bundle. A remote target such as the VPS gateway should inject its own key, so
the local key is not sent unless `DEMO_DEV_API_KEY` is explicitly set; the dev
proxy forwards the remote target `Origin` (override with `DEMO_DEV_ORIGIN`) so
the exact-Origin Math gateway accepts local mutations. Run the development
server through `http://localhost:5173` so the secure session cookie is accepted
by the browser.

## Local Math Tutor pilot

Use the disposable local PostgreSQL from `docker/compose.test.yml`. The example
values below are development-only; never point this flow at Neon or the VPS.
Run the backend commands from the repository root in one shell:

```bash
docker compose -f docker/compose.test.yml up -d --wait
export APP_ENV=development
export LLM_ENABLED=false
export TMDB_ENABLED=false
export DEMO_MODEL_SMOKE_ENABLED=false
export DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'
export API_KEY='local-demo-key'
export DEMO_SESSION_SECRET='local-demo-session-secret-32-characters'
export MATH_TUTOR_ENABLED=true
export MATH_TUTOR_DEMO_ALLOWED_ORIGIN='http://localhost:5173'
uv run alembic upgrade head
uv run python -m app.cli.demo_testers add localpilot
uv run fastapi dev
```

The tester command prints a temporary local secret. Keep it private and use it
with `localpilot` in the browser login form. In a second shell, run:

```bash
cd demo
DEMO_DEV_API_KEY='local-demo-key' npm run dev
```

Open `http://localhost:5173/demo/login/`. The Vite proxy adds the local API
key server-side; the browser sends only its tester cookie and independent Math
token. Start an exercise, try an incorrect step, an equivalent equality, a
hint and a question; the workspace shows the server verdict and timeline, and
a degraded question response is visibly labelled. The generated equation is
random, so solve the one shown rather than using a canned answer. Stop the
servers and run `docker compose -f docker/compose.test.yml down` from the root
when finished. Do not run pytest against this disposable database during the
pilot because the suite clears tester rows between tests.

To check the browser bundle for a backend key after a build, inspect only the
built assets for `X-API-Key`, `LLM_API_KEY` and any actual credential value.
Do not paste credentials into source, Vite environment variables or issue logs.
