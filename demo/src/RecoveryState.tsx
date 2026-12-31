type Props = {
  tone?: "info" | "error";
  message: string;
  actionLabel?: string;
  onAction?: () => void;
  actionDisabled?: boolean;
};

export function RecoveryState({
  tone = "info",
  message,
  actionLabel,
  onAction,
  actionDisabled = false,
}: Props) {
  return (
    <div className={`recovery-state recovery-${tone}`}>
      <p role={tone === "error" ? "alert" : "status"}>{message}</p>
      {actionLabel && onAction && (
        <button
          type="button"
          className="secondary-button"
          disabled={actionDisabled}
          onClick={onAction}
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}
