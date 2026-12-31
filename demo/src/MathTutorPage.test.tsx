import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MathTutorPage } from "./MathTutorPage";
import { MODEL_SMOKE_PATH } from "./modelSmoke";
import { MATH_SESSIONS_PATH } from "./mathTutorClient";
import {
  FIXED_QUESTION,
  TECH_LABEL,
  tutorFixtures,
} from "./fixtures";

const SESSION_PATH = "/api/demo/v1/session";

function jsonResponse(status: number, body?: unknown): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
  });
}

type FetchHandler = (url: string, init: RequestInit | undefined) => Response | Promise<Response>;

function mockFetch(handler: FetchHandler) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    return handler(url, init);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const FIXED_MODEL_QUESTION = "Что означает знак равенства в уравнении?";

function emptyHistory() {
  return {
    fixed_question: { id: "equality-v1", text: FIXED_MODEL_QUESTION },
    items: [],
    total: 0,
    usage_totals: {
      attempts: 0, input_tokens: null, output_tokens: null, unknown_usage: 0,
    },
  };
}

function interaction(answer: string | null, outcome: "succeeded" | "failed" = "succeeded") {
  return {
    id: "entry-1", question_id: "equality-v1", outcome, answer,
    usage: { input_tokens: 8, output_tokens: 5 },
    started_at: "2026-12-26T12:00:00Z",
    completed_at: "2026-12-26T12:00:01Z",
    duration_ms: 1000,
  };
}

function activeSession(url: string, init?: RequestInit) {
  if (url === SESSION_PATH && (init?.method ?? "GET") === "GET") {
    return jsonResponse(200, { username: "alice", status: "active" });
  }
  if (url === MODEL_SMOKE_PATH && (init?.method ?? "GET") === "GET") {
    return jsonResponse(200, emptyHistory());
  }
  return jsonResponse(500, {});
}

async function renderSignedIn() {
  const fetchMock = mockFetch(activeSession);
  render(<MathTutorPage />);
  await screen.findByText(/Вы вошли как alice/);
  return fetchMock;
}

async function openTechnical() {
  fireEvent.click(screen.getByRole("button", { name: "Техническая проверка" }));
  await screen.findByText(TECH_LABEL);
}

beforeEach(() => {
  window.history.replaceState({}, "", "/demo/");
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("MathTutorPage", () => {
  it("restores an active session on load without asking for credentials again", async () => {
    const fetchMock = await renderSignedIn();

    expect(screen.queryByLabelText("Логин")).toBeNull();
    expect(screen.queryByText(TECH_LABEL)).toBeNull();
    expect(screen.queryByText(/токенов/)).toBeNull();
    expect(screen.getByRole("heading", { name: "Начнём с уравнения" })).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(SESSION_PATH);
    expect(init?.method).toBe("GET");
    expect(init?.credentials).toBe("same-origin");

    await openTechnical();
    expect(screen.getByText("Пример вопроса: " + FIXED_QUESTION)).toBeTruthy();
    expect(await screen.findByText(FIXED_MODEL_QUESTION)).toBeTruthy();
    expect(screen.getByText(/не продуктовый тьютор/i)).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("starts in the idle state and previews the pending state", async () => {
    await renderSignedIn();
    await openTechnical();

    expect(screen.getByTestId("fixture-state").textContent).toContain(
      "Выберите фикстуру",
    );

    fireEvent.click(screen.getByRole("button", { name: "Ожидание ответа" }));
    expect(screen.getByTestId("fixture-state").textContent).toContain(
      "Ожидание ответа…",
    );
  });

  it("previews the sample result with fixture usage", async () => {
    await renderSignedIn();
    await openTechnical();

    fireEvent.click(
      screen.getByRole("button", { name: "Результат с usage" }),
    );

    const state = screen.getByTestId("fixture-state");
    const result = tutorFixtures["result-with-usage"];
    if (result.kind !== "result") {
      throw new Error("fixture must be a result");
    }
    expect(state.textContent).toContain(result.answer);
    expect(state.textContent).toContain("prompt 214");
    expect(state.textContent).toContain("completion 96");
    expect(state.textContent).toContain("примерные данные");
  });

  it("shows unknown usage as unknown", async () => {
    await renderSignedIn();
    await openTechnical();

    fireEvent.click(
      screen.getByRole("button", { name: "Результат без usage" }),
    );

    const state = screen.getByTestId("fixture-state");
    expect(state.textContent).toContain("неизвестно");
    expect(state.textContent).not.toContain("prompt");
  });

  it("previews the failure state and recovers to idle", async () => {
    await renderSignedIn();
    await openTechnical();

    fireEvent.click(screen.getByRole("button", { name: "Сбой" }));
    expect(screen.getByTestId("fixture-state").textContent).toContain(
      "Не удалось получить ответ",
    );

    fireEvent.click(
      screen.getByRole("button", { name: "Вернуться к начальному состоянию" }),
    );
    expect(screen.getByTestId("fixture-state").textContent).toContain(
      "Выберите фикстуру",
    );
  });

  it("shows the sign-in form on the login route and posts only username and secret", async () => {
    window.history.replaceState({}, "", "/demo/login/");
    const fetchMock = mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") {
        return jsonResponse(401, {
          error: { code: "unauthorized", message: "Invalid or missing demo session" },
        });
      }
      if (url === SESSION_PATH && method === "POST") {
        return jsonResponse(200, { username: "alice", status: "active" });
      }
      return jsonResponse(500, {});
    });

    render(<MathTutorPage />);
    const username = await screen.findByLabelText("Логин");
    expect(screen.queryByText("Пример вопроса: " + FIXED_QUESTION)).toBeNull();

    fireEvent.change(username, { target: { value: "alice" } });
    fireEvent.change(screen.getByLabelText("Секрет"), {
      target: { value: "tester-secret" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Войти" }));

    await screen.findByText(/Вы вошли как alice/);
    expect(screen.getByRole("button", { name: "Начать упражнение" })).toBeTruthy();
    expect(screen.queryByText(TECH_LABEL)).toBeNull();
    expect(window.location.pathname).toBe("/demo/");

    const postCall = fetchMock.mock.calls.find(
      ([url, init]) => url === SESSION_PATH && init?.method === "POST",
    );
    expect(postCall).toBeDefined();
    const [, init] = postCall!;
    expect(init?.credentials).toBe("same-origin");
    expect(JSON.parse(String(init?.body))).toEqual({
      username: "alice",
      secret: "tester-secret",
    });
    const headers = new Headers(init?.headers);
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(headers.has("X-API-Key")).toBe(false);
    expect(headers.has("Cookie")).toBe(false);
  });

  it("shows a safe failure message and stays signed out when sign-in is refused", async () => {
    window.history.replaceState({}, "", "/demo/login/");
    mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") {
        return jsonResponse(401, {
          error: { code: "unauthorized", message: "Invalid or missing demo session" },
        });
      }
      if (url === SESSION_PATH && method === "POST") {
        return jsonResponse(401, {
          error: { code: "unauthorized", message: "Invalid demo credentials" },
        });
      }
      return jsonResponse(500, {});
    });

    render(<MathTutorPage />);
    fireEvent.change(await screen.findByLabelText("Логин"), {
      target: { value: "alice" },
    });
    fireEvent.change(screen.getByLabelText("Секрет"), {
      target: { value: "wrong-secret" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Войти" }));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Не удалось войти");
    expect(screen.queryByText(/Вы вошли как/)).toBeNull();
    expect(screen.queryByText("Пример вопроса: " + FIXED_QUESTION)).toBeNull();
    expect(window.location.pathname).toBe("/demo/login/");
  });

  it("shows the expired-access notice when the access period has passed", async () => {
    window.history.replaceState({}, "", "/demo/login/");
    mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") {
        return jsonResponse(401, {
          error: { code: "unauthorized", message: "Invalid or missing demo session" },
        });
      }
      if (url === SESSION_PATH && method === "POST") {
        return jsonResponse(401, {
          error: {
            code: "unauthorized",
            message: "Demo access period has expired",
          },
        });
      }
      return jsonResponse(500, {});
    });

    render(<MathTutorPage />);
    fireEvent.change(await screen.findByLabelText("Логин"), {
      target: { value: "alice" },
    });
    fireEvent.change(screen.getByLabelText("Секрет"), {
      target: { value: "tester-secret" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Войти" }));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Период демо-доступа истёк");
    expect(alert.textContent).toContain("перевыпустить ключ");
    expect(alert.textContent).not.toContain("Не удалось войти");
    expect(screen.queryByText(/Вы вошли как/)).toBeNull();
    expect(window.location.pathname).toBe("/demo/login/");
  });

  it("redirects to the login route when the protected page has no session", async () => {
    mockFetch((url) => {
      if (url === SESSION_PATH) {
        return jsonResponse(401, {
          error: { code: "unauthorized", message: "Invalid or missing demo session" },
        });
      }
      return jsonResponse(500, {});
    });

    render(<MathTutorPage />);

    await screen.findByLabelText("Логин");
    expect(window.location.pathname).toBe("/demo/login/");
  });

  it("treats a network failure during restore as signed out", async () => {
    mockFetch(() => {
      throw new TypeError("network unavailable");
    });

    render(<MathTutorPage />);

    await screen.findByLabelText("Логин");
    expect(screen.queryByText(/Вы вошли как/)).toBeNull();
    expect(window.location.pathname).toBe("/demo/login/");
  });

  it("shows the fixed suspended notice without protected actions", async () => {
    mockFetch((url) => {
      if (url === SESSION_PATH) {
        return jsonResponse(200, {
          username: "alice",
          status: "suspended",
          notice: "Demo access is suspended",
        });
      }
      return jsonResponse(500, {});
    });

    render(<MathTutorPage />);

    expect(await screen.findByText("Demo access is suspended")).toBeTruthy();
    expect(screen.getByText(/Вы вошли как alice/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Выйти" })).toBeTruthy();
    expect(screen.queryByText("Пример вопроса: " + FIXED_QUESTION)).toBeNull();
    expect(screen.queryByTestId("fixture-state")).toBeNull();
    expect(screen.queryByRole("button", { name: "Войти" })).toBeNull();
  });

  it("signs out through the relative session route and returns to the login page", async () => {
    window.history.replaceState({}, "", "/demo/");
    const fetchMock = mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") {
        return jsonResponse(200, { username: "alice", status: "active" });
      }
      if (url === SESSION_PATH && method === "DELETE") {
        return jsonResponse(204);
      }
      return jsonResponse(500, {});
    });

    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    fireEvent.click(screen.getByRole("button", { name: "Выйти" }));

    await screen.findByLabelText("Логин");
    expect(window.location.pathname).toBe("/demo/login/");
    expect(screen.queryByText(/Вы вошли как/)).toBeNull();
    expect(screen.queryByText("Пример вопроса: " + FIXED_QUESTION)).toBeNull();

    const deleteCall = fetchMock.mock.calls.find(
      ([url, init]) => url === SESSION_PATH && init?.method === "DELETE",
    );
    expect(deleteCall).toBeDefined();
    expect(deleteCall![1]?.credentials).toBe("same-origin");
    expect(deleteCall![1]?.headers).toBeUndefined();
  });

  it("runs one fixed real action, blocks duplicate submits and refreshes own history", async () => {
    let finishPost: (response: Response) => void = () => {};
    const pendingPost = new Promise<Response>((resolve) => { finishPost = resolve; });
    let historyReads = 0;
    const fetchMock = mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") return activeSession(url, init);
      if (url === MODEL_SMOKE_PATH && method === "GET") {
        historyReads += 1;
        return jsonResponse(200, historyReads === 1 ? emptyHistory() : {
          ...emptyHistory(),
          items: [interaction("<script>alert(1)</script>")],
          total: 1,
          usage_totals: {
            attempts: 1, input_tokens: 8, output_tokens: 5, unknown_usage: 0,
          },
        });
      }
      if (url === MODEL_SMOKE_PATH && method === "POST") return pendingPost;
      return jsonResponse(500, {});
    });
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    await openTechnical();
    expect(await screen.findByText(FIXED_MODEL_QUESTION)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Проверить модель" }));
    expect(screen.getByRole("button", { name: "Запрос выполняется…" }).hasAttribute("disabled")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Запрос выполняется…" }));
    expect(fetchMock.mock.calls.filter(([url, init]) => url === MODEL_SMOKE_PATH && init?.method === "POST")).toHaveLength(1);
    finishPost(jsonResponse(200, { interaction: interaction("<script>alert(1)</script>") }));
    expect(await screen.findByText("Реальный ответ технической проверки:")).toBeTruthy();
    await waitFor(() => { expect(historyReads).toBe(2); });
    expect(screen.getByText(/Попыток: 1/)).toBeTruthy();
    expect(screen.getAllByText("<script>alert(1)</script>")).toHaveLength(2);
    expect(document.querySelector("script")).toBeNull();
    const post = fetchMock.mock.calls.find(([url, init]) => url === MODEL_SMOKE_PATH && init?.method === "POST");
    expect(post).toBeDefined();
    expect(post![1]?.credentials).toBe("same-origin");
    expect(post![1]?.body).toBe("{}");
    expect(new Headers(post![1]?.headers).has("X-API-Key")).toBe(false);
  });

  it("shows a safe failure and refreshes failed attempt history", async () => {
    let reads = 0;
    mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") return activeSession(url, init);
      if (url === MODEL_SMOKE_PATH && method === "GET") {
        reads += 1;
        const failed = { ...interaction(null, "failed"), usage: { input_tokens: null, output_tokens: null } };
        return jsonResponse(200, reads === 1 ? emptyHistory() : {
          ...emptyHistory(), items: [failed], total: 1,
          usage_totals: {
            attempts: 1, input_tokens: null, output_tokens: null, unknown_usage: 1,
          },
        });
      }
      if (url === MODEL_SMOKE_PATH && method === "POST") {
        return jsonResponse(503, { error: { code: "service_unavailable", message: "Unavailable" } });
      }
      return jsonResponse(500, {});
    });
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    await openTechnical();
    await screen.findByText(FIXED_MODEL_QUESTION);
    fireEvent.click(screen.getByRole("button", { name: "Проверить модель" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    await waitFor(() => { expect(reads).toBe(2); });
    expect(screen.getByText(/Попыток: 1/)).toBeTruthy();
    expect(screen.queryByText("Реальный ответ технической проверки:")).toBeNull();
    expect(screen.getByText(/попыток с неизвестным/)).toBeTruthy();
  });

  it("does not label a malformed successful HTTP response as a real answer", async () => {
    mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") return activeSession(url, init);
      if (url === MODEL_SMOKE_PATH && method === "GET") return jsonResponse(200, emptyHistory());
      if (url === MODEL_SMOKE_PATH && method === "POST") {
        return jsonResponse(200, { interaction: interaction(null, "failed") });
      }
      return jsonResponse(500, {});
    });
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    await openTechnical();
    await screen.findByText(FIXED_MODEL_QUESTION);
    fireEvent.click(screen.getByRole("button", { name: "Проверить модель" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByText("Реальный ответ технической проверки:")).toBeNull();
  });

  it("shows the unavailable state when the feature is disabled", async () => {
    mockFetch((url, init) => {
      if (url === SESSION_PATH) return activeSession(url, init);
      if (url === MODEL_SMOKE_PATH) return jsonResponse(404, {});
      return jsonResponse(500, {});
    });
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    await openTechnical();
    expect(await screen.findByText("Проверка модели сейчас недоступна.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Проверить модель" })).toBeNull();
    expect(screen.queryByText("Реальный ответ технической проверки:")).toBeNull();
  });

  it("clears private history when access is revoked during an action", async () => {
    mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") return activeSession(url, init);
      if (url === MODEL_SMOKE_PATH && method === "GET") {
        return jsonResponse(200, {
          ...emptyHistory(), items: [interaction("private old answer")], total: 1,
          usage_totals: {
            attempts: 1, input_tokens: 8, output_tokens: 5, unknown_usage: 0,
          },
        });
      }
      if (url === MODEL_SMOKE_PATH && method === "POST") return jsonResponse(401, {});
      return jsonResponse(500, {});
    });
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    await openTechnical();
    await screen.findByText("private old answer");
    fireEvent.click(screen.getByRole("button", { name: "Проверить модель" }));
    await screen.findByLabelText("Логин");
    expect(screen.queryByText("private old answer")).toBeNull();
    expect(window.location.pathname).toBe("/demo/login/");
  });

  it("switches to suspended without exposing stored records", async () => {
    mockFetch((url, init) => {
      if (url === SESSION_PATH) return activeSession(url, init);
      if (url === MODEL_SMOKE_PATH) {
        return jsonResponse(200, {
          username: "alice", status: "suspended", notice: "Demo access is suspended",
        });
      }
      return jsonResponse(500, {});
    });
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    fireEvent.click(screen.getByRole("button", { name: "Техническая проверка" }));
    expect(await screen.findByText("Demo access is suspended")).toBeTruthy();
    expect(screen.queryByLabelText("Моя история проверки")).toBeNull();
    expect(screen.queryByRole("button", { name: "Проверить модель" })).toBeNull();
  });

  it("ignores an old history response after sign-out", async () => {
    let finishHistory: (response: Response) => void = () => {};
    const pendingHistory = new Promise<Response>((resolve) => { finishHistory = resolve; });
    mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") return activeSession(url, init);
      if (url === SESSION_PATH && method === "DELETE") return jsonResponse(204);
      if (url === MODEL_SMOKE_PATH && method === "GET") return pendingHistory;
      return jsonResponse(500, {});
    });
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    fireEvent.click(screen.getByRole("button", { name: "Техническая проверка" }));
    await screen.findByText("Загрузка вопроса и истории…");
    fireEvent.click(screen.getByRole("button", { name: "Выйти" }));
    await screen.findByLabelText("Логин");
    finishHistory(jsonResponse(200, {
      ...emptyHistory(), items: [interaction("old account answer")], total: 1,
      usage_totals: {
        attempts: 1, input_tokens: 8, output_tokens: 5, unknown_usage: 0,
      },
    }));
    await waitFor(() => {
      expect(screen.queryByText("old account answer")).toBeNull();
    });
  });

  it("keeps the signed-in state when sign-out fails", async () => {
    const fetchMock = mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") {
        return jsonResponse(200, { username: "alice", status: "active" });
      }
      return jsonResponse(500, {});
    });

    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    fireEvent.click(screen.getByRole("button", { name: "Выйти" }));

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Не удалось выйти");
    expect(screen.getByText(/Вы вошли как alice/)).toBeTruthy();
    expect(window.location.pathname).toBe("/demo/");
    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([, init]) => init?.method === "DELETE"),
      ).toBe(true);
    });
  });

  it("clears the Math exercise on sign-out and ignores its late response", async () => {
    let finishMath: (response: Response) => void = () => {};
    const pendingMath = new Promise<Response>((resolve) => { finishMath = resolve; });
    const mathSession = {
      id: "a4190bdb-7de8-45e9-9880-300b8b2df930",
      capability: "math-tutor", capability_version: "0.1", level: "standard",
      initial_equation: "private equation", current_equation: "private equation",
      status: "active", revision: 0, hint_level: 0, remaining_messages: 40,
      expires_at: "2026-12-28T14:00:00Z", last_feedback: null,
    };
    mockFetch((url, init) => {
      const method = init?.method ?? "GET";
      if (url === SESSION_PATH && method === "GET") return activeSession(url, init);
      if (url === SESSION_PATH && method === "DELETE") return jsonResponse(204);
      if (url === SESSION_PATH && method === "POST") return jsonResponse(200, { username: "bob", status: "active" });
      if (url === MODEL_SMOKE_PATH) return jsonResponse(200, emptyHistory());
      if (url === MATH_SESSIONS_PATH && method === "POST") return pendingMath;
      return jsonResponse(500, {});
    });
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    fireEvent.click(screen.getByRole("button", { name: "Выйти" }));
    await screen.findByLabelText("Логин");
    finishMath(jsonResponse(201, { session_token: "private-token", session: mathSession }));
    await waitFor(() => expect(screen.queryByText("private equation")).toBeNull());
    expect(screen.queryByLabelText("Упражнение Math Tutor")).toBeNull();
    fireEvent.change(screen.getByLabelText("Логин"), { target: { value: "bob" } });
    fireEvent.change(screen.getByLabelText("Секрет"), { target: { value: "bob-key" } });
    fireEvent.click(screen.getByRole("button", { name: "Войти" }));
    await screen.findByText(/Вы вошли как bob/);
    expect(screen.queryByText("private equation")).toBeNull();
    expect(screen.getByRole("button", { name: "Начать упражнение" })).toBeTruthy();
  });

  it("drops the Math view when the gateway suspends or revokes the tester", async () => {
    let mathCalls = 0;
    const mathSession = {
      id: "a4190bdb-7de8-45e9-9880-300b8b2df930",
      capability: "math-tutor", capability_version: "0.1", level: "standard",
      initial_equation: "private equation", current_equation: "private equation",
      status: "active", revision: 0, hint_level: 0, remaining_messages: 40,
      expires_at: "2026-12-28T14:00:00Z", last_feedback: null,
    };
    mockFetch((url, init) => {
      if (url === SESSION_PATH) return activeSession(url, init);
      if (url === MODEL_SMOKE_PATH) return jsonResponse(200, emptyHistory());
      if (url === MATH_SESSIONS_PATH) return jsonResponse(201, {
        session_token: "private-token", session: mathSession,
      });
      if (url.endsWith("/messages")) {
        mathCalls += 1;
        return mathCalls === 1
          ? jsonResponse(200, { username: "alice", status: "suspended", notice: "Demo access is suspended" })
          : jsonResponse(401, {});
      }
      return jsonResponse(500, {});
    });
    const view = render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    await screen.findByText("Текущее уравнение: private equation");
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByText("Demo access is suspended");
    expect(screen.queryByText("private equation")).toBeNull();
    view.unmount();

    // A new page instance restores access; a revoked Math request then signs it out.
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    await screen.findByText("Текущее уравнение: private equation");
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    await screen.findByLabelText("Логин");
    expect(screen.queryByText("private equation")).toBeNull();
  });

  it("does not restore a Math token or exercise after a page reload", async () => {
    const fetchMock = mockFetch((url, init) => {
      if (url === SESSION_PATH) return activeSession(url, init);
      if (url === MODEL_SMOKE_PATH) return jsonResponse(200, emptyHistory());
      if (url === MATH_SESSIONS_PATH) return jsonResponse(201, { session_token: "private-token", session: {
        id: "a4190bdb-7de8-45e9-9880-300b8b2df930",
        capability: "math-tutor", capability_version: "0.1", level: "standard",
        initial_equation: "private equation", current_equation: "private equation",
        status: "active", revision: 0, hint_level: 0, remaining_messages: 40,
        expires_at: "2026-12-28T14:00:00Z", last_feedback: null,
      } });
      return jsonResponse(500, {});
    });
    const first = render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    fireEvent.click(screen.getByRole("button", { name: "Начать упражнение" }));
    await screen.findByText("Текущее уравнение: private equation");
    first.unmount();
    render(<MathTutorPage />);
    await screen.findByText(/Вы вошли как alice/);
    expect(screen.queryByText("private equation")).toBeNull();
    expect(screen.getByRole("button", { name: "Начать упражнение" })).toBeTruthy();
    expect(fetchMock.mock.calls.filter(([url]) => String(url).startsWith(MATH_SESSIONS_PATH))).toHaveLength(1);
  });
});
