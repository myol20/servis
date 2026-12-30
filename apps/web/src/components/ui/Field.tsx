"use client";

import { useId, type ReactNode } from "react";
import { cn, StateMessage, type StateProps, type UiState } from "./state";

export interface FieldProps extends StateProps {
  label: string;
  hint?: string;
}

export interface FieldControlProps {
  id: string;
  "aria-invalid": true | undefined;
  "aria-busy": true | undefined;
  "aria-describedby": string | undefined;
  "data-state": UiState;
  className: string;
}

export function Field({
  id,
  label,
  hint,
  state = "idle",
  stateMessage,
  required,
  describedBy,
  className,
  children,
}: FieldProps & {
  id?: string;
  required?: boolean;
  describedBy?: string;
  className?: string;
  children: (control: FieldControlProps) => ReactNode;
}) {
  const generatedId = useId();
  const controlId = id ?? generatedId;
  const hintId = `${controlId}-hint`;
  const stateId = `${controlId}-state`;

  return (
    <div className="flex flex-col gap-space-2xs">
      <label htmlFor={controlId} className="font-medium text-ink">
        {label}
        {required && (
          <span aria-hidden="true" className="text-danger">
            {" "}
            *
          </span>
        )}
      </label>
      {children({
        id: controlId,
        "aria-invalid": state === "error" || undefined,
        "aria-busy": state === "loading" || undefined,
        "aria-describedby":
          cn(describedBy, hint && hintId, state !== "idle" && stateId) || undefined,
        "data-state": state,
        className: cn(
          "min-h-11 w-full rounded-control border bg-surface-muted px-space-sm py-space-xs text-ink placeholder:text-ink-muted",
          "file:mr-space-sm file:rounded-control file:border-0 file:bg-surface-raised file:px-space-sm file:py-space-2xs file:text-ink",
          "disabled:cursor-not-allowed disabled:opacity-60",
          state === "error"
            ? "border-danger"
            : state === "success"
              ? "border-success"
              : state === "empty"
                ? "border-dashed border-surface-control"
                : "border-surface-control",
          state === "loading" && "animate-pulse motion-reduce:animate-none",
          className,
        ),
      })}
      {hint && (
        <p id={hintId} className="text-caption text-ink-muted">
          {hint}
        </p>
      )}
      <StateMessage id={stateId} state={state} message={stateMessage} />
    </div>
  );
}
