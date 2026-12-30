import type { ReactNode } from "react";
import { cn } from "./state";

export type BadgeTone = "neutral" | "info" | "success" | "warning" | "urgent" | "danger";

const tones: Record<BadgeTone, string> = {
  neutral: "border-surface-border bg-surface-raised text-ink-muted",
  info: "border-info-border bg-info-soft text-info",
  success: "border-success-border bg-success-soft text-success",
  warning: "border-warning-border bg-warning-soft text-warning",
  urgent: "border-urgent-border bg-urgent-soft text-urgent",
  danger: "border-danger-border bg-danger-soft text-danger",
};

export interface BadgeProps {
  tone?: BadgeTone;
  dot?: boolean;
  className?: string;
  children: ReactNode;
}

export function Badge({ tone = "neutral", dot = false, className, children }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex w-fit shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-caption font-semibold",
        tones[tone],
        className,
      )}
    >
      {dot && <span aria-hidden="true" className="size-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}
