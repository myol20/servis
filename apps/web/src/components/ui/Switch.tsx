"use client";

import type { InputHTMLAttributes } from "react";
import { cn } from "./state";

export type SwitchProps = Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "role">;

/** Checkbox with switch semantics; wrap it in a label or pass ``aria-label``. */
export function Switch({ className, ...rest }: SwitchProps) {
  return (
    <input
      type="checkbox"
      role="switch"
      className={cn(
        "relative h-6 w-11 shrink-0 cursor-pointer appearance-none rounded-full border border-surface-control bg-surface-muted transition-colors",
        "before:absolute before:top-0.5 before:left-0.5 before:size-[1.125rem] before:rounded-full before:bg-ink-muted before:transition-transform motion-reduce:before:transition-none",
        "checked:border-brand-400 checked:bg-brand-600 checked:before:translate-x-5 checked:before:bg-white",
        "disabled:cursor-not-allowed disabled:opacity-50",
        className,
      )}
      {...rest}
    />
  );
}
