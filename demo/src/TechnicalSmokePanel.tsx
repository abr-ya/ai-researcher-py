import { useEffect, useRef, useState } from "react";
import {
  FIXED_QUESTION,
  TECH_LABEL,
  tutorFixtures,
  type TutorFixtureId,
  type TutorUsage,
} from "./fixtures";
import type { AccessChange } from "./learnerTypes";
import {
  readModelHistory,
  runFixedModelQuestion,
  type ModelHistory,
  type ModelInteraction,
  type ModelUsage,
} from "./modelSmoke";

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

export function TechnicalSmokePanel({
  onAccessChange,
}: {
  onAccessChange: (access: AccessChange) => void;
}) {
  const [fixtureId, setFixtureId] = useState<TutorFixtureId>("idle");
  const [modelView, setModelView] = useState<ModelView>("loading");
  const [history, setHistory] = useState<ModelHistory | null>(null);
  const [action, setAction] = useState<ActionView>({ kind: "idle" });
  const mounted = useRef(true);
  const requestId = useRef(0);
  const posting = useRef(false);
  const fixture = tutorFixtures[fixtureId];

  async function refreshHistory() {
    const currentRequest = ++requestId.current;
    setModelView("loading");
    const result = await readModelHistory();
    if (!mounted.current || currentRequest !== requestId.current) return;
    if (result.kind === "signed-out") {
      onAccessChange({ kind: "signed-out" });
    } else if (result.kind === "suspended") {
      onAccessChange(result);
    } else if (result.kind === "ok") {
      setHistory(result.value);
      setModelView("ready");
    } else {
      setHistory(null);
      setModelView(result.kind === "disabled" ? "disabled" : "failure");
    }
  }

  useEffect(() => {
    mounted.current = true;
    void refreshHistory();
    return () => {
      mounted.current = false;
      requestId.current += 1;
    };
  }, []);

  async function handleModelRun() {
    if (modelView !== "ready" || posting.current) return;
    posting.current = true;
    setAction({ kind: "pending" });
    try {
      const result = await runFixedModelQuestion();
      if (!mounted.current) return;
      if (result.kind === "signed-out") {
        onAccessChange({ kind: "signed-out" });
      } else if (result.kind === "suspended") {
        onAccessChange(result);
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
        await refreshHistory();
      }
    } finally {
      posting.current = false;
    }
  }

  return (
    <section className="technical-panel" aria-label="Техническая проверка модели">
      <p className="technical-label">{TECH_LABEL}</p>
      <h2>Техническая проверка модели</h2>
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
            className="secondary-button"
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

      {import.meta.env.DEV && (
        <section className="fixture-panel" aria-label="Предпросмотр состояний">
          <h2>Предпросмотр состояний (локальная разработка)</h2>
          <p>Пример вопроса: {FIXED_QUESTION}</p>
          <div role="group" aria-label="Выбор фикстуры">
            {(Object.keys(tutorFixtures) as TutorFixtureId[]).map((id) => (
              <button
                key={id}
                type="button"
                className="secondary-button"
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
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => setFixtureId("idle")}
                >
                  Вернуться к начальному состоянию
                </button>
              </div>
            )}
          </div>
        </section>
      )}
    </section>
  );
}
