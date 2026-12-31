type Props = {
  levelLabel: string;
  initialEquation: string;
  currentEquation: string;
};

export function EquationDisplay({
  levelLabel,
  initialEquation,
  currentEquation,
}: Props) {
  return (
    <section className="equation-card" aria-label="Уравнение упражнения">
      <p className="level-badge">Уровень: {levelLabel}</p>
      <p className="equation-line equation-initial">
        Исходное уравнение: {initialEquation}
      </p>
      <p className="equation-line equation-current">
        Текущее уравнение: {currentEquation}
      </p>
    </section>
  );
}
