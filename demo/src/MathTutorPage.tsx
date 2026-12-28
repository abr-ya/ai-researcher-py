import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  FIXED_QUESTION,
  TECH_LABEL,
  tutorFixtures,
  type TutorFixtureId,
  type TutorUsage,
} from "./fixtures";

import {
  readModelHistory,
  runFixedModelQuestion,
  type ModelHistory,
  type ModelInteraction,
  type ModelUsage,
} from "./modelSmoke";
import { MathExercise } from "./MathExercise";

const SESSION_PATH = "/api/demo/v1/session";
const LOGIN_PATH = "/demo/login/";
const APP_PATH = "/demo/";
const SUSPENDED_NOTICE = "Demo access is suspended";
const EXPIRED_CREDENTIALS_MESSAGE = "Demo access period has expired";
const INVALID_LOGIN_MESSAGE = "Не удалось войти. Проверьте логин и секрет.";
const EXPIRED_LOGIN_MESSAGE =
  "Период демо-доступа истёк. Попросите оператора перевыпустить ключ.";
const SIGNOUT_FAILED_MESSAGE = "Не удалось выйти. Повторите попытку.";

type SessionState =
  | { kind: "checking" }
  | { kind: "signed-out" }
  | { kind: "active"; username: string }
  | { kind: "suspended"; username: string; notice: string };

const fixtureLabels: Record<TutorFixtureId, string> = {
  idle: "Начальное состояние",
  pending: "Ожидание ответа",
  "result-with-usage": "Результат с usage",
  "result-unknown-usage": "Результат без usage",
  failure: "Сбой",
};

function formatUsage(usage: TutorUsage): string {
  return `prompt ${usage.promptTokens} токенов, completion ${usage.completionTokens} токенов`;
}

function formatModelUsage(usage: ModelUsage): string {
  const input = usage.input_tokens === null ? "неизвестно" : String(usage.input_tokens);
  const output = usage.output_tokens === null ? "неизвестно" : String(usage.output_tokens);
  return "вход: " + input + ", выход: " + output + " токенов";
}

type ModelView = "loading" | "ready" | "disabled" | "failure";
type ActionView =
  | { kind: "idle" }
  | { kind: "pending" }
  | { kind: "result"; interaction: ModelInteraction }
  | { kind: "failure" };

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

async function extractErrorMessage(response: Response): Promise<string | null> {
  const body = await readJson(response);
  if (body && typeof body === "object") {
    const error = (body as Record<string, unknown>).error;
    if (error && typeof error === "object") {
      const message = (error as Record<string, unknown>).message;
      if (typeof message === "string" && message) {
        return message;
      }
    }
  }
  return null;
}

function loginFailureMessage(message: string | null): string {
  return message === EXPIRED_CREDENTIALS_MESSAGE
    ? EXPIRED_LOGIN_MESSAGE
    : INVALID_LOGIN_MESSAGE;
}

function parseSession(body: unknown): SessionState | null {
  if (!body || typeof body !== "object") {
    return null;
  }
  const record = body as Record<string, unknown>;
  if (typeof record.username !== "string" || !record.username) {
    return null;
  }
  if (record.status === "active") {
    return { kind: "active", username: record.username };
  }
  if (record.status === "suspended") {
    const notice =
      typeof record.notice === "string" && record.notice
        ? record.notice
        : SUSPENDED_NOTICE;
    return { kind: "suspended", username: record.username, notice };
  }
  return null;
}

function goToLoginIfNeeded() {
  if (window.location.pathname.startsWith("/demo/")) {
    window.history.replaceState({}, "", LOGIN_PATH);
  }
}

export function MathTutorPage() {
  const [fixtureId, setFixtureId] = useState<TutorFixtureId>("idle");
  const [session, setSession] = useState<SessionState>({ kind: "checking" });
  const [username, setUsername] = useState("");
  const [secret, setSecret] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [modelView, setModelView] = useState<ModelView>("loading");
  const [history, setHistory] = useState<ModelHistory | null>(null);
  const [action, setAction] = useState<ActionView>({ kind: "idle" });
  const sessionEpoch = useRef(0);
  const historyRequest = useRef(0);
  const posting = useRef(false);
  const fixture = tutorFixtures[fixtureId];

  function changeSession(next: SessionState) {
    sessionEpoch.current += 1;
    historyRequest.current += 1;
    setSession(next);
    setHistory(null);
    setAction({ kind: "idle" });
    setModelView("loading");
  }

  async function refreshHistory(epoch: number) {
    const requestId = ++historyRequest.current;
    setModelView("loading");
    const result = await readModelHistory();
    if (epoch !== sessionEpoch.current || requestId !== historyRequest.current) return;
    if (result.kind === "signed-out") {
      changeSession({ kind: "signed-out" });
      goToLoginIfNeeded();
    } else if (result.kind === "suspended") {
      changeSession(result);
    } else if (result.kind === "ok") {
      setHistory(result.value);
      setModelView("ready");
    } else {
      setHistory(null);
      setModelView(result.kind === "disabled" ? "disabled" : "failure");
    }
  }

  useEffect(() => {
    if (session.kind !== "active") return;
    void refreshHistory(sessionEpoch.current);
  }, [session.kind, session.kind === "active" ? session.username : ""]);

  async function handleModelRun() {
    if (session.kind !== "active" || modelView !== "ready" || posting.current) return;
    posting.current = true;
    const epoch = sessionEpoch.current;
    setAction({ kind: "pending" });
    try {
      const result = await runFixedModelQuestion();
      if (epoch !== sessionEpoch.current) return;
      if (result.kind === "signed-out") {
        changeSession({ kind: "signed-out" });
        goToLoginIfNeeded();
      } else if (result.kind === "suspended") {
        changeSession(result);
      } else if (result.kind === "disabled") {
        setAction({ kind: "failure" });
        setModelView("disabled");
        setHistory(null);
      } else {
        setAction(
          result.kind === "ok"
            ? { kind: "result", interaction: result.value }
            : { kind: "failure" },
        );
        await refreshHistory(epoch);
      }
    } finally {
      posting.current = false;
    }
  }

  useEffect(() => {
    let cancelled = false;

    async function restoreSession() {
      try {
        const response = await fetch(SESSION_PATH, {
          method: "GET",
          credentials: "same-origin",
        });
        if (cancelled) {
          return;
        }
        if (response.ok) {
          const parsed = parseSession(await readJson(response));
          if (cancelled) {
            return;
          }
          if (parsed) {
            changeSession(parsed);
            if (window.location.pathname.startsWith("/demo/login")) {
              window.history.replaceState({}, "", APP_PATH);
            }
            return;
          }
        }
        changeSession({ kind: "signed-out" });
        goToLoginIfNeeded();
      } catch {
        if (!cancelled) {
          changeSession({ kind: "signed-out" });
          goToLoginIfNeeded();
        }
      }
    }

    void restoreSession();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSignIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAuthError(null);
    setSubmitting(true);
    try {
      const response = await fetch(SESSION_PATH, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, secret }),
      });
      if (!response.ok) {
        setAuthError(loginFailureMessage(await extractErrorMessage(response)));
        return;
      }
      const parsed = parseSession(await readJson(response));
      if (!parsed) {
        setAuthError(INVALID_LOGIN_MESSAGE);
        return;
      }
      changeSession(parsed);
      setSecret("");
      if (window.location.pathname !== APP_PATH) {
        window.history.pushState({}, "", APP_PATH);
      }
    } catch {
      setAuthError(INVALID_LOGIN_MESSAGE);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSignOut() {
    setAuthError(null);
    try {
      const response = await fetch(SESSION_PATH, {
        method: "DELETE",
        credentials: "same-origin",
      });
      if (!response.ok && response.status !== 204) {
        setAuthError(SIGNOUT_FAILED_MESSAGE);
        return;
      }
      changeSession({ kind: "signed-out" });
      setUsername("");
      if (window.location.pathname !== LOGIN_PATH) {
        window.history.pushState({}, "", LOGIN_PATH);
      }
    } catch {
      setAuthError(SIGNOUT_FAILED_MESSAGE);
    }
  }

  return (
    <main>
      <h1>Math Tutor — техническая страница</h1>
      <p>{TECH_LABEL}</p>

      <section aria-label="Доступ к демо">
        <h2>Доступ к демо</h2>
        {session.kind === "checking" && <p role="status">Проверка сессии…</p>}
        {session.kind === "signed-out" && (
          <form
            onSubmit={(event) => {
              void handleSignIn(event);
            }}
          >
            <label htmlFor="tester-username">Логин</label>
            <input
              id="tester-username"
              name="username"
              autoComplete="username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
            <label htmlFor="tester-secret">Секрет</label>
            <input
              id="tester-secret"
              name="secret"
              type="password"
              autoComplete="current-password"
              value={secret}
              onChange={(event) => setSecret(event.target.value)}
            />
            <button type="submit" disabled={submitting}>
              {submitting ? "Вход…" : "Войти"}
            </button>
            {authError && <p role="alert">{authError}</p>}
          </form>
        )}
        {(session.kind === "active" || session.kind === "suspended") && (
          <div>
            <p>Вы вошли как {session.username}.</p>
            {session.kind === "suspended" && (
              <p role="status">{session.notice}</p>
            )}
            <button
              type="button"
              onClick={() => {
                void handleSignOut();
              }}
            >
              Выйти
            </button>
            {authError && <p role="alert">{authError}</p>}
          </div>
        )}
      </section>

      {session.kind === "active" && (
        <>
          <MathExercise onAccessChange={(access) => {
            changeSession(access);
            if (access.kind === "signed-out") goToLoginIfNeeded();
          }} />
          <section aria-label="Реальная проверка модели">
            <h2>Фиксированный вопрос модели</h2>
            {history && <p>{history.fixed_question.text}</p>}
            {modelView === "loading" && <p role="status">Загрузка вопроса и истории…</p>}
            {modelView === "disabled" && (
              <p role="status">Проверка модели сейчас недоступна.</p>
            )}
            {modelView === "failure" && (
              <p role="status">Не удалось загрузить историю. Повторите позже.</p>
            )}
            {modelView === "ready" && (
              <>
                <p>Один технический вызов модели. Это не учебная консультация.</p>
                <button
                  type="button"
                  disabled={action.kind === "pending"}
                  onClick={() => { void handleModelRun(); }}
                >
                  {action.kind === "pending" ? "Запрос выполняется…" : "Проверить модель"}
                </button>
              </>
            )}
            {action.kind === "pending" && <p role="status">Ожидание ответа модели…</p>}
            {action.kind === "result" && (
              <div aria-live="polite">
                <p>Реальный ответ технической проверки:</p>
                <p>{action.interaction.answer}</p>
                <p>Использование: {formatModelUsage(action.interaction.usage)}</p>
              </div>
            )}
            {action.kind === "failure" && (
              <p role="alert">Модель не ответила или лимит исчерпан. Данные не выдуманы.</p>
            )}
            {history && (
              <div aria-label="Моя история проверки">
                <h3>Моя история</h3>
                <p>
                  Попыток: {history.total}; входных токенов:{" "}
                  {history.usage_totals.input_tokens ?? "неизвестно"}; выходных токенов:{" "}
                  {history.usage_totals.output_tokens ?? "неизвестно"}; попыток с неизвестным
                  использованием: {history.usage_totals.unknown_usage}.
                </p>
                {history.items.length === 0 && <p>Записей пока нет.</p>}
                <ul>
                  {history.items.map((item) => (
                    <li key={item.id}>
                      <span>
                        {item.outcome === "reserved" ? "Выполняется" : item.outcome === "succeeded" ? "Успех" : "Сбой"}
                      </span>
                      {item.answer && <p>{item.answer}</p>}
                      <span>Использование: {formatModelUsage(item.usage)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          {import.meta.env.DEV && (
            <section aria-label="Предпросмотр состояний">
              <h2>Предпросмотр состояний (локальная разработка)</h2>
              <p>Пример вопроса: {FIXED_QUESTION}</p>
              <div role="group" aria-label="Выбор фикстуры">
                {(Object.keys(tutorFixtures) as TutorFixtureId[]).map((id) => (
                  <button
                    key={id}
                    type="button"
                    aria-pressed={fixtureId === id}
                    onClick={() => setFixtureId(id)}
                  >
                    {fixtureLabels[id]}
                  </button>
                ))}
              </div>

              <div aria-live="polite" data-testid="fixture-state">
                {fixture.kind === "idle" && (
                  <p>Выберите фикстуру, чтобы увидеть состояние страницы.</p>
                )}
                {fixture.kind === "pending" && <p>Ожидание ответа…</p>}
                {fixture.kind === "result" && (
                  <div>
                    <p>Ответ (примерные данные, не ответ модели):</p>
                    <p>{fixture.answer}</p>
                    <p>
                      Использование:{" "}
                      {fixture.usage
                        ? `${formatUsage(fixture.usage)} (пример)`
                        : "неизвестно"}
                    </p>
                  </div>
                )}
                {fixture.kind === "failure" && (
                  <div>
                    <p>Не удалось получить ответ. Повторите попытку позже.</p>
                    <button type="button" onClick={() => setFixtureId("idle")}>
                      Вернуться к начальному состоянию
                    </button>
                  </div>
                )}
              </div>
            </section>
          )}
        </>
      )}
    </main>
  );
}
