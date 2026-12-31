/** Same-origin Math Tutor client. The independent session token stays with the caller. */

export const MATH_SESSIONS_PATH = "/api/demo/v1/math-tutor/sessions";

export type MathLevel = "basic" | "standard" | "challenge";
export type MathFeedback = {
  code: string;
  message: string;
  degraded: boolean;
};
export type MathSnapshot = {
  id: string;
  level: MathLevel;
  initial_equation: string;
  current_equation: string;
  status: "active" | "solved";
  revision: number;
  hint_level: number;
  remaining_messages: number;
  expires_at: string;
  last_feedback: MathFeedback | null;
};
export type MathCreation = { session: MathSnapshot; token: string };
export type MathMessage =
  | { type: "step" | "question"; text: string; expected_revision: number }
  | { type: "hint"; expected_revision: number };
export type MathLimitReason =
  | "demo_session"
  | "message_limit"
  | "question_rate"
  | "unknown";
export type MathFailureReason =
  | "network"
  | "server"
  | "request"
  | "invalid_response";
export type MathResult<T> =
  | { kind: "ok"; value: T }
  | { kind: "suspended"; username: string; notice: string }
  | { kind: "limit"; reason: MathLimitReason }
  | { kind: "failure"; reason: MathFailureReason }
  | { kind: "signed-out" | "disabled" | "missing" | "conflict" | "unavailable" };

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
}

function boundedText(value: unknown, max: number): value is string {
  return typeof value === "string" && value.length > 0 && value.length <= max;
}

function count(value: unknown, max: number): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0 && value <= max;
}

function parseFeedback(value: unknown): MathFeedback | null | undefined {
  if (value === null) return null;
  const item = record(value);
  if (!item || !boundedText(item.code, 40) || !boundedText(item.message, 1000)
      || typeof item.degraded !== "boolean") return undefined;
  return { code: item.code, message: item.message, degraded: item.degraded };
}

function parseSnapshot(value: unknown): MathSnapshot | null {
  const item = record(value);
  if (!item || !boundedText(item.id, 64) || item.capability !== "math-tutor"
      || item.capability_version !== "0.1"
      || !["basic", "standard", "challenge"].includes(String(item.level))
      || !boundedText(item.initial_equation, 256)
      || !boundedText(item.current_equation, 256)
      || (item.status !== "active" && item.status !== "solved")
      || !count(item.revision, 40) || !count(item.hint_level, 2)
      || !count(item.remaining_messages, 40)
      || !boundedText(item.expires_at, 64)) return null;
  const feedback = parseFeedback(item.last_feedback);
  if (feedback === undefined) return null;
  return {
    id: item.id,
    level: item.level as MathLevel,
    initial_equation: item.initial_equation,
    current_equation: item.current_equation,
    status: item.status,
    revision: item.revision,
    hint_level: item.hint_level,
    remaining_messages: item.remaining_messages,
    expires_at: item.expires_at,
    last_feedback: feedback,
  };
}

function parseCreation(value: unknown): MathCreation | null {
  const item = record(value);
  const session = parseSnapshot(item?.session);
  const token = item?.session_token;
  return session && boundedText(token, 512)
    ? { session, token }
    : null;
}

function parseRead(value: unknown): MathSnapshot | null {
  return parseSnapshot(record(value)?.session);
}

async function parseLimitReason(response: Response): Promise<MathLimitReason> {
  try {
    const error = record(record(await response.json())?.error);
    const message = error?.message;
    if (message === "Demo session limit reached") return "demo_session";
    if (message === "Session message limit reached") return "message_limit";
    if (message === "Question rate limit reached") return "question_rate";
  } catch {
    // Fall through to the generic 429 message when the body is missing or malformed.
  }
  return "unknown";
}

async function request<T>(
  path: string,
  method: "GET" | "POST",
  parser: (body: unknown) => T | null,
  missingKind: "disabled" | "missing",
  token?: string,
  body?: object,
): Promise<MathResult<T>> {
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: {
        ...(body ? { "Content-Type": "application/json" } : {}),
        ...(token ? { "X-Math-Session-Token": token } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
  } catch {
    return { kind: "failure", reason: "network" };
  }
  if (response.status === 401) return { kind: "signed-out" };
  if (response.status === 404) return { kind: missingKind };
  if (response.status === 409) return { kind: "conflict" };
  if (response.status === 429) {
    return { kind: "limit", reason: await parseLimitReason(response) };
  }
  if (response.status === 503) return { kind: "unavailable" };
  if (!response.ok) {
    return {
      kind: "failure",
      reason: response.status >= 500 ? "server" : "request",
    };
  }
  let value: unknown;
  try {
    value = await response.json();
  } catch {
    return { kind: "failure", reason: "invalid_response" };
  }
  const notice = record(value);
  if (notice?.status === "suspended" && boundedText(notice.username, 255)) {
    return {
      kind: "suspended", username: notice.username,
      notice: boundedText(notice.notice, 255) ? notice.notice : "Demo access is suspended",
    };
  }
  const parsed = parser(value);
  return parsed === null
    ? { kind: "failure", reason: "invalid_response" }
    : { kind: "ok", value: parsed };
}

export function createMathSession(level: MathLevel): Promise<MathResult<MathCreation>> {
  return request(MATH_SESSIONS_PATH, "POST", parseCreation, "disabled", undefined, { level });
}

export function readMathSession(id: string, token: string): Promise<MathResult<MathSnapshot>> {
  return request(`${MATH_SESSIONS_PATH}/${encodeURIComponent(id)}`, "GET", parseRead, "missing", token);
}

export function sendMathMessage(
  id: string, token: string, message: MathMessage,
): Promise<MathResult<MathSnapshot>> {
  return request(
    `${MATH_SESSIONS_PATH}/${encodeURIComponent(id)}/messages`,
    "POST", parseRead, "missing", token, message,
  );
}
