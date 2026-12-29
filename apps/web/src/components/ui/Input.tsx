"use client";

import type { InputHTMLAttributes } from "react";
import { Field, type FieldProps } from "./Field";

export type InputProps = InputHTMLAttributes<HTMLInputElement> & FieldProps;

export function Input({
  label,
  hint,
  state,
  stateMessage,
  id,
  className,
  "aria-describedby": describedBy,
  ...rest
}: InputProps) {
  return (
    <Field
      id={id}
      label={label}
      hint={hint}
      state={state}
      stateMessage={stateMessage}
      required={rest.required}
      describedBy={describedBy}
      className={className}
    >
      {(control) => <input type="text" {...rest} {...control} />}
    </Field>
  );
}
