import type { FormEvent } from "react";

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  disabled: boolean;
  pending: boolean;
};

export function StepForm({
  value,
  onChange,
  onSubmit,
  disabled,
  pending,
}: Props) {
  return (
    <form className="step-form" onSubmit={onSubmit}>
      <label htmlFor="math-step" className="field-label">
        Следующее равенство
      </label>
      <div className="input-row">
        <input
          id="math-step"
          className="text-input"
          value={value}
          maxLength={256}
          disabled={disabled}
          autoComplete="off"
          spellCheck={false}
          placeholder="Например, 2x = 12"
          onChange={(event) => onChange(event.target.value)}
        />
        <button
          type="submit"
          className="primary-button"
          disabled={disabled || !value.trim()}
          aria-busy={pending}
        >
          Проверить шаг
        </button>
      </div>
      <p className="field-hint">
        Введите одно равенство с той же переменной. Проверка остаётся на сервере.
      </p>
    </form>
  );
}
