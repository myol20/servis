import { cn, resolveStateMessage, type StateProps, type UiState } from "./state";

export interface SpinnerProps extends StateProps {
  label?: string;
  size?: "sm" | "md" | "lg";
  showLabel?: boolean;
  className?: string;
}

const sizes = { sm: "size-4", md: "size-6", lg: "size-10" };

const icons: Record<Exclude<UiState, "idle" | "loading">, { glyph: string; tone: string }> = {
  error: { glyph: "!", tone: "text-danger" },
  empty: { glyph: "–", tone: "text-ink-muted" },
  success: { glyph: "✓", tone: "text-success" },
};

export function Spinner({
  state = "loading",
  stateMessage,
  label,
  size = "md",
  showLabel = false,
  className,
}: SpinnerProps) {
  const text = resolveStateMessage(state === "idle" ? "loading" : state, stateMessage ?? label);
  const busy = state === "loading" || state === "idle";
  const icon = busy ? null : icons[state];

  return (
    <span
      role={state === "error" ? "alert" : "status"}
      aria-live={state === "error" ? "assertive" : "polite"}
      aria-busy={busy}
      data-state={state}
      className={cn(
        "inline-flex items-center gap-space-xs",
        icon?.tone ?? "text-brand-700",
        className,
      )}
    >
      {icon ? (
        <span
          aria-hidden="true"
          className={cn(
            "inline-flex items-center justify-center rounded-full border-2 border-current text-caption font-bold",
            sizes[size],
          )}
        >
          {icon.glyph}
        </span>
      ) : (
        <span
          aria-hidden="true"
          className={cn(
            "inline-block animate-spin rounded-full border-2 border-current border-t-transparent motion-reduce:animate-none",
            sizes[size],
          )}
        />
      )}
      <span className={showLabel ? "text-caption" : "sr-only"}>{text}</span>
    </span>
  );
}
