type Props = {
  currentEquation: string;
  levelLabel: string;
  pending: boolean;
  onNext: () => void;
  onHome: () => void;
};

export function CompletionPanel({
  currentEquation,
  levelLabel,
  pending,
  onNext,
  onHome,
}: Props) {
  return (
    <section className="completion-panel" aria-label="Упражнение завершено">
      <p className="eyebrow">Готово</p>
      <h2>Упражнение решено!</h2>
      <p role="status">Упражнение решено.</p>
      <p className="lead">
        Вы пришли к равенству {currentEquation}. Можно продолжить на уровне
        «{levelLabel}» или выбрать другой уровень.
      </p>
      <div className="action-row">
        <button
          type="button"
          className="primary-button"
          disabled={pending}
          onClick={onNext}
        >
          Следующее упражнение
        </button>
        <button
          type="button"
          className="secondary-button"
          disabled={pending}
          onClick={onHome}
        >
          К выбору уровня
        </button>
      </div>
    </section>
  );
}
