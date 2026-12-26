/** Same-origin client for the protected, fixed-question technical model smoke. */

export const MODEL_SMOKE_PATH = "/api/demo/v1/model-smoke";

export type ModelUsage = {
  input_tokens: number | null;
  output_tokens: number | null;
};

export type ModelInteraction = {
  id: string;
  question_id: string;
  outcome: "reserved" | "succeeded" | "failed";
  answer: string | null;
  usage: ModelUsage;
  started_at: string;
  completed_at: string | null;
  duration_ms: number | null;
};

export type ModelHistory = {
  fixed_question: { id: string; text: string };
  items: ModelInteraction[];
  total: number;
  usage_totals: {
    attempts: number;
    input_tokens: number | null;
    output_tokens: number | null;
    unknown_usage: number;
  };
};

export type ModelApiResult<T> =
  | { kind: "ok"; value: T }
  | { kind: "suspended"; username: string; notice: string }
  | { kind: "signed-out" }
  | { kind: "disabled" }
  | { kind: "failure" };

const SUSPENDED_NOTICE = "Demo access is suspended";

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function count(value: unknown): number | null | undefined {
  return value === null ||
    (typeof value === "number" && Number.isSafeInteger(value) && value >= 0)
    ? value
    : undefined;
}

function parseInteraction(value: unknown): ModelInteraction | null {
  const item = record(value);
  const usage = record(item?.usage);
  if (!item || !usage) return null;
  const input = count(usage.input_tokens);
  const output = count(usage.output_tokens);
  if (
    typeof item.id !== "string" ||
    typeof item.question_id !== "string" ||
    !["reserved", "succeeded", "failed"].includes(String(item.outcome)) ||
    !(item.answer === null || (typeof item.answer === "string" && item.answer.length <= 1000)) ||
    input === undefined ||
    output === undefined ||
    typeof item.started_at !== "string" ||
    !(item.completed_at === null || typeof item.completed_at === "string") ||
    count(item.duration_ms) === undefined
  ) return null;
  return {
    id: item.id,
    question_id: item.question_id,
    outcome: item.outcome as ModelInteraction["outcome"],
    answer: item.answer as string | null,
    usage: { input_tokens: input, output_tokens: output },
    started_at: item.started_at,
    completed_at: item.completed_at as string | null,
    duration_ms: item.duration_ms as number | null,
  };
}

function parseHistory(value: unknown): ModelHistory | null {
  const body = record(value);
  const question = record(body?.fixed_question);
  const totals = record(body?.usage_totals);
  if (
    !body || !question || !totals ||
    typeof question.id !== "string" ||
    typeof question.text !== "string" ||
    !Array.isArray(body.items) ||
    body.items.length > 20 ||
    typeof body.total !== "number" ||
    !Number.isSafeInteger(body.total) ||
    body.total < 0 ||
    typeof totals.attempts !== "number" ||
    !Number.isSafeInteger(totals.attempts) ||
    totals.attempts < 0 ||
    count(totals.input_tokens) === undefined ||
    count(totals.output_tokens) === undefined ||
    typeof totals.unknown_usage !== "number" ||
    !Number.isSafeInteger(totals.unknown_usage) ||
    totals.unknown_usage < 0
  ) return null;
  const items = body.items.map(parseInteraction);
  if (items.some((item) => item === null)) return null;
  return {
    fixed_question: { id: question.id, text: question.text },
    items: items as ModelInteraction[],
    total: body.total,
    usage_totals: totals as ModelHistory["usage_totals"],
  };
}

function parseAction(value: unknown): ModelInteraction | null {
  const body = record(value);
  const interaction = parseInteraction(body?.interaction);
  return interaction?.outcome === "succeeded" && interaction.answer
    ? interaction
    : null;
}

async function request<T>(
  method: "GET" | "POST",
  parse: (body: unknown) => T | null,
): Promise<ModelApiResult<T>> {
  try {
    const response = await fetch(MODEL_SMOKE_PATH, {
      method,
      credentials: "same-origin",
      ...(method === "POST"
        ? { headers: { "Content-Type": "application/json" }, body: "{}" }
        : {}),
    });
    if (response.status === 401) return { kind: "signed-out" };
    if (response.status === 404) return { kind: "disabled" };
    if (!response.ok) return { kind: "failure" };
    const body: unknown = await response.json();
    const session = record(body);
    if (session?.status === "suspended" && typeof session.username === "string") {
      return {
        kind: "suspended",
        username: session.username,
        notice: typeof session.notice === "string" ? session.notice : SUSPENDED_NOTICE,
      };
    }
    const value = parse(body);
    return value === null ? { kind: "failure" } : { kind: "ok", value };
  } catch {
    return { kind: "failure" };
  }
}

export function readModelHistory(): Promise<ModelApiResult<ModelHistory>> {
  return request("GET", parseHistory);
}

export function runFixedModelQuestion(): Promise<ModelApiResult<ModelInteraction>> {
  return request("POST", parseAction);
}
