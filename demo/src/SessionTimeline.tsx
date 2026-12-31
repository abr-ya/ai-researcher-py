import type { TimelineEntry } from "./learnerTypes";

const CODE_LABELS: Record<string, string> = {
  accepted: "Шаг принят",
  solved: "Упражнение решено",
  incorrect: "Шаг не подошёл",
  unsupported: "Шаг не распознан",
  no_progress: "Без изменений",
  hint: "Подсказка",
  explanation: "Ответ на вопрос",
  refuse_answer: "Вопрос вне правил",
  off_topic: "Вопрос вне темы",
  fallback: "Временный ответ",
};

function entryLabel(entry: TimelineEntry): string {
  return CODE_LABELS[entry.code] ?? (entry.kind === "step" ? "Шаг" : "Сообщение");
}

function requestText(entry: TimelineEntry): string {
  if (entry.kind === "hint") return "Запрошена подсказка";
  if (entry.kind === "question") return entry.text ?? "Вопрос";
  return entry.text ?? "Шаг";
}

export function SessionTimeline({ entries }: { entries: TimelineEntry[] }) {
  const newestFirst = [...entries].reverse();
  return (
    <section className="dialogue-panel" aria-label="Диалог с тренажёром">
      <h3>Диалог</h3>
      {entries.length === 0 ? (
        <p className="muted">
          Здесь появятся ваши шаги, вопросы и ответы тренажёра. История
          хранится только на этой странице.
        </p>
      ) : (
        <ol className="dialogue-list">
          {newestFirst.map((entry) => (
            <li key={entry.id} className="dialogue-exchange">
              <div className="chat-bubble chat-user">
                <span className="chat-speaker">Вы</span>
                <p className="chat-text">{requestText(entry)}</p>
              </div>
              <div className="chat-bubble chat-tutor">
                <div className="chat-meta">
                  <span className="chat-speaker">Тренажёр</span>
                  <span className="chat-kind">{entryLabel(entry)}</span>
                </div>
                <p className="chat-text">{entry.message}</p>
                {entry.degraded && (
                  <span className="chat-note">Ограниченный ответ</span>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
