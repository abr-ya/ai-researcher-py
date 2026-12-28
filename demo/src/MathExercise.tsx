import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  createMathSession, readMathSession, sendMathMessage,
  type MathCreation, type MathLevel, type MathMessage, type MathResult,
  type MathSnapshot,
} from "./mathTutorClient";

type AccessChange = { kind: "signed-out" } | { kind: "suspended"; username: string; notice: string };
type Props = { onAccessChange: (access: AccessChange) => void };
type Exercise = MathCreation;

const LEVEL_LABELS: Record<MathLevel, string> = {
  basic: "Базовый", standard: "Стандартный", challenge: "Сложный",
};

function failureMessage(kind: MathResult<unknown>["kind"]): string {
  switch (kind) {
    case "disabled": return "Математический тренажёр сейчас выключен.";
    case "limit": return "Лимит упражнений или сообщений исчерпан. Повторите позже.";
    case "unavailable": return "Тренажёр временно недоступен. Повторите позже.";
    default: return "Не удалось получить ответ тренажёра. Попробуйте ещё раз.";
  }
}

export function MathExercise({ onAccessChange }: Props) {
  const [level, setLevel] = useState<MathLevel>("standard");
  const [exercise, setExercise] = useState<Exercise | null>(null);
  const [step, setStep] = useState("");
  const [question, setQuestion] = useState("");
  const [feedback, setFeedback] = useState<string[]>([]);
  const [pending, setPending] = useState(false);
  const [needsSync, setNeedsSync] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const mounted = useRef(true);
  const busy = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  function accessChanged<T>(result: MathResult<T>): boolean {
    if (result.kind === "signed-out") {
      onAccessChange({ kind: "signed-out" });
      return true;
    }
    if (result.kind === "suspended") {
      onAccessChange(result);
      return true;
    }
    return false;
  }

  async function run(action: () => Promise<void>) {
    if (busy.current) return;
    busy.current = true;
    setPending(true);
    setError(null);
    setMessage(null);
    try {
      await action();
    } finally {
      busy.current = false;
      if (mounted.current) setPending(false);
    }
  }

  async function create() {
    await run(async () => {
      const result = await createMathSession(level);
      if (!mounted.current || accessChanged(result)) return;
      if (result.kind === "ok") {
        setExercise(result.value);
        setFeedback([]);
        setStep("");
        setQuestion("");
        setNeedsSync(false);
        setMessage("Упражнение началось. Сессия живёт только на этой странице.");
      } else {
        setError(failureMessage(result.kind));
      }
    });
  }

  async function reconcile(current: Exercise, reason: "conflict" | "uncertain" | "manual") {
    const result = await readMathSession(current.session.id, current.token);
    if (!mounted.current || accessChanged(result)) return;
    if (result.kind === "ok") {
      setExercise({ ...current, session: result.value });
      setNeedsSync(false);
      setMessage(reason === "conflict"
        ? "Ревизия изменилась. Состояние обновлено; проверьте шаг перед повторной отправкой."
        : reason === "uncertain"
          ? "Состояние проверено после сбоя. Решите, нужно ли отправить сообщение снова."
          : "Состояние упражнения обновлено.");
    } else if (result.kind === "missing" || result.kind === "disabled") {
      setExercise(null);
      setFeedback([]);
      setNeedsSync(false);
      setMessage("Сессия истекла или была потеряна. Начните новое упражнение.");
    } else {
      setNeedsSync(true);
      setError("Не удалось проверить состояние. Обновите его перед новым сообщением.");
    }
  }

  async function submit(messageBody: MathMessage) {
    const current = exercise;
    if (!current || needsSync || current.session.status !== "active" || !current.session.remaining_messages) return;
    await run(async () => {
      const result = await sendMathMessage(current.session.id, current.token, messageBody);
      if (!mounted.current || accessChanged(result)) return;
      if (result.kind === "ok") {
        setExercise({ ...current, session: result.value });
        const latest = result.value.last_feedback;
        if (latest) setFeedback((previous) => [...previous, latest.message].slice(-10));
        if (messageBody.type === "step") setStep("");
        if (messageBody.type === "question") setQuestion("");
        setNeedsSync(false);
      } else if (result.kind === "conflict") {
        setNeedsSync(true);
        await reconcile(current, "conflict");
      } else if (result.kind === "failure" || result.kind === "unavailable") {
        setNeedsSync(true);
        await reconcile(current, "uncertain");
      } else if (result.kind === "missing" || result.kind === "disabled") {
        setExercise(null);
        setFeedback([]);
        setNeedsSync(false);
        setMessage("Сессия недоступна. Начните новое упражнение.");
      } else {
        setError(failureMessage(result.kind));
      }
    });
  }

  function submitText(event: FormEvent<HTMLFormElement>, type: "step" | "question") {
    event.preventDefault();
    const current = exercise;
    const text = (type === "step" ? step : question).trim();
    if (!current || !text) return;
    void submit({ type, text, expected_revision: current.session.revision });
  }

  const snapshot: MathSnapshot | null = exercise?.session ?? null;
  const canSend = !!snapshot && snapshot.status === "active" && snapshot.remaining_messages > 0 && !pending && !needsSync;

  return (
    <section aria-label="Упражнение Math Tutor">
      <h2>Математический тренажёр</h2>
      <p>Шаги и подсказки проверяет сервер. Ответ на свободный вопрос пока фиксированный.</p>
      {!snapshot && (
        <div>
          <label htmlFor="math-level">Уровень</label>
          <select id="math-level" value={level} disabled={pending}
            onChange={(event) => setLevel(event.target.value as MathLevel)}>
            {(Object.keys(LEVEL_LABELS) as MathLevel[]).map((value) => (
              <option key={value} value={value}>{LEVEL_LABELS[value]}</option>
            ))}
          </select>
          <button type="button" disabled={pending} onClick={() => { void create(); }}>
            Начать упражнение
          </button>
        </div>
      )}
      {snapshot && (
        <div>
          <p>Уровень: {LEVEL_LABELS[snapshot.level]}</p>
          <p>Исходное уравнение: {snapshot.initial_equation}</p>
          <p>Текущее уравнение: {snapshot.current_equation}</p>
          <p>Ревизия: {snapshot.revision}; подсказок: {snapshot.hint_level}; сообщений осталось: {snapshot.remaining_messages}</p>
          {snapshot.last_feedback && (
            <div aria-live="polite">
              {snapshot.last_feedback.code === "fallback" && snapshot.last_feedback.degraded && (
                <p>Временный фиксированный ответ, не ответ модели:</p>
              )}
              <p>Обратная связь: {snapshot.last_feedback.message}</p>
            </div>
          )}
          {snapshot.status === "solved" ? (
            <p role="status">Упражнение решено.</p>
          ) : (
            <>
              <form onSubmit={(event) => submitText(event, "step")}>
                <label htmlFor="math-step">Следующее равенство</label>
                <input id="math-step" value={step} maxLength={256} disabled={!canSend}
                  onChange={(event) => setStep(event.target.value)} />
                <button type="submit" disabled={!canSend || !step.trim()}>Проверить шаг</button>
              </form>
              <button type="button" disabled={!canSend}
                onClick={() => { void submit({ type: "hint", expected_revision: snapshot.revision }); }}>
                Подсказка
              </button>
              <form onSubmit={(event) => submitText(event, "question")}>
                <label htmlFor="math-question">Свободный вопрос</label>
                <input id="math-question" value={question} maxLength={512} disabled={!canSend}
                  onChange={(event) => setQuestion(event.target.value)} />
                <button type="submit" disabled={!canSend || !question.trim()}>Задать вопрос</button>
              </form>
            </>
          )}
          {needsSync && (
            <button type="button" disabled={pending}
              onClick={() => { void run(() => reconcile(exercise!, "manual")); }}>
              Обновить состояние
            </button>
          )}
          {(snapshot.status === "solved" || snapshot.remaining_messages === 0) && (
            <button type="button" onClick={() => { setExercise(null); setFeedback([]); setMessage(null); }}>
              Новое упражнение
            </button>
          )}
          {feedback.length > 1 && (
            <div aria-label="Ответы этой страницы">
              <h3>Последние ответы</h3>
              <ul>{feedback.map((item, index) => <li key={index}>{item}</li>)}</ul>
            </div>
          )}
        </div>
      )}
      {pending && <p role="status">Ожидание ответа тренажёра…</p>}
      {message && <p role="status">{message}</p>}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
