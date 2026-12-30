import { useEffect, useState, type FormEvent } from "react";
import { MathExercise } from "./MathExercise";
import { TechnicalSmokePanel } from "./TechnicalSmokePanel";
import type { AccessChange } from "./learnerTypes";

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
  const [session, setSession] = useState<SessionState>({ kind: "checking" });
  const [username, setUsername] = useState("");
  const [secret, setSecret] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [technicalOpen, setTechnicalOpen] = useState(false);

  function changeSession(next: SessionState) {
    setTechnicalOpen(false);
    setSession(next);
  }

  function handleAccessChange(access: AccessChange) {
    changeSession(access);
    if (access.kind === "signed-out") goToLoginIfNeeded();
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
    <main className="app-shell">
      <header className="app-header">
        <p className="eyebrow">AI Researcher · Demo</p>
        <h1>Math Tutor</h1>
        <p className="lead">
          Пошаговый тренажёр уравнений: проверяйте шаги, берите подсказки и
          задавайте вопросы о текущем ходе.
        </p>
      </header>

      <section className="session-card" aria-label="Доступ к демо">
        {session.kind === "checking" && <p role="status">Проверка сессии…</p>}
        {session.kind === "signed-out" && (
          <form
            className="auth-form"
            onSubmit={(event) => {
              void handleSignIn(event);
            }}
          >
            <h2>Вход для тестировщика</h2>
            <p className="field-hint">
              Используйте логин и секрет, которые выдал оператор. Доступ
              ограничен по времени.
            </p>
            <label htmlFor="tester-username" className="field-label">Логин</label>
            <input
              id="tester-username"
              className="text-input"
              name="username"
              autoComplete="username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
            <label htmlFor="tester-secret" className="field-label">Секрет</label>
            <input
              id="tester-secret"
              className="text-input"
              name="secret"
              type="password"
              autoComplete="current-password"
              value={secret}
              onChange={(event) => setSecret(event.target.value)}
            />
            <button type="submit" className="primary-button" disabled={submitting}>
              {submitting ? "Вход…" : "Войти"}
            </button>
            {authError && <p role="alert" className="error-text">{authError}</p>}
          </form>
        )}
        {(session.kind === "active" || session.kind === "suspended") && (
          <div className="user-bar">
            <p>Вы вошли как {session.username}.</p>
            {session.kind === "suspended" && (
              <p role="status" className="notice">{session.notice}</p>
            )}
            <button
              type="button"
              className="secondary-button"
              onClick={() => {
                void handleSignOut();
              }}
            >
              Выйти
            </button>
            {authError && <p role="alert" className="error-text">{authError}</p>}
          </div>
        )}
      </section>

      {session.kind === "active" && (
        <>
          <MathExercise onAccessChange={handleAccessChange} />
          <section className="technical-entry" aria-label="Технический раздел">
            <button
              type="button"
              className="text-button"
              aria-expanded={technicalOpen}
              aria-controls="technical-panel"
              onClick={() => setTechnicalOpen((open) => !open)}
            >
              {technicalOpen ? "Скрыть техническую проверку" : "Техническая проверка"}
            </button>
            {technicalOpen && (
              <div id="technical-panel">
                <TechnicalSmokePanel onAccessChange={handleAccessChange} />
              </div>
            )}
          </section>
        </>
      )}
    </main>
  );
}
