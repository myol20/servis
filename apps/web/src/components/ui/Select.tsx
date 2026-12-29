"use client";

import type { SelectHTMLAttributes } from "react";
import { Field, type FieldProps } from "./Field";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement>, FieldProps {
  options: SelectOption[];
  placeholder?: string;
}

export function Select({
  label,
  hint,
  state = "idle",
  stateMessage,
  options,
  placeholder = "Seçiniz",
  id,
  className,
  "aria-describedby": describedBy,
  ...rest
}: SelectProps) {
  const effectiveState = state === "idle" && options.length === 0 ? "empty" : state;
  const message =
    stateMessage ??
    (effectiveState === "empty"
      ? "Seçilebilecek seçenek yok."
      : effectiveState === "loading"
        ? "Seçenekler yükleniyor…"
        : undefined);

  return (
    <Field
      id={id}
      label={label}
      hint={hint}
      state={effectiveState}
      stateMessage={message}
      required={rest.required}
      describedBy={describedBy}
      className={className}
    >
      {(control) => (
        <select {...rest} {...control}>
          <option value="">{placeholder}</option>
          {options.map((option) => (
            <option key={option.value} value={option.value} disabled={option.disabled}>
              {option.label}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}
