import { StrictMode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MathExercise } from "./MathExercise";
import { MATH_SESSIONS_PATH } from "./mathTutorClient";

const ID = "a4190bdb-7de8-45e9-9880-300b8b2df930";
const TOKEN = "private-session-token";

function snapshot(overrides: Record<string, unknown> = {}) {
  return {
    id: ID, capability: "math-tutor", capability_version: "0.1", level: "standard",
    initial_equation: "2x + 4 = 16", current_equation: "2x + 4 = 16",
    status: "active", revision: 0, hint_level: 0, remaining_messages: 40,
    expires_at: "2026-12-28T14:00:00Z", last_feedback: null, ...overrides,
  };
}

function response(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

type Handler = (url: string, init?: RequestInit) => Response | Promise<Response>;
function mockFetch(handler: Handler) {
  const mocked = vi.fn(async (url: string, init?: RequestInit) => handler(url, init));
  vi.stubGlobal("fetch", mocked);
  return mocked;
}

async function startExercise() {
  fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
  await screen.findByText("Исходное уравнение: 2x + 4 = 16");
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("MathExercise", () => {
  it("handles creation after React StrictMode remounts effects in development", async () => {
    mockFetch(() => response(201, { session_token: TOKEN, session: snapshot() }));
    render(<StrictMode><MathExercise onAccessChange={vi.fn()} /></StrictMode>);
    await startExercise();
    expect(screen.getByText("Текущее уравнение: 2x + 4 = 16")).toBeTruthy();
  });

  it("creates at the selected level, handles wrong and accepted steps, then solves", async () => {
    let turns = 0;
    const fetchMock = mockFetch((_url, init) => {
      if (init?.method === "POST" && !String(_url).endsWith("/messages")) {
        return response(201, { session_token: TOKEN, session: snapshot({ level: "basic" }) });
      }
      turns += 1;
      const state = turns === 1
        ? snapshot({ revision: 1, remaining_messages: 39,
          last_feedback: { code: "incorrect", message: "Проверьте равенство", degraded: false } })
        : turns === 2
          ? snapshot({ revision: 2, remaining_messages: 38, current_equation: "2x=12",
            last_feedback: { code: "accepted", message: "Верный шаг", degraded: false } })
          : snapshot({ revision: 3, remaining_messages: 37, current_equation: "x=6", status: "solved",
            last_feedback: { code: "solved", message: "Решено", degraded: false } });
      return response(200, { session: state });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Уровень"), { target: { value: "basic" } });
    await startExercise();
    expect(screen.getByText("Уровень: Базовый")).toBeTruthy();

    for (const [step, expected] of [["2x=20", "Проверьте равенство"], ["2x=12", "Верный шаг"], ["x=6", "Решено"]]) {
      fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: step } });
      fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
      await screen.findByText("Обратная связь: " + expected);
    }
    expect(screen.getByText("Текущее уравнение: x=6")).toBeTruthy();
    expect(screen.getByText("Упражнение решено.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Проверить шаг" })).toBeNull();
    const posts = fetchMock.mock.calls.filter(([url]) => url.endsWith("/messages"));
    expect(posts.map(([, init]) => JSON.parse(String(init?.body)).expected_revision)).toEqual([0, 1, 2]);
    fireEvent.click(screen.getByRole("button", { name: "Новое упражнение" }));
    expect(screen.getByRole("button", { name: "Начать упражнение" })).toBeTruthy();
  });

  it("shows two hints and honestly labels the fixed question fallback", async () => {
    let turn = 0;
    mockFetch((url) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      turn += 1;
      return response(200, { session: snapshot({
        revision: turn, hint_level: Math.min(turn, 2), remaining_messages: 40 - turn,
        last_feedback: turn < 3
          ? { code: "hint", message: `Подсказка ${turn}`, degraded: false }
          : { code: "fallback", message: "Свободные вопросы пока недоступны", degraded: true },
      }) });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Обратная связь: Подсказка 1");
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Обратная связь: Подсказка 2");
    fireEvent.change(screen.getByLabelText("Свободный вопрос"), { target: { value: "Почему?" } });
    fireEvent.click(screen.getByRole("button", { name: "Задать вопрос" }));
    await screen.findByText("Временный ограниченный ответ, не ответ модели:");
    expect(screen.getByText("Обратная связь: Свободные вопросы пока недоступны")).toBeTruthy();
    expect(screen.getByText(/подсказок: 2; сообщений осталось: 37/)).toBeTruthy();
  });

  it("renders a model explanation normally and labels any degraded feedback", async () => {
    let turn = 0;
    mockFetch((url) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      turn += 1;
      return response(200, { session: snapshot({
        revision: turn, remaining_messages: 40 - turn,
        last_feedback: turn === 1
          ? { code: "explanation", message: "Равенство сохраняется.", degraded: false }
          : { code: "off_topic", message: "Ограниченный ответ.", degraded: true },
      }) });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.change(screen.getByLabelText("Свободный вопрос"), { target: { value: "Почему?" } });
    fireEvent.click(screen.getByRole("button", { name: "Задать вопрос" }));
    await screen.findByText("Обратная связь: Равенство сохраняется.");
    expect(screen.queryByText("Временный ограниченный ответ, не ответ модели:")).toBeNull();
    fireEvent.change(screen.getByLabelText("Свободный вопрос"), { target: { value: "Ещё вопрос" } });
    fireEvent.click(screen.getByRole("button", { name: "Задать вопрос" }));
    await screen.findByText("Временный ограниченный ответ, не ответ модели:");
    expect(screen.getByText("Обратная связь: Ограниченный ответ.")).toBeTruthy();
  });

  it.each([
    [404, "выключен"], [429, "Слишком много запросов или лимит исчерпан"], [503, "временно недоступен"],
  ])("shows a safe creation error for %i", async (status, phrase) => {
    mockFetch(() => response(status, { error: { code: "safe" } }));
    render(<MathExercise onAccessChange={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    expect((await screen.findByRole("alert")).textContent).toContain(phrase);
    expect(screen.queryByText(/Исходное уравнение:/)).toBeNull();
  });

  it("blocks duplicate sends and renders markup-like feedback as text", async () => {
    let finish: (value: Response) => void = () => {};
    const waiting = new Promise<Response>((resolve) => { finish = resolve; });
    const fetchMock = mockFetch((url) => url === MATH_SESSIONS_PATH
      ? response(201, { session_token: TOKEN, session: snapshot() })
      : waiting);
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: "2x=12" } });
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    expect(screen.getByRole("button", { name: "Проверить шаг" }).hasAttribute("disabled")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/messages"))).toHaveLength(1);
    finish(response(200, { session: snapshot({ revision: 1, remaining_messages: 39,
      last_feedback: { code: "accepted", message: "<script>alert(1)</script>", degraded: false } }) }));
    expect(await screen.findByText("Обратная связь: <script>alert(1)</script>")).toBeTruthy();
    expect(document.querySelector("script")).toBeNull();
  });

  it("reads after 409, shows the new revision, and waits for deliberate retry", async () => {
    let posts = 0;
    const fetchMock = mockFetch((url, init) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      if (init?.method === "GET") return response(200, { session: snapshot({ revision: 1, remaining_messages: 39 }) });
      posts += 1;
      return posts === 1 ? response(409, { error: { code: "http_error" } })
        : response(200, { session: snapshot({ revision: 2, remaining_messages: 38,
          last_feedback: { code: "accepted", message: "Верно", degraded: false } }) });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: "2x=12" } });
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    await screen.findByText(/Ревизия изменилась/);
    expect(screen.getByText(/Ревизия: 1/)).toBeTruthy();
    expect(posts).toBe(1);
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "GET")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    await screen.findByText("Обратная связь: Верно");
    expect(posts).toBe(2);
  });

  it("reads after an uncertain failure and offers a new exercise when the session vanished", async () => {
    const fetchMock = mockFetch((url, init) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      if (init?.method === "GET") return response(404, { error: { code: "not_found" } });
      throw new Error("connection lost");
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText(/Сессия истекла или была потеряна/);
    expect(screen.getByRole("button", { name: "Начать упражнение" })).toBeTruthy();
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "GET")).toHaveLength(1);
  });

  it("reconciles an uncertain success before a deliberate retry", async () => {
    let posts = 0;
    const fetchMock = mockFetch((url, init) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      if (init?.method === "GET") return response(200, { session: snapshot({ revision: 1,
        remaining_messages: 39, hint_level: 1,
        last_feedback: { code: "hint", message: "Подсказка доставлена", degraded: false },
      }) });
      posts += 1;
      if (posts === 1) throw new Error("response lost");
      return response(200, { session: snapshot({ revision: 2, remaining_messages: 38,
        hint_level: 2, last_feedback: { code: "hint", message: "Вторая подсказка", degraded: false },
      }) });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText(/Состояние проверено после сбоя/);
    expect(screen.getByText(/Ревизия: 1/)).toBeTruthy();
    expect(posts).toBe(1);
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "GET")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Обратная связь: Вторая подсказка");
    expect(posts).toBe(2);
    const lastPost = fetchMock.mock.calls.filter(([url]) => url.endsWith("/messages"))[1];
    expect(JSON.parse(String(lastPost[1]?.body)).expected_revision).toBe(1);
  });

  it("blocks another message until a failed reconciliation read succeeds", async () => {
    let reads = 0;
    const fetchMock = mockFetch((url, init) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      if (init?.method === "GET") {
        reads += 1;
        return reads === 1 ? response(503, { error: { code: "service_unavailable" } })
          : response(200, { session: snapshot({ revision: 1, remaining_messages: 39 }) });
      }
      return response(503, { error: { code: "service_unavailable" } });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText(/Обновите его перед новым сообщением/);
    expect(screen.getByRole("button", { name: "Подсказка" }).hasAttribute("disabled")).toBe(true);
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/messages"))).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Обновить состояние" }));
    await screen.findByText("Состояние упражнения обновлено.");
    expect(screen.getByText(/Ревизия: 1/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Подсказка" }).hasAttribute("disabled")).toBe(false);
  });

  it("clears the session after a missing message response", async () => {
    mockFetch((url) => url === MATH_SESSIONS_PATH
      ? response(201, { session_token: TOKEN, session: snapshot() })
      : response(404, { error: { code: "not_found" } }));
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Сессия недоступна. Начните новое упражнение.");
    expect(screen.getByRole("button", { name: "Начать упражнение" })).toBeTruthy();
  });

  it("reports suspension without exposing a Math snapshot", async () => {
    const onAccessChange = vi.fn();
    mockFetch((url) => url === MATH_SESSIONS_PATH
      ? response(201, { session_token: TOKEN, session: snapshot() })
      : response(200, { username: "alice", status: "suspended", notice: "Demo access is suspended" }));
    render(<MathExercise onAccessChange={onAccessChange} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await waitFor(() => expect(onAccessChange).toHaveBeenCalledWith({
      kind: "suspended", username: "alice", notice: "Demo access is suspended",
    }));
  });

  it("reports access loss without retaining the exercise after unmount", async () => {
    const onAccessChange = vi.fn();
    mockFetch((url) => url === MATH_SESSIONS_PATH
      ? response(201, { session_token: TOKEN, session: snapshot() })
      : response(401, { error: { code: "unauthorized" } }));
    const view = render(<MathExercise onAccessChange={onAccessChange} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await waitFor(() => expect(onAccessChange).toHaveBeenCalledWith({ kind: "signed-out" }));
    view.unmount();
    expect(screen.queryByText(/Текущее уравнение:/)).toBeNull();
  });
});
