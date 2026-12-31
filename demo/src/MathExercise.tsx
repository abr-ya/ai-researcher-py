import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  createMathSession,
  readMathSession,
  sendMathMessage,
  type MathCreation,
  type MathFailureReason,
  type MathLevel,
  type MathLimitReason,
  type MathMessage,
  type MathResult,
  type MathSnapshot,
} from "./mathTutorClient";
import { CompletionPanel } from "./CompletionPanel";
import { EquationDisplay } from "./EquationDisplay";
import { LearnerHome } from "./LearnerHome";
import { RecoveryState } from "./RecoveryState";
import { SessionTimeline } from "./SessionTimeline";
import { StepForm } from "./StepForm";
import { TutorHelp } from "./TutorHelp";
import { LEVEL_LABELS, type AccessChange, type TimelineEntry } from "./learnerTypes";

type Props = { onAccessChange: (access: AccessChange) => void };
type Exercise = MathCreation;
type PendingKind = "create" | "step" | "hint" | "question" | "reconcile";

const LIMIT_MESSAGES: Record<MathLimitReason, string> = {
  demo_session: "У вас уже три активных упражнения. Завершите одно или дождитесь окончания его срока, затем начните новое.",
  message_limit: "В этом упражнении закончились сообщения (40). Начните новое упражнение.",
  question_rate: "Слишком много вопросов за минуту. Подождите минуту и попробуйте снова.",
  unknown: "Слишком много запросов или лимит исчерпан. Подождите минуту или повторите позже.",
};

const FAILURE_MESSAGES: Record<MathFailureReason, string> = {
  network: "Не удалось связаться с тренажёром. Проверьте подключение к интернету и попробуйте снова.",
  server: "Тренажёр временно не смог ответить. Попробуйте ещё раз через минуту.",
  request: "Не удалось отправить запрос. Обновите страницу и попробуйте снова.",
  invalid_response: "Тренажёр прислал неожиданный ответ. Обновите страницу и попробуйте снова.",
};

function failureMessage(result: MathResult<unknown>): string {
  switch (result.kind) {
    case "disabled": return "Математический тренажёр сейчас выключен.";
    case "limit": return LIMIT_MESSAGES[result.reason];
    case "unavailable": return "Тренажёр временно недоступен. Повторите позже.";
    case "failure": return FAILURE_MESSAGES[result.reason];
    default: return "Не удалось получить ответ тренажёра. Попробуйте ещё раз.";
  }
}

export function MathExercise({ onAccessChange }: Props) {
  const [level, setLevel] = useState<MathLevel>("standard");
  const [exercise, setExercise] = useState<Exercise | null>(null);
  const [timeline, setTimeline] = useState<TimelineEntry[]>([]);
  const [step, setStep] = useState("");
  const [question, setQuestion] = useState("");
  const [pendingKind, setPendingKind] = useState<PendingKind | null>(null);
  const [needsSync, setNeedsSync] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmRestart, setConfirmRestart] = useState(false);
  const mounted = useRef(true);
  const busy = useRef(false);
  const epoch = useRef(0);
  const nextEntryId = useRef(1);
  const pending = pendingKind !== null;

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      epoch.current += 1;
    };
  }, []);

  function accessChanged<T>(result: MathResult<T>): boolean {
    if (result.kind === "signed-out") {
      resetToHome();
      onAccessChange({ kind: "signed-out" });
      return true;
    }
    if (result.kind === "suspended") {
      resetToHome();
      onAccessChange(result);
      return true;
    }
    return false;
  }

  async function run(kind: PendingKind, action: (opEpoch: number) => Promise<void>) {
    if (busy.current) return;
    busy.current = true;
    const opEpoch = epoch.current;
    setPendingKind(kind);
    setError(null);
    setMessage(null);
    try {
      await action(opEpoch);
    } finally {
      busy.current = false;
      if (mounted.current) setPendingKind(null);
    }
  }

  function resetToHome(notice: string | null = null) {
    epoch.current += 1;
    setExercise(null);
    setTimeline([]);
    setStep("");
    setQuestion("");
    setNeedsSync(false);
    setConfirmRestart(false);
    setPendingKind(null);
    setError(null);
    setMessage(notice);
  }

  function appendFeedback(kind: TimelineEntry["kind"], text: string | undefined, snapshot: MathSnapshot) {
    const feedback = snapshot.last_feedback;
    if (!feedback) return;
    setTimeline((previous) => [
      ...previous,
      {
        id: nextEntryId.current++,
        kind,
        ...(text !== undefined ? { text } : {}),
        code: feedback.code,
        message: feedback.message,
        degraded: feedback.degraded,
      },
    ].slice(-40));
  }

  async function create(targetLevel: MathLevel = level) {
    await run("create", async (opEpoch) => {
      const result = await createMathSession(targetLevel);
      if (!mounted.current || opEpoch !== epoch.current || accessChanged(result)) return;
      if (result.kind === "ok") {
        epoch.current += 1;
        setExercise(result.value);
        setTimeline([]);
        setStep("");
        setQuestion("");
        setNeedsSync(false);
        setConfirmRestart(false);
        setMessage(null);
        setError(null);
      } else {
        setError(failureMessage(result));
      }
    });
  }

  async function reconcile(
    current: Exercise,
    reason: "conflict" | "uncertain" | "manual",
  ) {
    const opEpoch = epoch.current;
    const result = await readMathSession(current.session.id, current.token);
    if (!mounted.current || opEpoch !== epoch.current || accessChanged(result)) return;
    if (result.kind === "ok") {
      setExercise({ ...current, session: result.value });
      setNeedsSync(false);
      setMessage(reason === "conflict"
        ? "Ревизия изменилась. Состояние обновлено; проверьте шаг перед повторной отправкой."
        : reason === "uncertain"
          ? "Состояние проверено после сбоя. Решите, нужно ли отправить сообщение снова."
          : "Состояние упражнения обновлено.");
    } else if (result.kind === "missing" || result.kind === "disabled") {
      resetToHome("Сессия истекла или была потеряна. Начните новое упражнение.");
    } else {
      setNeedsSync(true);
      setError("Не удалось проверить состояние. Обновите его перед новым сообщением.");
    }
  }

  async function submit(messageBody: MathMessage) {
    const current = exercise;
    if (
      !current ||
      needsSync ||
      confirmRestart ||
      current.session.status !== "active" ||
      !current.session.remaining_messages
    ) return;
    const kind: TimelineEntry["kind"] =
      messageBody.type === "step" ? "step" : messageBody.type === "hint" ? "hint" : "question";
    await run(kind, async (opEpoch) => {
      const result = await sendMathMessage(current.session.id, current.token, messageBody);
      if (!mounted.current || opEpoch !== epoch.current || accessChanged(result)) return;
      if (result.kind === "ok") {
        setExercise({ ...current, session: result.value });
        appendFeedback(
          kind,
          messageBody.type === "hint" ? undefined : messageBody.text,
          result.value,
        );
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
        resetToHome("Сессия недоступна. Начните новое упражнение.");
      } else {
        setError(failureMessage(result));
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

  function handleNextExercise(snapshot: MathSnapshot) {
    resetToHome();
    setLevel(snapshot.level);
    void create(snapshot.level);
  }

  function handleGoHome(snapshot: MathSnapshot) {
    resetToHome();
    setLevel(snapshot.level);
  }

  function handleConfirmRestart(snapshot: MathSnapshot) {
    setLevel(snapshot.level);
    resetToHome();
  }

  const snapshot: MathSnapshot | null = exercise?.session ?? null;
  const canSend = !!snapshot && snapshot.status === "active" &&
    snapshot.remaining_messages > 0 && !pending && !needsSync && !confirmRestart;
  const initialEpoch = snapshot === null && pendingKind === "create";

  return (
    <section className="learner-flow" aria-label="Упражнение Math Tutor">
      {!snapshot && (
        <LearnerHome
          level={level}
          onLevelChange={setLevel}
          onStart={() => { void create(); }}
          pending={initialEpoch}
          notice={message}
          error={error}
        />
      )}

      {snapshot && snapshot.status === "solved" && (
        <>
          <EquationDisplay
            levelLabel={LEVEL_LABELS[snapshot.level]}
            initialEquation={snapshot.initial_equation}
            currentEquation={snapshot.current_equation}
          />
          <CompletionPanel
            currentEquation={snapshot.current_equation}
            levelLabel={LEVEL_LABELS[snapshot.level]}
            pending={pending}
            onNext={() => handleNextExercise(snapshot)}
            onHome={() => handleGoHome(snapshot)}
          />
          <SessionTimeline entries={timeline} />
          {message && <RecoveryState message={message} />}
          {error && <RecoveryState tone="error" message={error} />}
        </>
      )}

      {snapshot && snapshot.status === "active" && (
        <div className="workspace-card">
          <EquationDisplay
            levelLabel={LEVEL_LABELS[snapshot.level]}
            initialEquation={snapshot.initial_equation}
            currentEquation={snapshot.current_equation}
          />
          <p className="status-meta">
            Осталось сообщений: {snapshot.remaining_messages}. Подсказок: {snapshot.hint_level}.
          </p>
          <SessionTimeline entries={timeline} />
          {pending && pendingKind !== "create" && (
            <p role="status" className="status-line">Ожидание ответа тренажёра…</p>
          )}
          {message && <RecoveryState message={message} />}
          {error && <RecoveryState tone="error" message={error} />}
          <StepForm
            value={step}
            onChange={setStep}
            onSubmit={(event) => submitText(event, "step")}
            disabled={!canSend}
            pending={pendingKind === "step"}
          />
          <TutorHelp
            question={question}
            onQuestionChange={setQuestion}
            onAsk={(event) => submitText(event, "question")}
            onHint={() => {
              void submit({ type: "hint", expected_revision: snapshot.revision });
            }}
            disabled={!canSend}
            pendingHint={pendingKind === "hint"}
            pendingQuestion={pendingKind === "question"}
          />
          {snapshot.remaining_messages === 0 && (
            <p role="status" className="status-line">
              Сообщения в этом упражнении закончились. Начните новое упражнение.
            </p>
          )}
          {needsSync && (
            <button
              type="button"
              className="secondary-button"
              disabled={pending}
              onClick={() => { void run("reconcile", () => reconcile(exercise!, "manual")); }}
            >
              Обновить состояние
            </button>
          )}
          {confirmRestart ? (
            <div
              className="confirm-panel"
              role="alertdialog"
              aria-labelledby="restart-confirm-text"
            >
              <p id="restart-confirm-text">
                Начать упражнение заново? Текущий прогресс будет потерян.
              </p>
              <div className="action-row">
                <button
                  type="button"
                  className="primary-button"
                  disabled={pending}
                  onClick={() => handleConfirmRestart(snapshot)}
                >
                  Да, начать заново
                </button>
                <button
                  type="button"
                  className="secondary-button"
                  disabled={pending}
                  onClick={() => setConfirmRestart(false)}
                >
                  Остаться
                </button>
              </div>
            </div>
          ) : (
            <div className="workspace-footer">
              <button
                type="button"
                className="text-button"
                disabled={pending}
                onClick={() => setConfirmRestart(true)}
              >
                Начать заново
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
