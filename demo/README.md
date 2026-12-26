# Demo client

Browser demo shell for the Math Tutor technical sprint. This module is a
standalone React + TypeScript + Vite client; it is not part of the FastAPI
application, its Docker image, or `uv.lock`. No API, LLM, or tester
credential is needed to install, run, check, or build it.

The page is a technical preview of the Math Tutor demo: it offers the tester
sign-in form at `/demo/login/`, restores an existing session through
`GET /api/demo/v1/session`, shows the signed-in or suspended state, and signs
out through `DELETE /api/demo/v1/session`. An active tester reads the fixed
server question and only their own history through `GET /api/demo/v1/model-smoke`.
The real-action button sends only an empty JSON object to
`POST /api/demo/v1/model-smoke`; the server chooses the question, model and
record owner. The page labels a successful answer as a real technical smoke,
not as a tutoring result. It shows reported input/output token counts or
"unknown" for missing values, plus the tester's recent records and totals.
A disabled action (404), quota refusal (429), safe service failure (503),
or network error shows an unavailable/failure state without inventing an answer.
A suspended or revoked session hides private records and follows the existing
access flow. The fixture selector stays available only in local development,
is clearly labeled as sample data, and is stripped from the production build.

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
dev` serves the Math Tutor page with the fixture selector visible; the
production `dist/` build shows the real-action page without development-only
fixture controls. The real action remains unavailable until the API's separate
`DEMO_MODEL_SMOKE_ENABLED` flag, exact `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN`,
provider credentials and durable call budget are configured by the operator.
No live model call is made by build or test.

For local sign-in against a backend, the Vite development server proxies
`/api/demo` to `DEMO_DEV_BACKEND` (default `http://127.0.0.1:8000`). When the
target is local, the proxy reads the local repository `.env` `API_KEY` on the
Node side and injects it as `X-API-Key`; the key never enters the client
bundle. A remote target such as the VPS gateway should inject its own key, so
the local key is not sent unless `DEMO_DEV_API_KEY` is explicitly set. Run the
development server through `http://localhost:5173` so the secure session
cookie is accepted by the browser.

To check the browser bundle for a backend key after a build, inspect only the
built assets for `X-API-Key`, `LLM_API_KEY` and any actual credential value.
Do not paste credentials into source, Vite environment variables or issue logs.
