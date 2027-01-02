import { StrictMode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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

describe("MathExercise learner flow", () => {
  it("handles creation after React StrictMode remounts effects in development", async () => {
    mockFetch(() => response(201, { session_token: TOKEN, session: snapshot() }));
    render(<StrictMode><MathExercise onAccessChange={vi.fn()} /></StrictMode>);
    await startExercise();
    expect(screen.getByText("Текущее уравнение: 2x + 4 = 16")).toBeTruthy();
  });

  it("offers a welcoming learner home with all supported levels and a clear start action", async () => {
    const fetchMock = mockFetch(() => response(201, { session_token: TOKEN, session: snapshot() }));
    render(<MathExercise onAccessChange={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Начнём с уравнения" })).toBeTruthy();
    expect(screen.getByRole("radio", { name: /Базовый/ })).toBeTruthy();
    expect(screen.getByRole("radio", { name: /Стандартный/ })).toBeTruthy();
    expect(screen.getByRole("radio", { name: /Сложный/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("radio", { name: /Сложный/ }));
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    await screen.findByText("Исходное уравнение: 2x + 4 = 16");
    const createCall = fetchMock.mock.calls.find(([url]) => url === MATH_SESSIONS_PATH);
    expect(JSON.parse(String(createCall?.[1]?.body))).toEqual({ level: "challenge" });
  });

  it("places step and help controls between the remaining counts and dialogue", async () => {
    mockFetch(() => response(201, { session_token: TOKEN, session: snapshot() }));
    const { container } = render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    const workspace = container.querySelector(".workspace-card");
    const children = Array.from(workspace?.children ?? []);
    expect(children.map((child) => child.className).slice(1, 5)).toEqual([
      "status-meta", "step-form", "help-panel", "dialogue-panel",
    ]);
    expect(screen.getByLabelText("Следующее равенство")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Проверить шаг" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Нужна помощь?" })).toBeTruthy();
  });

  it.each([
    ["basic", "Базовый"],
    ["standard", "Стандартный"],
    ["challenge", "Сложный"],
  ])("creates the requested %s level through the demo API", async (value, label) => {
    const fetchMock = mockFetch(() => response(201, { session_token: TOKEN, session: snapshot() }));
    render(<MathExercise onAccessChange={vi.fn()} />);
    fireEvent.click(screen.getByRole("radio", { name: new RegExp(label) }));
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    await screen.findByText("Исходное уравнение: 2x + 4 = 16");
    const createCall = fetchMock.mock.calls.find(([url]) => url === MATH_SESSIONS_PATH);
    expect(JSON.parse(String(createCall?.[1]?.body))).toEqual({ level: value });
  });

  it("prevents duplicate creation and shows safe creation errors without inventing an exercise", async () => {
    let finish: (value: Response) => void = () => {};
    const waiting = new Promise<Response>((resolve) => { finish = resolve; });
    const fetchMock = mockFetch(() => waiting);
    render(<MathExercise onAccessChange={vi.fn()} />);
    const start = screen.getByRole("button", { name: "Начать упражнение" });
    fireEvent.click(start);
    expect(start.hasAttribute("disabled")).toBe(true);
    fireEvent.click(start);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    finish(response(503, { error: { code: "service_unavailable" } }));
    expect((await screen.findByRole("alert")).textContent).toContain("временно недоступен");
    expect(screen.queryByText(/Исходное уравнение:/)).toBeNull();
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

  it("shows a clear connection error when the trainer cannot be reached", async () => {
    mockFetch(() => { throw new TypeError("network down"); });
    render(<MathExercise onAccessChange={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Не удалось связаться с тренажёром. Проверьте подключение к интернету и попробуйте снова.",
    );
  });

  it("shows a clear server error when the trainer fails unexpectedly", async () => {
    mockFetch(() => response(500, { error: { code: "internal_error", message: "Internal server error" } }));
    render(<MathExercise onAccessChange={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Тренажёр временно не смог ответить. Попробуйте ещё раз через минуту.",
    );
  });

  it("shows the dedicated three-session limit message when creation is refused", async () => {
    mockFetch(() => response(429, {
      error: { code: "http_error", message: "Demo session limit reached" },
    }));
    render(<MathExercise onAccessChange={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    expect((await screen.findByRole("alert")).textContent).toContain("У вас уже три активных упражнения");
    expect(screen.queryByText(/Исходное уравнение:/)).toBeNull();
  });

  it("creates at the selected level, handles wrong and accepted steps, then solves", async () => {
    let turns = 0;
    const fetchMock = mockFetch((_url, init) => {
      if (init?.method === "POST" && !String(_url).endsWith("/messages")) {
        return response(201, { session_token: TOKEN, session: snapshot({ level: "basic" }) });
      }
      turns += 1;
      const state = turns === 1
        ? snapshot({ revision: 1, remaining_messages: 39, level: "basic",
          last_feedback: { code: "incorrect", message: "Проверьте равенство", degraded: false } })
        : turns === 2
          ? snapshot({ revision: 2, remaining_messages: 38, current_equation: "2x=12", level: "basic",
            last_feedback: { code: "accepted", message: "Верный шаг", degraded: false } })
          : snapshot({ revision: 3, remaining_messages: 37, current_equation: "x=6", status: "solved", level: "basic",
            last_feedback: { code: "solved", message: "Решено", degraded: false } });
      return response(200, { session: state });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    fireEvent.click(screen.getByRole("radio", { name: /Базовый/ }));
    await startExercise();
    expect(screen.getByText("Уровень: Базовый")).toBeTruthy();

    for (const [step, expected] of [["2x=20", "Проверьте равенство"], ["2x=12", "Верный шаг"], ["x=6", "Решено"]]) {
      fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: step } });
      fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
      await screen.findByText("" + expected);
    }
    expect(screen.getByText("Текущее уравнение: x=6")).toBeTruthy();
    expect(screen.getByText("Упражнение решено.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Проверить шаг" })).toBeNull();
    const timeline = screen.getByLabelText("Диалог с тренажёром");
    expect(within(timeline).getByText("Шаг не подошёл")).toBeTruthy();
    expect(within(timeline).getByText("Шаг принят")).toBeTruthy();
    expect(within(timeline).getByText("Упражнение решено")).toBeTruthy();
    const posts = fetchMock.mock.calls.filter(([url]) => url.endsWith("/messages"));
    expect(posts.map(([, init]) => JSON.parse(String(init?.body)).expected_revision)).toEqual([0, 1, 2]);
    fireEvent.click(screen.getByRole("button", { name: "К выбору уровня" }));
    expect(screen.getByRole("button", { name: "Начать упражнение" })).toBeTruthy();
    expect(screen.getByRole("radio", { name: /Базовый/ })).toHaveProperty("checked", true);
  });

  it("keeps distinct timeline entries for unsupported and no-progress steps", async () => {
    let turn = 0;
    const cases = [
      ["unsupported", "Проверьте запись шага", "Шаг не распознан"],
      ["no_progress", "Это равенство уже было", "Без изменений"],
    ] as const;
    mockFetch((url) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      const [code, message] = cases[turn++];
      return response(200, { session: snapshot({
        revision: turn, remaining_messages: 40 - turn,
        last_feedback: { code, message, degraded: false },
      }) });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    for (const [input, message] of [["2+2", "Проверьте запись шага"], ["2x+4=16", "Это равенство уже было"]]) {
      fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: input } });
      fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
      await screen.findByText("" + message);
    }
    const timeline = screen.getByLabelText("Диалог с тренажёром");
    expect(within(timeline).getAllByRole("listitem")).toHaveLength(2);
    expect(within(timeline).getByText("Шаг не распознан")).toBeTruthy();
    expect(within(timeline).getByText("Без изменений")).toBeTruthy();
    expect(screen.getByText("Текущее уравнение: 2x + 4 = 16")).toBeTruthy();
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
    await screen.findByText("Подсказка 1");
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Подсказка 2");
    fireEvent.change(screen.getByLabelText("Свободный вопрос"), { target: { value: "Почему?" } });
    fireEvent.click(screen.getByRole("button", { name: "Задать вопрос" }));
    await screen.findByText("Ограниченный ответ");
    expect(screen.getByText("Свободные вопросы пока недоступны")).toBeTruthy();
    expect(screen.getByText(/Осталось сообщений: 37/)).toBeTruthy();
    expect(screen.getByText(/Подсказок: 2/)).toBeTruthy();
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
    await screen.findByText("Равенство сохраняется.");
    expect(screen.queryByText("Ограниченный ответ")).toBeNull();
    fireEvent.change(screen.getByLabelText("Свободный вопрос"), { target: { value: "Ещё вопрос" } });
    fireEvent.click(screen.getByRole("button", { name: "Задать вопрос" }));
    await screen.findByText("Ограниченный ответ");
    expect(screen.getByText("Ограниченный ответ.")).toBeTruthy();
  });

  it("keeps progress on an incorrect step and blocks duplicate hint requests while pending", async () => {
    let finishHint: (value: Response) => void = () => {};
    const waitingHint = new Promise<Response>((resolve) => { finishHint = resolve; });
    let posts = 0;
    const fetchMock = mockFetch((url) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      posts += 1;
      if (posts === 1) return response(200, { session: snapshot({
        revision: 1, remaining_messages: 39,
        last_feedback: { code: "incorrect", message: "Неверно", degraded: false },
      }) });
      return waitingHint;
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: "2x=20" } });
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    await screen.findByText("Неверно");
    expect(screen.getByText("Текущее уравнение: 2x + 4 = 16")).toBeTruthy();
    expect(screen.getByText("2x=20")).toBeTruthy();

    const hint = screen.getByRole("button", { name: "Подсказка" });
    fireEvent.click(hint);
    expect(hint.hasAttribute("disabled")).toBe(true);
    fireEvent.click(hint);
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/messages"))).toHaveLength(2);
    finishHint(response(200, { session: snapshot({
      revision: 2, remaining_messages: 38, hint_level: 1,
      last_feedback: { code: "hint", message: "Начните с вычитания", degraded: false },
    }) }));
    await screen.findByText("Начните с вычитания");
    expect(hint.hasAttribute("disabled")).toBe(false);
  });

  it("shows a chat-style dialogue with question text, hint requests and newest exchanges first", async () => {
    let turn = 0;
    mockFetch((url) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      turn += 1;
      return response(200, { session: snapshot({
        revision: turn, remaining_messages: 40 - turn, hint_level: turn === 1 ? 1 : 0,
        last_feedback: turn === 1
          ? { code: "hint", message: "Подсказка про шаг", degraded: false }
          : { code: "explanation", message: "Ответ про правило", degraded: false },
      }) });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Подсказка про шаг");
    fireEvent.change(screen.getByLabelText("Свободный вопрос"), {
      target: { value: "Стоит ли умножить обе части на 4?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Задать вопрос" }));
    await screen.findByText("Ответ про правило");
    expect(screen.getByText("Стоит ли умножить обе части на 4?")).toBeTruthy();
    expect(screen.getByText("Запрошена подсказка")).toBeTruthy();
    const dialogue = screen.getByLabelText("Диалог с тренажёром");
    const exchanges = within(dialogue).getAllByRole("listitem");
    expect(exchanges).toHaveLength(2);
    expect(exchanges[0].textContent).toContain("Стоит ли умножить обе части на 4?");
    expect(exchanges[0].textContent).toContain("Ответ про правило");
    expect(exchanges[1].textContent).toContain("Запрошена подсказка");
    expect(exchanges[1].textContent).toContain("Подсказка про шаг");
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
    expect(await screen.findByText("<script>alert(1)</script>")).toBeTruthy();
    expect(document.querySelector("script")).toBeNull();
  });

  it("reads after 409, shows the updated snapshot, and waits for deliberate retry", async () => {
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
    expect(screen.getByText(/Осталось сообщений: 39/)).toBeTruthy();
    expect(posts).toBe(1);
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "GET")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    await screen.findByText("Верно");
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
    expect(screen.queryByText(/Текущее уравнение:/)).toBeNull();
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
    expect(screen.getByText(/Осталось сообщений: 39/)).toBeTruthy();
    expect(posts).toBe(1);
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "GET")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Вторая подсказка");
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
    expect(screen.getByText(/Осталось сообщений: 39/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Подсказка" }).hasAttribute("disabled")).toBe(false);
  });

  it("shows the dedicated exhausted-message error without losing the accepted equation", async () => {
    let posted = 0;
    let finish: (value: Response) => void = () => {};
    const waiting = new Promise<Response>((resolve) => { finish = resolve; });
    mockFetch((url) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      posted += 1;
      return posted === 1
        ? response(200, { session: snapshot({ revision: 1, remaining_messages: 39, current_equation: "2x=12",
          last_feedback: { code: "accepted", message: "Верный шаг", degraded: false } }) })
        : waiting;
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: "2x=12" } });
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    await screen.findByText("Верный шаг");
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    expect(screen.getByRole("button", { name: "Подсказка" }).hasAttribute("disabled")).toBe(true);
    finish(response(429, { error: { code: "http_error", message: "Session message limit reached" } }));
    expect((await screen.findByRole("alert")).textContent).toContain("В этом упражнении закончились сообщения (40)");
    expect(screen.getByText("Текущее уравнение: 2x=12")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Подсказка" }).hasAttribute("disabled")).toBe(false);
  });

  it("shows the dedicated question-rate error without losing the accepted equation", async () => {
    let posted = 0;
    mockFetch((url) => {
      if (url === MATH_SESSIONS_PATH) return response(201, { session_token: TOKEN, session: snapshot() });
      posted += 1;
      return posted === 1
        ? response(200, { session: snapshot({ revision: 1, remaining_messages: 39, current_equation: "2x=12",
          last_feedback: { code: "accepted", message: "Верный шаг", degraded: false } }) })
        : response(429, { error: { code: "http_error", message: "Question rate limit reached" } });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: "2x=12" } });
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    await screen.findByText("Верный шаг");
    fireEvent.change(screen.getByLabelText("Свободный вопрос"), { target: { value: "Почему?" } });
    fireEvent.click(screen.getByRole("button", { name: "Задать вопрос" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Слишком много вопросов за минуту");
    expect(screen.getByText("Текущее уравнение: 2x=12")).toBeTruthy();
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
    expect(screen.queryByText(/Текущее уравнение:/)).toBeNull();
  });

  it("offers a next exercise from completion and clears the previous token and timeline", async () => {
    let creates = 0;
    const fetchMock = mockFetch((url, init) => {
      if (url === MATH_SESSIONS_PATH && init?.method === "POST") {
        creates += 1;
        if (creates === 1) return response(201, { session_token: TOKEN, session: snapshot() });
        return response(201, {
          session_token: "new-token",
          session: snapshot({
            id: "new-session-id", initial_equation: "3x = 9", current_equation: "3x = 9",
            revision: 0, remaining_messages: 40,
          }),
        });
      }
      return response(200, { session: snapshot({
        revision: 1, remaining_messages: 39, current_equation: "x=6", status: "solved",
        last_feedback: { code: "solved", message: "Решено", degraded: false },
      }) });
    });
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.change(screen.getByLabelText("Следующее равенство"), { target: { value: "x=6" } });
    fireEvent.click(screen.getByRole("button", { name: "Проверить шаг" }));
    await screen.findByText("Упражнение решено.");
    expect(screen.getByText("Решено")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Следующее упражнение" }));
    await screen.findByText("Текущее уравнение: 3x = 9");
    const createCalls = fetchMock.mock.calls.filter(([url, init]) => url === MATH_SESSIONS_PATH && init?.method === "POST");
    expect(createCalls).toHaveLength(2);
    expect(JSON.parse(String(createCalls[1]?.[1]?.body))).toEqual({ level: "standard" });
    expect(screen.queryByText("Упражнение решено.")).toBeNull();
    expect(screen.queryByRole("listitem")).toBeNull();
  });

  it("asks for accessible confirmation before discarding active work on restart", async () => {
    mockFetch((url) => url === MATH_SESSIONS_PATH
      ? response(201, { session_token: TOKEN, session: snapshot() })
      : response(200, { session: snapshot({ revision: 1, remaining_messages: 39,
        last_feedback: { code: "hint", message: "Начните с вычитания", degraded: false } }) }));
    render(<MathExercise onAccessChange={vi.fn()} />);
    await startExercise();
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Начните с вычитания");
    fireEvent.click(screen.getByRole("button", { name: "Начать заново" }));
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Остаться" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(screen.getByText("Текущее уравнение: 2x + 4 = 16")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Начать заново" }));
    fireEvent.click(screen.getByRole("button", { name: "Да, начать заново" }));
    expect(screen.getByRole("button", { name: "Начать упражнение" })).toBeTruthy();
    expect(screen.queryByText(/Текущее уравнение:/)).toBeNull();
    expect(screen.queryByText("Начните с вычитания")).toBeNull();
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
    expect(screen.queryByText(/Текущее уравнение:/)).toBeNull();
    expect(screen.queryByText("2x + 4 = 16")).toBeNull();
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
    expect(screen.queryByText(/Текущее уравнение:/)).toBeNull();
    view.unmount();
    expect(screen.queryByText(/2x \+ 4 = 16/)).toBeNull();
  });
});
