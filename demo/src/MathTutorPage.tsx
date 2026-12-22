import { useState } from "react";
import {
  FIXED_QUESTION,
  TECH_LABEL,
  tutorFixtures,
  type TutorFixtureId,
  type TutorUsage,
} from "./fixtures";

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

export function MathTutorPage() {
  const [fixtureId, setFixtureId] = useState<TutorFixtureId>("idle");
  const fixture = tutorFixtures[fixtureId];

  return (
    <main>
      <h1>Math Tutor — техническая страница</h1>
      <p>{TECH_LABEL}</p>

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
    </main>
  );
}
