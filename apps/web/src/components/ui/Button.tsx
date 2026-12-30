"use client";

import { useId, type ButtonHTMLAttributes } from "react";
import { cn, StateMessage, type StateProps } from "./state";

type Variant = "primary" | "secondary" | "danger" | "ghost";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, StateProps {
  variant?: Variant;
}

const variants: Record<Variant, string> = {
  primary: "bg-brand-600 text-white hover:bg-brand-700",
  secondary: "border border-surface-border bg-surface-raised text-ink hover:border-surface-control",
  danger: "bg-danger-solid text-white hover:opacity-90",
  ghost: "text-brand-300 hover:bg-brand-500/15",
};

export function Button({
  variant = "primary",
  state = "idle",
  stateMessage,
  className,
  children,
  disabled,
  type = "button",
  onClick,
  "aria-describedby": describedBy,
  ...rest
}: ButtonProps) {
  const messageId = useId();
  const loading = state === "loading";
  const hasMessage = state !== "idle";

  return (
    <span className="inline-flex flex-col items-start gap-space-2xs">
      <button
        type={type}
        disabled={disabled}
        aria-disabled={loading || undefined}
        aria-busy={loading || undefined}
        aria-describedby={cn(describedBy, hasMessage && messageId) || undefined}
        data-state={state}
        onClick={(event) => {
          if (loading) {
            event.preventDefault();
            return;
          }
          onClick?.(event);
        }}
        className={cn(
          "inline-flex min-h-11 items-center justify-center gap-space-xs rounded-control px-space-md py-space-xs font-medium transition-colors",
          "disabled:cursor-not-allowed disabled:opacity-50 aria-disabled:cursor-wait aria-disabled:opacity-70",
          variants[variant],
          state === "error" && "ring-2 ring-danger",
          state === "success" && "ring-2 ring-success",
          state === "empty" && "border border-dashed border-surface-border",
          className,
        )}
        {...rest}
      >
        {loading && (
          <span
            aria-hidden="true"
            className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent motion-reduce:animate-none"
          />
        )}
        {children}
      </button>
      <StateMessage id={messageId} state={state} message={stateMessage} />
    </span>
  );
}
