"use client";

import type { ReactNode } from "react";
import { cn, resolveStateMessage, type StateProps, type UiState } from "./state";

type Tone = "info" | "warning" | "error" | "success";

export interface AlertProps extends StateProps {
  title: string;
  tone?: Tone;
  children?: ReactNode;
  onDismiss?: () => void;
  className?: string;
}

const tones: Record<Tone, string> = {
  info: "border-info-border bg-info-soft text-info",
  warning: "border-warning-border bg-warning-soft text-warning",
  error: "border-danger-border bg-danger-soft text-danger",
  success: "border-success-border bg-success-soft text-success",
};

function toneFor(state: UiState, tone: Tone): Tone {
  if (state === "error") return "error";
  if (state === "success") return "success";
  return tone;
}

export function Alert({
  title,
  tone = "info",
  state = "idle",
  stateMessage,
  children,
  onDismiss,
  className,
}: AlertProps) {
  const resolvedTone = toneFor(state, tone);
  const urgent = resolvedTone === "error";
  const body = state === "idle" ? children : resolveStateMessage(state, stateMessage);

  return (
    <div
      role={urgent ? "alert" : "status"}
      aria-live={urgent ? "assertive" : "polite"}
      aria-busy={state === "loading" || undefined}
      data-state={state}
      className={cn(
        "flex items-start gap-space-sm rounded-control border p-space-md",
        state === "empty"
          ? "border-dashed border-surface-border bg-surface text-ink-muted"
          : tones[resolvedTone],
        className,
      )}
    >
      {state === "loading" && (
        <span
          aria-hidden="true"
          className="mt-1 size-4 shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent motion-reduce:animate-none"
        />
      )}
      <div className="flex-1">
        <p className="font-semibold">{title}</p>
        {body && <div className="text-caption">{body}</div>}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label={`${title} bildirimini kapat`}
          className="min-h-8 min-w-8 rounded-control font-bold hover:bg-white/10"
        >
          <span aria-hidden="true">×</span>
        </button>
      )}
    </div>
  );
}
