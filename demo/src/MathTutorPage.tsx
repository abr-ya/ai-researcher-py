import { useEffect, useState, type FormEvent } from "react";
import {
  FIXED_QUESTION,
  TECH_LABEL,
  tutorFixtures,
  type TutorFixtureId,
  type TutorUsage,
} from "./fixtures";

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
  const fixture = tutorFixtures[fixtureId];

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
            setSession(parsed);
            if (window.location.pathname.startsWith("/demo/login")) {
              window.history.replaceState({}, "", APP_PATH);
            }
            return;
          }
        }
        setSession({ kind: "signed-out" });
        goToLoginIfNeeded();
      } catch {
        if (!cancelled) {
          setSession({ kind: "signed-out" });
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
      setSession(parsed);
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
      setSession({ kind: "signed-out" });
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
          <section aria-label="Фиксированный вопрос смоука">
            <h2>Фиксированный вопрос</h2>
            <p>{FIXED_QUESTION}</p>
            <p>На этом этапе модель не вызывается, ответа модели нет.</p>
          </section>

          {import.meta.env.DEV && (
            <section aria-label="Предпросмотр состояний">
              <h2>Предпросмотр состояний (локальная разработка)</h2>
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
