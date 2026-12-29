"use client";

import type { TextareaHTMLAttributes } from "react";
import { Field, type FieldProps } from "./Field";

export type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & FieldProps;

export function Textarea({
  label,
  hint,
  state,
  stateMessage,
  id,
  className,
  "aria-describedby": describedBy,
  ...rest
}: TextareaProps) {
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
      {(control) => <textarea rows={4} {...rest} {...control} />}
    </Field>
  );
}
