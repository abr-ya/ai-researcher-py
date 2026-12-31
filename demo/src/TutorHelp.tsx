import type { FormEvent } from "react";

type Props = {
  question: string;
  onQuestionChange: (value: string) => void;
  onAsk: (event: FormEvent<HTMLFormElement>) => void;
  onHint: () => void;
  disabled: boolean;
  pendingHint: boolean;
  pendingQuestion: boolean;
};

export function TutorHelp({
  question,
  onQuestionChange,
  onAsk,
  onHint,
  disabled,
  pendingHint,
  pendingQuestion,
}: Props) {
  return (
    <section className="help-panel" aria-label="Помощь">
      <h3>Нужна помощь?</h3>
      <p className="field-hint">
        Возьмите подсказку или задайте короткий вопрос о текущем шаге.
      </p>
      <div className="help-actions">
        <button
          type="button"
          className="secondary-button"
          disabled={disabled}
          aria-busy={pendingHint}
          onClick={onHint}
        >
          Подсказка
        </button>
        <form className="question-form" onSubmit={onAsk}>
          <label htmlFor="math-question" className="field-label">
            Свободный вопрос
          </label>
          <div className="input-row">
            <input
              id="math-question"
              className="text-input"
              value={question}
              maxLength={512}
              disabled={disabled}
              autoComplete="off"
              onChange={(event) => onQuestionChange(event.target.value)}
            />
            <button
              type="submit"
              className="secondary-button"
              disabled={disabled || !question.trim()}
              aria-busy={pendingQuestion}
            >
              Задать вопрос
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
