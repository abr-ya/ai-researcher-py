# ADR 0002 — CAP-001 Movie Research integration: separate route, tool-capable provider extension

- Status: **Accepted** — H2 `GO WITH DEPENDENCIES` approved by the owner on 2026-12-20
- Date: 2026-12-20
- Change: `research-004-movie-research-architecture-audit`
- Evidence: [`../architecture/audit.md`](../architecture/audit.md) (base SHA
  `82ce39387926fe1dc7a4e4cce70740dd06cb7033`, tested SHA `083eaf1`, sections §1–§8)

## Context

CAP-001 Movie Research v0.1 is the approved first Product Track MVP
(`docs/capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md`). Before committing to
a movie endpoint or a shared tool mechanism, the audit verified what actually exists
at the base SHA: a proven text-only LLM boundary (`app/core/llm.py`,
`app/core/llm_polza.py`) that no endpoint uses yet, a green compatibility baseline
(ruff clean, 384 tests passing, OpenAPI inspected — audit §7), and **no** tool
schemas, model tool calling, execution loop, trace, or persistence anywhere in the
code (audit §3). The existing `research` table and Research/health contracts are the
compatibility baseline and need no change (audit §4).

## H1 — early handoff (verified boundaries)

Confirmed extension points (audit §2): a new resource is one module in `app/api/v1/`
plus one router mount — authorization covers it automatically; a new provider is an
`LLMProvider` implementation; new configuration is a `Settings` field documented in
`.env.example`. Protected boundaries: the published Research/health OpenAPI and error
envelope, the `research` table and its migration path, the secret boundaries
(VPS `.env` mode 600; secret-free CI), and the one-active-change workflow rule.
H1 authorizes planning and mock fixtures only, never integration.

## Decision

**H2: GO WITH DEPENDENCIES** for `POST /api/v1/movie-research`.

1. **The separate product route stands.** `POST /api/v1/movie-research` is the
   CAP-001 endpoint; the existing `POST /api/v1/research` body `{title, task}` and
   all MVP 0.1 contracts are untouched (audit §2, §7). No general
   `/api/v1/movie/` resource is created in v0.1.
2. **One named prerequisite, owned separately.** A tool-capable extension of the
   `llm-provider` contract — typed tool schemas, tool calls in the request and
   result, adapter and fake support through the polza gateway — is a Platform
   OpenSpec change promoted after this audit archives. It is additive with defaults,
   so the text-only path and every existing contract/adapter test stay green (audit
   §8). Its backlog ID is assigned at promotion under the workflow's lowest-unused
   rule, respecting the IDs the MVP 0.2 plan already earmarks.
3. **The product change owns the rest.** The CAP-001 change carries the normative
   spec delta for the route, the request/response schemas, the TMDB adapter, the
   tool allowlist with server-side validation, the bounded execution loop, the
   grounded answer, and the in-body trace (MOV-001…015). Draft examples below are
   conceptual, not implemented behavior.
4. **No platform run machinery is required.** CAP-001 v0.1 answers synchronously
   and stores nothing (audit §4): `feature-013`–`015` and `feature-017` are not
   dependencies; `feature-012` (Research prompts) proceeds independently.
5. **Bounded execution is a design requirement, not a nice-to-have.** A synchronous
   request holds one threadpool thread across the LLM + TMDB sequence (audit §5);
   the product change must pin per-request bounds — maximum tool calls and a
   wall-clock deadline below the 30 s LLM deadline chain — so the answer degrades
   safely instead of starving the pool.

## Draft contract (conceptual — no movie endpoint exists today)

Authorization: the existing `X-API-Key` header, inherited from the versioned router
(audit §2); errors use the published `{"error": {code, message}}` envelope (audit §6).

Request (draft):

```json
POST /api/v1/movie-research
{"query": "Find films similar to Inception (2010)"}
```

Response (draft, success — the success status and final field set are the product
change's spec delta):

```json
{
  "request_id": "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0",
  "answer": "Grounded markdown answer…",
  "sources": [
    {"tool": "search_movies", "movie_id": 27205, "title": "Inception",
     "release_date": "2010-12-16"}
  ],
  "trace": [
    {"event": "tool_call", "tool": "search_movies",
     "arguments": {"title": "Inception", "year": 2010}},
    {"event": "tool_result", "movie_id": 27205, "status": "ok"}
  ],
  "usage": {"input_tokens": 812, "output_tokens": 240}
}
```

Provider/tool boundaries: the polza adapter remains the only SDK import and stays
text-plus-tools; TMDB tools are server-defined, allowlisted, validated and executed
by the service layer — the model selects, the server decides. Configuration follows
the `LLM_*` pattern (audit §6): a `TMDB_*` settings block — disabled-by-default
switch, `SecretStr` token, fixed https base URL, timeout — documented in
`.env.example`, secret only on the VPS.

## Unresolved items (owned by the named changes)

- Final movie request/response fields and success status — the product change's
  spec delta (MOV-001).
- Model tool-call reliability through the polza gateway — UNKNOWN until a bounded,
  budgeted live probe during the MOV stages (CAP backlog M4; never in CI).
- Currency/cost policy (the gateway bills in RUB) — cost is reported only when
  supportable; same open question as platform `feature-017`.
- Threadpool capacity under concurrent tool loops — UNKNOWN (audit §5); the
  per-request bounds of decision 5 are the mitigation, measurement deferred.
- Whether saved movie-research history is ever wanted — a separate future change
  with its own migration (audit §4); explicitly out of v0.1.

A `HOLD` is not warranted: every gap is owned, bounded and testable offline, and no
existing contract has to change. A plain `GO` is not warranted either: the
tool-capable contract extension is a real prerequisite that must land first, as its
own reviewed change.
