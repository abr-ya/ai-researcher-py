import { afterEach, describe, expect, it, vi } from "vitest";
import {
  MATH_SESSIONS_PATH, createMathSession, readMathSession, sendMathMessage,
} from "./mathTutorClient";

const ID = "a4190bdb-7de8-45e9-9880-300b8b2df930";
const TOKEN = "private-math-token";

function snapshot(overrides: Record<string, unknown> = {}) {
  return {
    id: ID, capability: "math-tutor", capability_version: "0.1",
    level: "standard", initial_equation: "2x + 4 = 16", current_equation: "2x + 4 = 16",
    status: "active", revision: 0, hint_level: 0, remaining_messages: 40,
    expires_at: "2026-12-28T14:00:00Z", last_feedback: null, ...overrides,
  };
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function mockResponse(status: number, body: unknown) {
  const mocked = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) => jsonResponse(status, body));
  vi.stubGlobal("fetch", mocked);
  return mocked;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Math Tutor demo client", () => {
  it("creates a server-owned session and accepts only a bounded safe snapshot", async () => {
    const fetchMock = mockResponse(201, { session_token: TOKEN, session: snapshot() });
    expect(await createMathSession("standard")).toEqual({
      kind: "ok", value: { token: TOKEN, session: {
        id: ID, level: "standard", initial_equation: "2x + 4 = 16",
        current_equation: "2x + 4 = 16", status: "active", revision: 0,
        hint_level: 0, remaining_messages: 40, expires_at: "2026-12-28T14:00:00Z",
        last_feedback: null,
      } },
    });
    expect(fetchMock).toHaveBeenCalledWith(MATH_SESSIONS_PATH, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: '{"level":"standard"}',
    });
  });

  it("reads and messages with the independent token only in the header", async () => {
    const fetchMock = mockResponse(200, { session: snapshot({
      revision: 1, remaining_messages: 39,
      last_feedback: { code: "hint", message: "Подсказка", degraded: false },
    }) });
    expect((await readMathSession(ID, TOKEN)).kind).toBe("ok");
    const message = { type: "step" as const, text: "2x=12", expected_revision: 0 };
    expect((await sendMathMessage(ID, TOKEN, message)).kind).toBe("ok");
    const readCall = fetchMock.mock.calls[0];
    const postCall = fetchMock.mock.calls[1];
    expect(readCall[0]).toBe(`${MATH_SESSIONS_PATH}/${ID}`);
    expect(readCall[1]).toEqual({
      method: "GET", credentials: "same-origin", headers: { "X-Math-Session-Token": TOKEN },
    });
    expect(postCall[0]).toBe(`${MATH_SESSIONS_PATH}/${ID}/messages`);
    expect(postCall[1]).toEqual({
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-Math-Session-Token": TOKEN },
      body: JSON.stringify(message),
    });
    expect(JSON.stringify(fetchMock.mock.calls)).not.toContain("X-API-Key");
    expect(readCall[0]).not.toContain(TOKEN);
    expect(postCall[0]).not.toContain(TOKEN);
  });

  it.each([
    [401, { kind: "signed-out" }],
    [404, { kind: "disabled" }],
    [409, { kind: "conflict" }],
    [503, { kind: "unavailable" }],
    [500, { kind: "failure", reason: "server" }],
    [400, { kind: "failure", reason: "request" }],
  ] as const)("classifies create status %i with its failure category", async (status, expected) => {
    mockResponse(status, { error: { code: "safe" } });
    expect(await createMathSession("basic")).toEqual(expected);
  });

  it.each([
    ["Demo session limit reached", "demo_session"],
    ["Session message limit reached", "message_limit"],
    ["Question rate limit reached", "question_rate"],
    ["Some other limit", "unknown"],
  ] as const)("reads the fixed 429 message %s as %s", async (message, reason) => {
    mockResponse(429, { error: { code: "http_error", message } });
    expect(await createMathSession("basic")).toEqual({ kind: "limit", reason });
  });

  it("uses the unknown limit reason for a malformed or missing 429 body", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("not json", { status: 429 })));
    expect(await createMathSession("basic")).toEqual({ kind: "limit", reason: "unknown" });
  });

  it("classifies a missing read separately from a disabled create", async () => {
    mockResponse(404, { error: { code: "not_found" } });
    expect(await readMathSession(ID, TOKEN)).toEqual({ kind: "missing" });
  });

  it("recognizes the suspended notice before parsing a product snapshot", async () => {
    mockResponse(200, { username: "alice", status: "suspended", notice: "Demo access is suspended" });
    expect(await createMathSession("challenge")).toEqual({
      kind: "suspended", username: "alice", notice: "Demo access is suspended",
    });
  });

  it.each([
    { session_token: TOKEN, session: snapshot({ revision: -1 }) },
    { session_token: TOKEN, session: snapshot({ current_equation: "x".repeat(257) }) },
    { session_token: TOKEN, session: snapshot({ last_feedback: { code: "hint", message: "x", degraded: "no" } }) },
    { session_token: "", session: snapshot() },
    { session_token: TOKEN, session: { ...snapshot(), capability: "other" } },
  ])("rejects malformed or unbounded creation data", async (body) => {
    mockResponse(201, body);
    expect(await createMathSession("standard")).toEqual({ kind: "failure", reason: "invalid_response" });
  });

  it("classifies malformed 200 JSON as an invalid response", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("not json", { status: 200 })));
    expect(await createMathSession("standard")).toEqual({ kind: "failure", reason: "invalid_response" });
  });

  it("treats a network error as uncertain and never writes browser persistence", async () => {
    const localGet = vi.spyOn(Storage.prototype, "getItem");
    const localSet = vi.spyOn(Storage.prototype, "setItem");
    const mocked = vi.fn(async () => { throw new Error("offline"); });
    vi.stubGlobal("fetch", mocked);
    expect(await sendMathMessage(ID, TOKEN, { type: "hint", expected_revision: 2 }))
      .toEqual({ kind: "failure", reason: "network" });
    expect(localGet).not.toHaveBeenCalled();
    expect(localSet).not.toHaveBeenCalled();
  });
});
