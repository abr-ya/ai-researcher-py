import type { MathLevel } from "./mathTutorClient";
import {
  LEVEL_DESCRIPTIONS,
  LEVEL_LABELS,
} from "./learnerTypes";
import { RecoveryState } from "./RecoveryState";

type Props = {
  level: MathLevel;
  onLevelChange: (level: MathLevel) => void;
  onStart: () => void;
  pending: boolean;
  notice?: string | null;
  error?: string | null;
};

export function LearnerHome({
  level,
  onLevelChange,
  onStart,
  pending,
  notice,
  error,
}: Props) {
  return (
    <section className="learner-card learner-home" aria-label="Начало упражнения">
      <p className="eyebrow">Линейные уравнения</p>
      <h2>Начнём с уравнения</h2>
      <p className="lead">
        Выберите уровень сложности. Сервер выдаст уравнение, проверит каждый шаг и
        поможет подсказками, если вы застряли.
      </p>

      <fieldset className="level-fieldset" disabled={pending}>
        <legend>Уровень сложности</legend>
        <div className="level-options">
          {(Object.keys(LEVEL_LABELS) as MathLevel[]).map((value) => (
            <label
              key={value}
              className={`level-option${level === value ? " is-selected" : ""}`}
            >
              <input
                type="radio"
                name="math-level"
                value={value}
                checked={level === value}
                onChange={() => onLevelChange(value)}
              />
              <span className="level-name">{LEVEL_LABELS[value]}</span>
              <span className="level-description">{LEVEL_DESCRIPTIONS[value]}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <button
        type="button"
        className="primary-button"
        disabled={pending}
        aria-busy={pending}
        onClick={onStart}
      >
        Начать упражнение
      </button>

      {pending && <p role="status" className="muted">Создаём упражнение…</p>}
      {notice && <RecoveryState message={notice} />}
      {error && <RecoveryState tone="error" message={error} />}
    </section>
  );
}
