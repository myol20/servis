import { useId, type ReactNode } from "react";
import { cn, resolveStateMessage, type StateProps, type UiState } from "./state";

export interface EmptyStateProps extends StateProps {
  title?: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}

const titles: Record<UiState, string> = {
  idle: "Henüz kayıt yok",
  empty: "Henüz kayıt yok",
  loading: "İçerik yükleniyor",
  error: "İçerik yüklenemedi",
  success: "Her şey hazır",
};

export function EmptyState({
  title,
  description,
  action,
  state = "empty",
  stateMessage,
  className,
}: EmptyStateProps) {
  const titleId = useId();
  const descId = useId();
  const text =
    state === "idle"
      ? (description ?? "Burada gösterilecek bir içerik bulunmuyor.")
      : resolveStateMessage(state, stateMessage ?? description);

  return (
    <section
      aria-labelledby={titleId}
      aria-describedby={descId}
      aria-busy={state === "loading" || undefined}
      data-state={state}
      className={cn(
        "flex flex-col items-center gap-space-sm rounded-card border border-dashed p-space-xl text-center",
        state === "error"
          ? "border-danger-border bg-danger-soft"
          : state === "success"
            ? "border-success-border bg-success-soft"
            : "border-surface-border bg-surface",
        className,
      )}
    >
      {state === "loading" && (
        <span
          aria-hidden="true"
          className="size-6 animate-spin rounded-full border-2 border-brand-400 border-t-transparent motion-reduce:animate-none"
        />
      )}
      <h2 id={titleId} className="text-title">
        {title ?? titles[state]}
      </h2>
      <p
        id={descId}
        role={state === "error" ? "alert" : "status"}
        aria-live={state === "error" ? "assertive" : "polite"}
        className={cn(state === "error" ? "text-danger" : "text-ink-muted")}
      >
        {text}
      </p>
      {action}
    </section>
  );
}
