import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MathTutorPage } from "./MathTutorPage";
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

function activeSession(url: string, init?: RequestInit) {
  if (url === SESSION_PATH && (init?.method ?? "GET") === "GET") {
    return jsonResponse(200, { username: "alice", status: "active" });
  }
  return jsonResponse(500, {});
}

async function renderSignedIn() {
  const fetchMock = mockFetch(activeSession);
  render(<MathTutorPage />);
  await screen.findByText(/Вы вошли как alice/);
  return fetchMock;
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
    expect(screen.getByText(TECH_LABEL)).toBeTruthy();
    expect(screen.getByText(FIXED_QUESTION)).toBeTruthy();
    expect(screen.getByText(/не ответ модели/i)).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(SESSION_PATH);
    expect(init?.method).toBe("GET");
    expect(init?.credentials).toBe("same-origin");
  });

  it("starts in the idle state and previews the pending state", async () => {
    await renderSignedIn();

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

    fireEvent.click(
      screen.getByRole("button", { name: "Результат без usage" }),
    );

    const state = screen.getByTestId("fixture-state");
    expect(state.textContent).toContain("неизвестно");
    expect(state.textContent).not.toContain("prompt");
  });

  it("previews the failure state and recovers to idle", async () => {
    await renderSignedIn();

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
    expect(screen.queryByText(FIXED_QUESTION)).toBeNull();

    fireEvent.change(username, { target: { value: "alice" } });
    fireEvent.change(screen.getByLabelText("Секрет"), {
      target: { value: "tester-secret" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Войти" }));

    await screen.findByText(/Вы вошли как alice/);
    expect(screen.getByText(FIXED_QUESTION)).toBeTruthy();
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
    expect(screen.queryByText(FIXED_QUESTION)).toBeNull();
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
    expect(screen.queryByText(FIXED_QUESTION)).toBeNull();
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
    expect(screen.queryByText(FIXED_QUESTION)).toBeNull();

    const deleteCall = fetchMock.mock.calls.find(
      ([url, init]) => url === SESSION_PATH && init?.method === "DELETE",
    );
    expect(deleteCall).toBeDefined();
    expect(deleteCall![1]?.credentials).toBe("same-origin");
    expect(deleteCall![1]?.headers).toBeUndefined();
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
});
