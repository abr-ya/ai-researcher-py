# Demo client

Browser demo shell for the Math Tutor technical sprint. This module is a
standalone React + TypeScript + Vite client; it is not part of the FastAPI
application, its Docker image, or `uv.lock`. No API, LLM, or tester
credential is needed to install, run, check, or build it.

The page is a technical preview of the Math Tutor demo: it offers the tester
sign-in form at `/demo/login/`, restores an existing session through
`GET /api/demo/v1/session`, shows the signed-in or suspended state, signs out
through `DELETE /api/demo/v1/session`, and shows the fixed smoke question with
fixture-driven idle, pending, result, and failure states. No live request to
a model or a tutoring API happens in this stage, and the page does not claim a
real tutoring answer. The fixture selector is available only in local
development and is stripped from the production build.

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
production `dist/` build shows only the technical page content without the
development-only fixture controls.
